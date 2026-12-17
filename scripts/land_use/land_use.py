"""ICF native classes, projected pixel-centre area estimates and independent posters."""
import csv,json,math
from pathlib import Path
import numpy as np
import rasterio as rio
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
from rasterio.windows import from_bounds
from shapely.ops import unary_union
from tanaka_pipeline.config import resolve


def configure(cfg):
    w=cfg.get('workflow',{}); opt=cfg.get('land_use',{})
    for k in ('land_use_satellite','land_use_comparison'):
        if w.get(k,False): raise NotImplementedError(k+' is pending')
    if not w.get('land_use_icf',False): return False
    if not w.get('valley_delineation',False): raise ValueError('ICF requires valley delineation')
    if not opt.get('sources'): raise ValueError('Configure land_use.sources')
    from common.data_sources import check_origins                   # v0.12.17: every ICF year must say where it came from
    missing=check_origins(cfg)
    if missing: raise ValueError('Where the ICF maps came from is required:\n  '+'\n  '.join(missing)+'\n  (see config/land_use_change_example.yaml, land_use.origins)')
    for year,path in opt['sources'].items():
        if int(year) not in (2014,2018,2024): raise ValueError('Unsupported ICF year')
        if not resolve(cfg,path).is_file(): raise FileNotFoundError(resolve(cfg,path))
    cfg['valley_bottom']['hexagons']['enabled']=True
    return True


def run(cfg,area,bottom,crs,labels,out):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    from matplotlib.colors import ListedColormap,BoundaryNorm
    from tanaka_pipeline.labels import draw_labels
    from tanaka_pipeline.legend import add_north_star
    opt=cfg['land_use']; out=Path(out); paths=[]
    geom=unary_union(bottom['polygons']); l,b,r,t=geom.bounds
    if not rio.crs.CRS.from_user_input(crs).is_projected: raise ValueError('Projected metric CRS required')
    for year,path in opt['sources'].items():
        year=int(year); srcpath=resolve(cfg,path); res=float(opt.get('resolution_m',10))
        if not math.isfinite(res) or res<=0: raise ValueError('Invalid resolution')
        x=math.floor(l/res)*res; y=math.ceil(t/res)*res; width=math.ceil((r-x)/res); height=math.ceil((y-b)/res); aff=from_origin(x,y,res,res)
        if width*height>100_000_000: raise ValueError('ICF window too large; increase resolution or reduce extent')
        with open(Path(__file__).resolve().parents[2]/'catalogs/land_use'/f'icf_{year}_classes.csv',encoding='utf-8-sig',newline='') as f: classes={int(a['code']):a for a in csv.DictReader(f)}
        with rio.open(srcpath) as src:
            with WarpedVRT(src,crs=crs,transform=aff,width=width,height=height,resampling=Resampling.nearest,src_nodata=src.nodata if src.nodata is not None else 0,nodata=0) as vrt: arr=vrt.read(1)
        mask=geometry_mask([geom],out_shape=arr.shape,transform=aff,invert=True); arr[~mask]=0
        unknown=set(np.unique(arr))-set(classes)-{0}
        if unknown: raise ValueError(f'Unknown ICF {year} codes: {unknown}')
        def counts(a,m): return np.bincount(a[m],minlength=256)
        total=counts(arr,mask); base=out/f'land_use_{year}'
        def write_rows(suffix,items):
            p=Path(str(base)+suffix); paths.append(p)
            with p.open('w',newline='',encoding='utf-8-sig') as f:
                w=csv.writer(f); w.writerow(['valley_uid','hex_uid','year','code','label_es','pixels','area_m2','pct_domain','pct_valid'])
                for uid,c in items:
                    n=c.sum(); valid=n-c[0]
                    for k in [0,*classes]:
                        w.writerow([cfg['valley_uid'],uid,year,k,classes[k]['label_es'] if k else 'NoData',int(c[k]),c[k]*res**2,100*c[k]/n if n else '',100*c[k]/valid if valid and k else ''])
        write_rows('_valley.csv',[('',total)])
        def cell_counts():
            for p,a in bottom['cells']:
                win=from_bounds(*p.bounds,transform=aff); c0=max(0,math.floor(win.col_off)); r0=max(0,math.floor(win.row_off)); c1=min(width,math.ceil(win.col_off+win.width)); r1=min(height,math.ceil(win.row_off+win.height))
                if c1<=c0 or r1<=r0: continue
                sl=np.s_[r0:r1,c0:c1]; m=geometry_mask([p],out_shape=arr[sl].shape,transform=aff*rio.Affine.translation(c0,r0),invert=True)&mask[sl]
                yield a['hex_uid'],counts(arr[sl],m)
        write_rows('_hex.csv',cell_counts())
        p=Path(str(base)+'.tif'); paths.append(p)
        with rio.open(p,'w',driver='GTiff',width=width,height=height,count=1,dtype='uint8',crs=crs,transform=aff,nodata=0,compress='lzw') as dst: dst.write(arr,1); dst.write_colormap(1,{0:(0,0,0,0),**{k:tuple(int(a[c]) for c in ('red','green','blue'))+(255,) for k,a in classes.items()}})
        p=Path(str(base)+'_metadata.json'); paths.append(p); p.write_text(json.dumps({'source':str(srcpath),'year':year,'resolution_m':res,'crs':str(crs),'method':'nearest neighbour; pixel centre inclusion; projected area estimate','valley_geometry_area_m2':geom.area,'domain_pixels':int(total.sum()),'nodata_pixels':int(total[0]),'hex_count':len(bottom['cells']),'hex_coverage_threshold':cfg['valley_bottom']['hexagons']['min_coverage_fraction']},indent=2))
        if cfg.get('render',{}).get('posters',{}).get('land_use',{}).get('enabled',True):
            from common.i18n import languages, poster_path          # v0.13.0: one poster per language
            for lang in languages(cfg):
                paths+=poster(cfg,area,year,arr,total,classes,labels,crs,(x,y,width,height,res),poster_path(cfg,base,lang),lang)
    return paths


def poster(cfg,area,year,arr,total,classes,labels,crs,grid,base,lang='en'):
    """Land use and land cover of one ICF year on the floor. ICF class names stay as ICF published them."""
    import math
    import numpy as np
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap, BoundaryNorm
    from matplotlib.patches import Patch
    from tanaka_pipeline.labels import draw_labels
    from tanaka_pipeline.legend import add_north_star
    from common.i18n import t, area_text, comma, num
    x,y,width,height,res=grid
    cm=comma(cfg,lang); paths=[]
    colors=['#ffffff']*256
    for k,a in classes.items(): colors[k]='#%02x%02x%02x'%tuple(int(a[c]) for c in ('red','green','blue'))
    valid=total.sum()-total[0]
    present=[(k,a) for k,a in classes.items() if total[k] and valid]
    def pct(k):
        v=100*total[k]/valid
        return '<'+num(0.1,'.1f',cm)+'%' if 0<v<0.1 else num(v,'.1f',cm)+'%'
    handles=[Patch(facecolor=colors[k],edgecolor='#888888',label=f"{a['label_es']} · {pct(k)}") for k,a in present]
    rows=max(1,math.ceil(len(handles)/2))
    legend_h=0.30*rows+0.25
    fig=plt.figure(figsize=(14,7.5+legend_h)); bg=cfg['render']['background']; fg=cfg['render']['title_color']; fig.patch.set_facecolor(bg)
    gs=fig.add_gridspec(4,1,height_ratios=[1.2,5.8,legend_h,0.5],left=.035,right=.965,bottom=.025,top=.98,hspace=.12)
    title_ax,ax,leg_ax,foot_ax=[fig.add_subplot(gs[i]) for i in range(4)]
    for panel in (title_ax,ax,leg_ax,foot_ax): panel.set_facecolor(bg); panel.axis('off')
    title_ax.text(.5,.82,area_text(area,'title',lang),ha='center',va='center',fontsize=23,color=fg,weight='bold')
    title_ax.text(.5,.48,t('lu_title',lang,year=year),ha='center',va='center',fontsize=15,color=fg)
    title_ax.text(.5,.15,area_text(area,'subtitle',lang),ha='center',va='center',fontsize=11,color=fg)
    ax.imshow(np.ma.masked_equal(arr,0),extent=(x,x+width*res,y-height*res,y),cmap=ListedColormap(colors),norm=BoundaryNorm(np.arange(257)-.5,256),interpolation='nearest')
    if labels: draw_labels(ax,labels,crs,(x,x+width*res,y-height*res,y),fg,bg,8)
    ncfg=dict(cfg['render'].get('north_star', {}))
    ncfg.update(cfg['render'].get('posters',{}).get('land_use',{}).get('north_star',{'corner':'top-left'}))
    if ncfg.get('show',True):
        add_north_star(ax,ncfg,fg,bg,bg).set_gid('north_star')
    span=width*res; target=span*.15; power=10**math.floor(math.log10(target)); length=max(v*power for v in (1,2,5) if v*power<=target)
    frac=length/span
    ax.plot([.04,.04+frac],[.05,.05],transform=ax.transAxes,color=fg,lw=2)
    ax.text(.04+frac/2,.065,f'{length/1000:g} km' if length>=1000 else f'{length:g} m',transform=ax.transAxes,ha='center',va='bottom',color=fg,fontsize=8)
    if handles: leg_ax.legend(handles=handles,loc='center',ncol=2,fontsize=9,frameon=False,labelcolor=fg,columnspacing=2)
    else: leg_ax.text(.5,.5,t('lu_none',lang),ha='center',color=fg)
    coverage=100*valid/total.sum() if total.sum() else 0
    foot_ax.text(.5,.72,t('lu_foot1',lang,area=num(valid*res**2/1e6,',.2f',cm),cov=num(coverage,'.2f',cm),year=year,res=num(res,'g',cm)),ha='center',va='center',fontsize=9,color=fg)
    version=(Path(__file__).resolve().parents[2]/'VERSION').read_text(encoding='utf-8').strip()
    foot_ax.text(.5,.18,t('lu_foot2',lang,version=version),ha='center',va='center',fontsize=8,color=fg)
    from common.poster_sign import sign
    sign(fig, fg)                                    # logo + name from render.signature (v0.12.15)
    for fmt in cfg['render']['formats']:
        p=Path(str(base)+'.'+fmt); fig.savefig(p,dpi=cfg['render']['dpi'],facecolor=fig.get_facecolor()); paths.append(p)
    plt.close(fig)
    return paths
