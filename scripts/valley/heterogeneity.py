"""Experimental footprint diagnostics; flags are not geological interpretations."""
import numpy as np
from scipy import ndimage as ndi
from shapely.geometry import Polygon
import csv

def fields(z,slope,relative,mask,opt):
    footprint=ndi.binary_fill_holes(mask)
    n=2*int(opt['local_radius_cells'])+1
    valid=np.isfinite(z)
    lo=ndi.minimum_filter(np.where(valid,z,np.inf),size=n)
    hi=ndi.maximum_filter(np.where(valid,z,-np.inf),size=n)
    count=ndi.uniform_filter(valid.astype(float),size=n)
    mean=ndi.uniform_filter(np.where(valid,z,0.),size=n)/np.maximum(count,1e-12)
    return footprint, {'elevated':relative>opt['elevated_m'],'steep':slope>opt['steep_deg'],'depression':z-mean < -opt['depression_m'],'rugged':hi-lo>opt['rugged_relief_m'],'uncertain':(~valid)|(count<opt['min_valid_fraction'])|(~np.isfinite(slope))},hi-lo,z-mean

def sensitivity(polys,opt,path):
    rows=[]
    for minimum in opt['hole_min_area_m2']:
        for tolerance in opt['simplify_m']:
            parts=[Polygon(p.exterior,[r for r in p.interiors if Polygon(r).area>=minimum]) for p in polys]
            parts=[p.simplify(tolerance,preserve_topology=True) for p in parts]
            area=sum(p.area for p in parts); ext=sum(p.exterior.length for p in parts)
            rows.append(dict(hole_min_area_m2=minimum,simplify_m=tolerance,area_km2=area/1e6,exterior_km=ext/1000,total_perimeter_km=sum(p.length for p in parts)/1000,hole_count=sum(len(p.interiors) for p in parts),exterior_compactness=4*np.pi*sum(Polygon(p.exterior).area for p in parts)/ext**2 if ext else None))
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    return path
