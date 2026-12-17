"""Valley-specific validation and unsmoothed terrain profiles."""
import csv, json, re, shutil
from pathlib import Path
import numpy as np
from tanaka_pipeline.config import resolve
from tanaka_pipeline.preprocess import to_utm
from tanaka_pipeline.graph import profile_data
from tanaka_pipeline.provenance import file_sha256

def validate(cfg):
    with (resolve(cfg,cfg['catalogs']['valley_measures']) / 'valleys.csv').open(encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    matches=[r for r in rows if r['valley_uid']==cfg['valley_uid'] and r['area_id']==cfg['area_id']]
    if len(matches)!=1: raise ValueError('valley_uid and area_id must match exactly one catalogue row')
    items=cfg['render']['elevation_graph'].get('profiles',{}).get('items',[])
    ids=set()
    for p in items:
        if not p.get('enabled',True): continue
        if not re.fullmatch(r'[A-Za-z0-9_-]+',p['id']) or p['id'] in ids: raise ValueError('Invalid or duplicate profile ID')
        ids.add(p['id'])
        if p['line']['from']==p['line']['to']: raise ValueError('Profile endpoints must differ')
    return matches[0]

def profiles(cfg,area,dem_path,run_dir):
    """Unsmoothed profiles: one CSV each (data) and the profiles poster in each language (v0.14.0)."""
    arr,aff,crs=to_utm(dem_path,area,cfg['dem']['resolution_m'])
    results=[]; outputs=[]; graphs=[]
    opts=cfg["render"]["elevation_graph"].get("profiles",{})
    items=[p for p in opts.get('items',[]) if p.get('enabled',True)]
    if not items: return outputs,results,graphs
    for p in items:
        g=profile_data(arr,aff,crs,{'profile':{**p,'show_on_map':p.get('show_on_map',True),'colors':p.get('colors','map')}})
        if not np.isfinite(g['elev_m']).all(): raise ValueError(f"Profile {p['id']} intersects missing DEM values")
        g.update(id=p['id'], valley_uid=cfg['valley_uid'], profile_type=p['type'], labels={'profile_title':p['name']})
        graphs.append(g)
        path=run_dir/f"profile_{p['id']}.csv"
        with path.open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f); w.writerow(['valley_uid','profile_id','distance_m','elevation_m','lon','lat'])
            for d,z,x,y in zip(g['dist_m'],g['elev_m'],g['lon'],g['lat']): w.writerow([cfg['valley_uid'],p['id'],d,z if np.isfinite(z) else '',x,y])
        outputs.append(path)
        results.append({'id':p['id'],'type':p['type'],'length_m':float(g['dist_m'][-1]),'valid_samples':int(np.isfinite(g['elev_m']).sum()),'status':'preliminary','dem_sha256':file_sha256(dem_path)})
    if opts.get("shared_elevation_scale",True):
        bounds=(min(g["elev_m"].min() for g in graphs),max(g["elev_m"].max() for g in graphs))
        for g in graphs: g["shared_bounds"]=bounds
    from common.i18n import languages, poster_path
    for lang in languages(cfg):
        outputs.append(profiles_poster(cfg,items,graphs,opts,poster_path(cfg,run_dir/'scientific_profiles',lang),lang))
    return outputs,results,graphs


def profiles_poster(cfg,items,graphs,opts,base,lang='en'):
    """All profiles stacked; titles from name_<lang> when given, axes from the label catalogue."""
    import matplotlib.pyplot as plt
    from common.i18n import t, comma, tick_formatter
    fig,axes=plt.subplots(len(items),1,squeeze=False,figsize=(opts.get("figure_width_in",10),opts.get("height_per_profile_in",2.8)*len(items)),sharey=opts.get('shared_elevation_scale',True))
    cm=comma(cfg,lang)
    for p,g,ax in zip(items,graphs,axes[:,0]):
        ax.plot(g['dist_m']/1000,g['elev_m'])
        ax.set(title=p.get(f'name_{lang}') or p['name'],xlabel=t('distance_km',lang),ylabel=t('elevation_m',lang))
        ax.yaxis.set_major_formatter(tick_formatter(',.0f',cm)); ax.xaxis.set_major_formatter(tick_formatter('g',cm))
        ax.grid(alpha=opts.get("grid_alpha",.2))
    fig.tight_layout()
    from common.poster_sign import sign
    sign(fig, cfg['render'].get('title_color', '#2b2620') if not str(cfg['render'].get('title_color', '')).startswith('auto') else '#2b2620')
    path=Path(str(base)+'.png'); fig.savefig(path,dpi=opts.get("dpi",180)); plt.close(fig)
    return path
