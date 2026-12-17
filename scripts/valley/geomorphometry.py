"""Experimental floor metrics, measured on selected unsmoothed DEM cells."""
from common.paths import run_id as _run_id   # v0.14.0: theme folders
import csv, json, hashlib
import numpy as np
from scipy import ndimage as ndi
from shapely.ops import unary_union
from shapely.geometry import Polygon
from shapely.validation import make_valid

DEFINITIONS = {
 'FLOOR_AREA': ('km2','Selected cell count times projected cell area'),
 'FLOOR_PERIMETER': ('km','Raster polygon perimeter including holes'),
 'FLOOR_MAJOR_EXTENT': ('km','Long side of minimum rotated bounding rectangle'),
 'FLOOR_MINOR_EXTENT': ('km','Short side of minimum rotated bounding rectangle; not maximum transect width'),
 'FLOOR_EFFECTIVE_WIDTH': ('km','Area divided by major extent; not mean transect width'),
 'FLOOR_ELEV_MIN': ('m','Minimum selected cell elevation'),
 'FLOOR_ELEV_MAX': ('m','Maximum selected cell elevation'),
 'FLOOR_ELEV_MEAN': ('m','Mean selected cell elevation'),
 'FLOOR_ELEV_SD': ('m','Population standard deviation of selected elevations'),
 'FLOOR_SLOPE_MEAN': ('degree','Mean finite selected cell slope'),
 'FLOOR_SLOPE_MEDIAN': ('degree','Median finite selected cell slope'),
 'FLOOR_ELONGATION': ('1','Minor divided by major rectangle extent'),
 'FLOOR_COMPACTNESS': ('1','4 pi area divided by squared perimeter'),
 'FLOOR_ORIENTATION': ('degree','Major rectangle axis clockwise from grid north modulo 180'),
 'FLOOR_TRI': ('m','Mean RMS elevation difference to eight neighbors with complete neighborhoods'),
 'FLOOR_EXTERIOR_PERIMETER': ('km','Sum of exterior polygon ring lengths, including disconnected parts'),
 'FLOOR_INTERIOR_PERIMETER': ('km','Sum of interior polygon ring lengths'),
 'FLOOR_HOLE_COUNT': ('1','Number of interior polygon rings'),
 'FLOOR_HOLE_AREA': ('km2','Area enclosed by interior rings excluding selected islands'),
 'FLOOR_PART_COUNT': ('1','Number of polygon parts after union'),
 'FLOOR_EXTERIOR_COMPACTNESS': ('1','4 pi hole-filled footprint area divided by squared exterior perimeter; multipart sensitive'),
 'FLOOR_HOLE_FRACTION': ('1','Unselected hole area divided by hole-filled footprint area'),
}
CENTRELINE = {
 'FLOOR_CENTERLINE_LENGTH': ('km','Longest path through the pruned skeleton of the largest hole-filled floor part; follows bends'),
 'FLOOR_MEAN_WIDTH': ('km','Largest-part floor area divided by centreline length'),
 'FLOOR_ELONGATION_CL': ('1','Centreline length divided by mean width (>= 1); unlike FLOOR_ELONGATION, not rectangle-based'),
 'FLOOR_ARM_COUNT': ('1','Skeleton end points after pruning spurs shorter than geomorphometry.shape.min_branch_m; 3+ = branched'),
}
SETTING = {
 'FLOOR_ENCLOSURE': ('1','Share of ring cells (within shape.ring_m of the floor) at least shape.rise_m above the floor median elevation'),
 'FLOOR_SURROUND_RELIEF': ('m','Median ring elevation minus floor median elevation'),
 'FLOOR_RING_VALID_FRACTION': ('1','Ring cells inside the DEM window divided by the geometric ring size; low = window too small'),
 'FLOOR_DROP': ('1','Share of ring cells at least shape.rise_m below the floor median elevation (plateau edges)'),
 'FLOOR_REGIONAL_POSITION': ('1','Share of cells within shape.regional_m of the floor that are lower than the floor median (0 lowest, 1 highest)'),
 'FLOOR_REGIONAL_VALID_FRACTION': ('1','Regional ring cells inside the DEM window divided by the geometric regional ring size'),
}

def calculate(z, slope, mask, polygons, res, edge_buffer_m):
    if not mask.any(): raise ValueError('No selected valley floor for geomorphometry')
    if edge_buffer_m < 0: raise ValueError('edge_buffer_m must be nonnegative')
    def parts(g):
        if g.geom_type == 'Polygon':
            if not g.is_empty: yield g
        elif hasattr(g, 'geoms'):
            for child in g.geoms: yield from parts(child)
    invalid_count=sum(not p.is_valid for p in polygons)
    geom=unary_union([part for p in polygons for part in parts(make_valid(p) if not p.is_valid else p)])
    pp=list(parts(geom))
    if not pp: raise ValueError('No polygonal selected floor geometry')
    area=float(mask.sum()*res**2); perimeter=geom.length
    exterior=sum(p.exterior.length for p in pp)
    interior=sum(r.length for p in pp for r in p.interiors)
    holes=sum(len(p.interiors) for p in pp)
    filled=unary_union([Polygon(p.exterior) for p in pp]).area
    hole_area=max(0.,filled-geom.area)
    area_delta=geom.area-area

    coords=np.asarray(geom.minimum_rotated_rectangle.exterior.coords); vectors=np.diff(coords,axis=0); lengths=np.linalg.norm(vectors,axis=1); i=int(lengths.argmax()); major=float(lengths[i]); minor=float(lengths.min()); dx,dy=vectors[i]
    orientation=float(np.degrees(np.arctan2(dx,dy))%180) if not np.isclose(major,minor) else None
    v=z[mask]; s=slope[mask & np.isfinite(slope)]
    valid=np.isfinite(z); distance=ndi.distance_transform_edt(np.pad(valid,1,constant_values=False))[1:-1,1:-1]*res
    edge=bool(np.any(mask & (distance<=edge_buffer_m+res)))
    zp=np.pad(z.astype(float),1,constant_values=np.nan); total=np.zeros(z.shape); h,w=z.shape
    for dr in range(3):
        for dc in range(3):
            if (dr,dc)!=(1,1): total+=(zp[dr:dr+h,dc:dc+w]-z)**2
    tri=np.sqrt(total/8); t=tri[mask & np.isfinite(tri)]
    values=[area/1e6,perimeter/1000,major/1000,minor/1000,area/major/1000,float(v.min()),float(v.max()),float(v.mean()),float(v.std()),float(s.mean()) if len(s) else None,float(np.median(s)) if len(s) else None,minor/major,4*np.pi*area/perimeter**2,orientation,float(t.mean()) if len(t) else None]
    values.extend([exterior/1000,interior/1000,holes,hole_area/1e6,len(pp),4*np.pi*filled/exterior**2,hole_area/filled])
    return dict(zip(DEFINITIONS,values)), {'potentially_truncated':edge,'edge_buffer_m':edge_buffer_m,'minimum_distance_to_invalid_or_exterior_cell_m':float(distance[mask].min()),'selected_cells':int(mask.sum()),'finite_slope_cells':int(len(s)),'finite_tri_cells':int(len(t)),'status':'experimental_candidate','invalid_input_polygon_count':int(invalid_count),'polygon_area_km2':geom.area/1e6,'raster_polygon_area_delta_m2':area_delta,'perimeter_balance_m':perimeter-exterior-interior,'hole_filled_area_km2':filled/1e6,'geometry_valid':bool(geom.is_valid)}

def run(cfg, z, slope, mask, polygons, res, dem_path, run_dir):
    opt=cfg['geomorphometry']; values,quality=calculate(z,slope,mask,polygons,res,float(opt['edge_buffer_m']))
    definitions=dict(DEFINITIONS)
    if any(code in CENTRELINE for code in opt['measures']):
        from valley.valley_shape import measure
        extra,diag=measure(mask,res,float(opt.get('shape',{}).get('min_branch_m',3000)))
        values.update(extra); definitions.update(CENTRELINE); quality['centreline']=diag
    if any(code in SETTING for code in opt['measures']):
        from valley.valley_shape import setting
        sh=opt.get('shape',{})
        values.update(setting(z,mask,res,float(sh.get('ring_m',5000)),float(sh.get('rise_m',200)),float(sh.get('regional_m',25000))))
        definitions.update(SETTING)
    digest=hashlib.sha256()
    with open(dem_path,'rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): digest.update(chunk)
    rows=[]
    if not opt['measures']: raise ValueError('geomorphometry.measures must not be empty')
    for code in opt['measures']:
        unit,definition=definitions[code]; rows.append(dict(valley_uid=cfg['valley_uid'],metric_code=code,value=values[code],unit=unit,dem_sha256=digest.hexdigest(),method_version='0.10.0' if code in SETTING else ('0.9.0' if code in CENTRELINE else '0.4.1'),geometry_version='experimental_candidate',run_id=_run_id(run_dir),quality_flag='potentially_truncated' if quality['potentially_truncated'] else 'not_flagged',definition=definition))
    path=run_dir/'valley_metrics.csv'; meta=run_dir/'valley_metrics_metadata.json'
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    meta.write_text(json.dumps({'quality':quality,'metrics':rows},indent=2,allow_nan=False))
    return [path,meta],quality
