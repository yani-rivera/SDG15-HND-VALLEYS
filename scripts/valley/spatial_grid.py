"""Independent neutral grid poster and stable lattice identifiers."""
import math
import numpy as np


def configure(cfg):
    opt=cfg.get('render',{}).get('posters',{}).get('spatial_grid',{})
    enabled=opt.get('enabled',False)
    if not isinstance(enabled,bool): raise ValueError('spatial_grid.enabled must be boolean')
    if enabled:
        if not cfg.get('workflow',{}).get('valley_delineation',False): raise ValueError('Spatial grid requires valley delineation')
        if cfg.get('workflow',{}).get('terrain_characterization',False): raise ValueError('Neutral grid requires terrain_characterization: false')
        b=cfg['valley_bottom']; h=b['hexagons']; h['enabled']=True
        if not math.isfinite(float(h['diameter_m'])) or float(h['diameter_m'])<=0: raise ValueError('Invalid hexagon diameter')
        if not 0<=float(h['min_coverage_fraction'])<=1: raise ValueError('Invalid coverage threshold')
        b['export']['hexagons']=True
        from tanaka_pipeline.export import export_config
        if 'gpkg' not in export_config(cfg)['formats']: raise ValueError('Spatial grid requires enabled GeoPackage export')
    return enabled


def uid(valley,crs,diameter,cell):
    return f'{valley}-HEX-{str(crs).replace(":", "")}-D{float(diameter).hex()}-{cell}'


def palette(cfg):
    from matplotlib.colors import is_color_like
    r=cfg['render']
    defaults={'selected':'#B8C9A9','excluded':r['background'],
              'nodata':'#9B6C91','unselected':'#D9C8AA','hex_outline':'#52634A'}
    overrides=r.get('posters',{}).get('spatial_grid',{}).get('colors',{})
    if not isinstance(overrides,dict) or set(overrides)-set(defaults):
        raise ValueError('Invalid spatial_grid.colors keys')
    defaults.update(overrides)
    if not all(is_color_like(v) for v in defaults.values()):
        raise ValueError('Invalid spatial_grid color')
    return defaults


def render(cfg,area,bottom,crs,labels,out_base):
    """One poster per language in render.languages (see i18n.poster_path)."""
    from common.i18n import languages, poster_path
    paths=[]
    for lang in languages(cfg):
        paths+=render_one(cfg,area,bottom,crs,labels,poster_path(cfg,out_base,lang),lang)
    return paths


def render_one(cfg,area,bottom,crs,labels,out_base,lang='en'):
    import matplotlib.pyplot as plt
    from common.i18n import t as tr, area_text, comma, num      # t is the map's top edge here
    cm=comma(cfg,lang)
    from matplotlib.collections import PolyCollection
    from matplotlib.colors import ListedColormap, BoundaryNorm
    from matplotlib.patches import Patch
    from tanaka_pipeline.render import set_font
    from tanaka_pipeline.labels import draw_labels
    from tanaka_pipeline.legend import add_north_star
    r=cfg['render']; set_font(r); bg=r['background']; tc=r['title_color']
    cells=bottom['cells']; polys=bottom['polygons']
    if not cells: raise ValueError('No hexagons meet the coverage threshold')
    bounds=np.array([p.bounds for p in polys]+[p.bounds for p,a in cells]); l,b=bounds[:,:2].min(axis=0); x,t=bounds[:,2:].max(axis=0)
    pad=max(x-l,t-b)*.04; l-=pad; b-=pad; x+=pad; t+=pad
    w=max(10,float(r['figure_width_in'])); mh=w*.94*(t-b)/(x-l); h=mh+4.0
    fig=plt.figure(figsize=(w,h),facecolor=bg)
    gs=fig.add_gridspec(4,1,height_ratios=[1.0,mh,2.1,.6],left=.035,right=.965,top=.98,bottom=.025,hspace=.08)
    title,ax,leg,foot=[fig.add_subplot(gs[i]) for i in range(4)]
    for panel in (title,ax,leg,foot): panel.axis('off'); panel.set_facecolor(bg)
    pal=palette(cfg)
    colors=[pal[k] for k in ('selected','excluded','nodata','unselected')]
    if 'status' in bottom:
        a=bottom['transform']; st=bottom['status']; hh,ww=st.shape
        ax.imshow(st,extent=(a.c,a.c+ww*a.a,a.f+hh*a.e,a.f),cmap=ListedColormap(colors),norm=BoundaryNorm([.5,1.5,2.5,3.5,4.5],4),interpolation='nearest')
    ax.add_collection(PolyCollection([np.asarray(p.exterior.coords) for p,a in cells],facecolors='none',edgecolors=pal['hex_outline'],linewidths=.25,alpha=.65))
    ax.set(xlim=(l,x),ylim=(b,t),aspect='equal')
    if labels: draw_labels(ax,labels,crs,(l,x,b,t),tc,bg,float(r.get('label_fontsize',8.5)))
    nc=dict(r.get('north_star',{})); nc.update({'corner':'top-left'}); nc.update(r.get('posters',{}).get('spatial_grid',{}).get('north_star',{}))
    if nc.get('show',True): add_north_star(ax,nc,tc,bg,bg)
    km=10**math.floor(math.log10((x-l)/4000)); length=km*1000; sx=l+.04*(x-l); sy=b+.04*(t-b)
    ax.plot([sx,sx+length],[sy,sy],color=tc,lw=2); ax.text(sx+length/2,sy,f'{km:g} km',ha='center',va='bottom',color=tc,fontsize=8)
    title.text(.5,.82,area_text(area,'title',lang),ha='center',va='center',fontsize=23,weight='bold',color=tc)
    title.text(.5,.48,tr('grid_title',lang),ha='center',va='center',fontsize=15,color=tc)
    title.text(.5,.15,area_text(area,'subtitle',lang),ha='center',va='center',fontsize=11,color=tc)
    opt=cfg['valley_bottom']; d=opt['hexagons']['diameter_m']; threshold=opt['hexagons']['min_coverage_fraction']; q=opt.get('thresholds',{})
    handles=[Patch(facecolor='none',edgecolor=pal['hex_outline'],label=tr('grid_hex',lang,thr=f'{threshold:.0%}')),Patch(facecolor=colors[0],label=tr('grid_selected',lang)),Patch(facecolor=colors[1],edgecolor='#aaa',label=tr('grid_excluded',lang)),Patch(facecolor=colors[2],label=tr('grid_nodata',lang)),Patch(facecolor=colors[3],label=tr('grid_unselected',lang))]
    leg.legend(handles=handles,loc='upper center',ncol=2,fontsize=8,frameon=False,labelcolor=tc)
    if q:
        leg.text(.5,.42,tr('grid_criteria',lang,method=opt.get('method',''),mode=opt.get('selection',{}).get('mode','all')),ha='center',fontsize=9,weight='bold',color=tc)
        leg.text(.5,.27,tr('grid_rule1',lang,slope=num(q['max_slope_deg'],'g',cm),rel=num(q['max_relative_elevation_m'],'g',cm),relief=num(q['min_local_relief_m'],'g',cm)),ha='center',fontsize=9,color=tc)
        leg.text(.5,.12,tr('grid_rule2',lang,radius=num(q['radius_m'],'g',cm),valid=f"{q['min_valid_fraction']:.0%}",comp=num(q['min_component_m2']/1e6,'g',cm)),ha='center',fontsize=9,color=tc)
    foot.text(.5,.78,tr('grid_cells',lang,n=num(len(cells),',d',cm),d=num(d,'g',cm),uid=cfg["valley_uid"],crs=crs),ha='center',fontsize=9,color=tc)
    foot.text(.5,.25,tr('grid_foot',lang,version=(__import__('pathlib').Path(__file__).resolve().parents[2]/'VERSION').read_text(encoding='utf-8').strip()),ha='center',fontsize=8,color=tc)
    from common.poster_sign import sign
    sign(fig, tc)                                            # logo + name from render.signature (v0.12.15)
    paths=[]
    for fmt in r['formats']:
        path=f'{out_base}.{fmt}'; fig.savefig(path,dpi=r['dpi'],facecolor=bg); paths.append(path)
    plt.close(fig); return paths
