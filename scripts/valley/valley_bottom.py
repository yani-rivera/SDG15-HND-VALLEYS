"""Experimental slope/local relief/relative elevation screen, NOT MRVBF."""
import json
import numpy as np
import rasterio
from rasterio.features import shapes, geometry_mask
from scipy import ndimage as ndi
from shapely.geometry import shape, Polygon
from shapely.ops import unary_union
from tanaka_pipeline.preprocess import to_utm


def detect(z, res, cfg, diagnostics=False):
    valid = np.isfinite(z)
    n = 2 * int(np.ceil(cfg['radius_m']/res)) + 1
    lo = ndi.minimum_filter(np.where(valid,z,np.inf), size=n, mode='constant', cval=np.inf)
    hi = ndi.maximum_filter(np.where(valid,z,-np.inf), size=n, mode='constant', cval=-np.inf)
    support = ndi.uniform_filter(valid.astype(float), size=n, mode='constant')
    gy,gx=np.gradient(z,res,res)
    slope=np.degrees(np.arctan(np.hypot(gx,gy)))
    relative=z-lo
    mask=valid & (support>=cfg['min_valid_fraction']) & (slope<=cfg['max_slope_deg']) & (relative<=cfg['max_relative_elevation_m']) & ((hi-lo)>=cfg['min_local_relief_m'])
    labels,count=ndi.label(mask, structure=ndi.generate_binary_structure(2,1))
    sizes=np.bincount(labels.ravel()); keep=sizes*res**2>=cfg['min_component_m2']; keep[0]=False
    assessed = valid & (support>=cfg['min_valid_fraction']) & np.isfinite(slope) & np.isfinite(relative)
    result = (keep[labels],slope,relative)
    return (*result, assessed) if diagnostics else result


def grid(z, slope, mask, aff, size, threshold, hetero=None):
    footprint, flags, relief, deviation, opt = hetero if hetero else (mask, {}, None, None, {})
    # flat-top hexagons; size is vertex-to-vertex diameter; fixed UTM origin.
    r=size/2; dx=1.5*r; dy=np.sqrt(3)*r
    h,w=z.shape; left,top=aff.c,aff.f; right=left+w*aff.a; bottom=top+h*aff.e
    for i in range(int(np.floor((left-r)/dx)),int(np.ceil((right+r)/dx))+1):
        x=i*dx; offset=(i%2)*dy/2
        for j in range(int(np.floor((bottom-r-offset)/dy)),int(np.ceil((top+r-offset)/dy))+1):
            y=j*dy+offset
            c0=max(0,int(np.floor((x-r-left)/aff.a))); c1=min(w,int(np.ceil((x+r-left)/aff.a)))
            r0=max(0,int(np.floor((top-y-r)/(-aff.e)))); r1=min(h,int(np.ceil((top-y+r)/(-aff.e))))
            if c1<=c0 or r1<=r0: continue
            sl=np.s_[r0:r1,c0:c1]
            if not footprint[sl].any(): continue
            p=Polygon([(x+r*np.cos(k*np.pi/3),y+r*np.sin(k*np.pi/3)) for k in range(6)])
            from affine import Affine
            inside=geometry_mask([p],out_shape=z[sl].shape,transform=aff*Affine.translation(c0,r0),invert=True)
            valid=inside & np.isfinite(z[sl]); total=inside.sum()
            if not total: continue
            if not valid.any() and not hetero: continue
            share=float((inside & mask[sl]).sum()/total)
            if (inside & footprint[sl]).sum()/total<threshold: continue
            s=slope[sl][valid]; s=s[np.isfinite(s)]
            row = {'cell_id':f'{i}:{j}','coverage_pct':100*share,'valid_pct':100*valid.sum()/total,'mean_elev_m':float(z[sl][valid].mean()) if valid.any() else np.nan,'mean_slope_deg':float(s.mean()) if len(s) else np.nan}


            if hetero:
                domain=inside & footprint[sl]; denom=domain.sum()
                row['hole_pct']=100*float((domain & ~mask[sl]).sum()/denom)
                row['footprint_pct']=100*float(denom/total)
                row['elev_sd_m']=float(z[sl][valid].std()) if valid.any() else np.nan
                row['max_slope_deg']=float(s.max()) if len(s) else np.nan
                row['mean_relief_m']=float(relief[sl][valid].mean()) if valid.any() else np.nan
                row['mean_deviation_m']=float(deviation[sl][valid].mean()) if valid.any() else np.nan
                for key, flag in flags.items(): row[key+'_pct']=100*float((domain & flag[sl]).sum()/denom)
                from valley.terrain_classes import classify
                dv=domain & np.isfinite(z[sl]); ds=slope[sl][dv]; ds=ds[np.isfinite(ds)]
                row['domain_valid_pct']=100*float(dv.sum()/denom)
                row['mean_slope_deg']=float(ds.mean()) if len(ds) else np.nan
                row['mean_relief_m']=float(relief[sl][dv].mean()) if dv.any() else np.nan
                row['mean_deviation_m']=float(deviation[sl][dv].mean()) if dv.any() else np.nan
                row.update(classify(row,opt))
            yield p,row


def select_components(mask, aff, crs, cfg):
    """Select whole 4-connected components using explicit WGS84 seed points."""
    from rasterio.warp import transform
    from rasterio.transform import rowcol, xy
    labels, count = ndi.label(mask, structure=ndi.generate_binary_structure(2,1))
    mode = cfg.get('mode', 'all')
    if mode not in ('all', 'seeded'): raise ValueError('Unknown component selection mode')
    selected = set(range(1,count+1)) if mode == 'all' else set()
    records = []
    if mode == 'seeded':
        seeds = cfg.get('seeds', [])
        if not seeds: raise ValueError('Seeded selection requires seeds')
        limit = float(cfg.get('max_snap_distance_m',0))
        if limit < 0: raise ValueError('Negative snap distance')
        for seed in seeds:
            lon,lat = seed['lon'],seed['lat']
            xs,ys=transform('EPSG:4326',crs,[lon],[lat]); x,y=xs[0],ys[0]
            r,c=rowcol(aff,x,y)
            if not (0<=r<mask.shape[0] and 0<=c<mask.shape[1]): raise ValueError(f'Seed outside study extent: {seed}')
            radius=int(np.ceil(limit/aff.a))+1
            r0,c0=max(0,r-radius),max(0,c-radius)
            rr,cc=np.nonzero(mask[r0:r+radius+1,c0:c+radius+1]); rr+=r0; cc+=c0
            if labels[r,c]: cid=int(labels[r,c]); distance=0.0
            elif len(rr):
                xx,yy=xy(aff,rr,cc); d=np.hypot(np.asarray(xx)-x,np.asarray(yy)-y); k=int(np.argmin(d)); distance=float(d[k]); cid=int(labels[rr[k],cc[k]])
                if distance>limit: raise ValueError(f'No candidate within snap distance: {seed}')
            else: raise ValueError(f'No candidate near seed: {seed}')
            selected.add(cid); records.append({'seed':seed,'component_id':cid,'snap_distance_m':distance})
    return labels, np.isin(labels,list(selected)), selected, records


def configure_characterization(cfg):
    """Top-level switch overrides legacy nested enabled setting when present."""
    workflow = cfg.get('workflow', {})
    opt = cfg.get('valley_bottom', {})
    h = opt.get('heterogeneity', {})
    enabled = workflow.get('terrain_characterization', h.get('enabled', False))
    if not isinstance(enabled, bool):
        raise ValueError('workflow.terrain_characterization must be boolean')
    if enabled and not workflow.get('valley_delineation', False):
        raise ValueError('Terrain characterization requires valley_delineation')
    if opt:
        opt.setdefault('heterogeneity', {})['enabled'] = enabled
        if not enabled:
            opt['visualization']['show'] = False
    return enabled


def validate_visualization(cfg):
    opt=cfg['valley_bottom']; s=opt['visualization']; mode=s.get('color_by','uniform')
    if not s.get('show',False): return
    if not s.get('color'): raise ValueError('Set valley_bottom.visualization.color (uniform fallback)')
    if mode=='uniform': return
    from valley.terrain_classes import catalogue
    expected={code for dimension,code in catalogue() if dimension==mode}
    if not expected: raise ValueError(f'Unknown terrain mode: {mode}')
    if not opt.get('heterogeneity',{}).get('enabled',False):
        raise ValueError(f'{mode} requires valley_bottom.heterogeneity.enabled: true (use the v0.4.3+ configuration)')
    if not opt.get('hexagons',{}).get('enabled',False) or s['style'] not in ('dots','hexagons'):
        raise ValueError(f'{mode} requires enabled hexagons and style dots or hexagons')
    missing=expected-set(s.get('class_palettes',{}).get(mode,{}))
    if missing: raise ValueError(f'Missing palette entries for {mode}: {sorted(missing)}')


def run(cfg,area,dem_path,run_dir):
    opt=cfg['valley_bottom']; z,aff,crs=to_utm(dem_path,area,cfg['dem']['resolution_m']); res=aff.a
    if opt['method']!='experimental_local_relief': raise ValueError('Unsupported valley-bottom method')
    candidate,slope,relative,assessed=detect(z,res,opt['thresholds'],diagnostics=True); outputs=[]; layers={}
    labels,mask,selected,seeds=select_components(candidate,aff,crs,opt.get('selection',{}))
    polys=[shape(g) for g,v in shapes(mask.astype('uint8'),mask=mask,transform=aff)]; merged=unary_union(polys)
    hetero=None
    hopt=opt.get('heterogeneity',{})
    if hopt.get('enabled',False):
        from valley.heterogeneity import fields, sensitivity
        hetero=(*fields(z,slope,relative,mask,hopt),hopt)
        outputs.append(sensitivity(polys,hopt,run_dir/'valley_geometry_sensitivity.csv'))
    cells=list(grid(z,slope,mask,aff,opt['hexagons']['diameter_m'],opt['hexagons']['min_coverage_fraction'],hetero)) if opt['hexagons']['enabled'] else []
    from valley.spatial_grid import uid
    for p,a in cells:
        a['hex_uid']=uid(cfg['valley_uid'],crs,opt['hexagons']['diameter_m'],a['cell_id'])
    def layer(name, geoms, rows, kind):
        if not geoms: return
        fields={k:np.array([row[k] for row in rows]) for k in rows[0]}; fields['valley_uid']=np.array([cfg['valley_uid']]*len(rows),dtype=object)
        layers[name]=(np.array(geoms,dtype=object),fields,kind)
    if opt['export']['polygon']:
        components=[(shape(g),int(v)) for g,v in shapes(labels.astype('int32'),mask=candidate,transform=aff)]
        layer('valley_bottom_components',[p for p,c in components],[{'component_id':c,'selected':int(c in selected)} for p,c in components],'Polygon')
        layer('valley_bottom',[p for p,c in components if c in selected],[{'component_id':c,'status':'candidate_selected'} for p,c in components if c in selected],'Polygon')
    if opt['export']['hexagons']: layer('valley_hexagons',[p for p,a in cells],[a for p,a in cells],'Polygon')
    if opt['export']['raster']:
        for name, raster in [('candidate',candidate),('selected',mask)]:
            path=run_dir/f'valley_bottom_{name}.tif'
            with rasterio.open(path,'w',driver='GTiff',height=z.shape[0],width=z.shape[1],count=1,dtype='uint8',crs=crs,transform=aff,nodata=255,compress='deflate') as dst: dst.write(np.where(np.isfinite(z),raster,255).astype('uint8'),1)
            outputs.append(path)
    # Separate assessment status from the selected valley mask; no change to selection.
    status=np.where(~assessed, 3, np.where(mask, 1, np.where(candidate, 4, 2))).astype('uint8')
    if cfg.get('render',{}).get('posters',{}).get('spatial_grid',{}).get('enabled',False):
        path=run_dir/'valley_floor_status.tif'
        with rasterio.open(path,'w',driver='GTiff',height=z.shape[0],width=z.shape[1],count=1,dtype='uint8',crs=crs,transform=aff,compress='deflate') as dst:
            dst.write(status,1)
            dst.update_tags(classes='1 selected valley; 2 assessed excluded; 3 unassessed; 4 candidate not selected')
        outputs.append(path)
    stats={'method':opt['method'],'status':'experimental_candidate','area_km2':float(mask.sum()*res**2/1e6),'candidate_area_km2':float(candidate.sum()*res**2/1e6),'selected_component_ids':sorted(selected),'component_count':int(labels.max()),'seed_matches':seeds,'hexagon_count':len(cells),'parameters':opt,'touches_raster_edge':bool(mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any())}
    path=run_dir/'valley_bottom_metadata.json'; path.write_text(json.dumps(stats,indent=2)); outputs.append(path)
    if cfg.get('workflow',{}).get('geomorphometry',False):
        from valley.geomorphometry import run as measure
        files, quality = measure(cfg,z,slope,mask,polys,res,dem_path,run_dir)
        outputs.extend(files); stats['geomorphometry_quality']=quality
        path.write_text(json.dumps(stats,indent=2))
    return {'status':status,'transform':aff,'polygons':polys,'cells':cells,'style':opt['visualization'],'class_thresholds':hopt.get('class_thresholds',{})},layers,outputs,stats


def draw(ax, result):
    if not result or not result['style']['show']: return
    from matplotlib.collections import PolyCollection
    s=result['style']; style=s['style']; color=s['color']
    mode=s.get('color_by','uniform'); palette=s.get('class_palettes',{}).get(mode,{})
    if mode!='uniform' and result['cells']:
        if any(mode not in a for p,a in result['cells']): raise ValueError(f'Terrain fields missing for {mode}; enable heterogeneity and regenerate hexagons')
        colors=[palette[a[mode]] for p,a in result['cells']]
    else: colors=color
    if style=='dots':
        pts=[p.centroid for p,a in result['cells']]; ax.scatter([p.x for p in pts],[p.y for p in pts],s=s['dot_size'],c=colors,alpha=s['alpha'],zorder=s.get('zorder',4),linewidths=0)
    elif style in ('hexagons','polygon'):
        polys=[p for p,a in result['cells']] if style=='hexagons' else result['polygons']
        ax.add_collection(PolyCollection([np.asarray(p.exterior.coords) for p in polys],facecolors=colors if style=='hexagons' and isinstance(colors,list) else 'none',edgecolors=colors if style=='hexagons' else color,linewidths=s['outline_width'],alpha=s['alpha'],zorder=s.get('zorder',4)))
    else: raise ValueError('Unknown valley-bottom visualization style')
    if isinstance(colors,list) and style in ('dots','hexagons'):
        from matplotlib.patches import Patch
        from valley.terrain_classes import catalogue
        labels=catalogue()
        ranges={}
        if mode=='slope_class':
            edges=result.get('class_thresholds',{}).get('slope_deg')
            if edges is not None:
                a,b,c=edges
                ranges=dict(flat=f'0–<{a:g}°', gentle=f'{a:g}–<{b:g}°', moderate=f'{b:g}–<{c:g}°', steep=f'≥{c:g}°')
        def label(k):
            return labels[(mode,k)]+(f' ({ranges[k]})' if k in ranges else '')
        legend=ax.legend(handles=[Patch(facecolor=c,alpha=s['alpha'],label=label(k)) for k,c in palette.items()],loc=s.get('legend_location','lower right'),bbox_to_anchor=s.get('legend_anchor'),fontsize=7,title='Terrain slope (°)' if mode=='slope_class' else mode.replace('_',' ').capitalize())
        ax.add_artist(legend)
