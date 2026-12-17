"""Optional poster band; reads current-run outputs, never assigns classes.

v0.13.0: units shown as symbols (° not "degree"), rounding per unit (render.valley_summary.decimals),
labels from catalogs/labels/labels.csv (lang), and the classification line:
  1. classes approved in valley_assessments.csv, if any;
  2. else render.valley_summary.type_text, the wording you approved ({en: ..., es: ...});
  3. else, with suggest_type: true, the type read from the measures with the same rules as
     valley_profile.csv (geomorphometry.shape: landform_types, elongated_min, oval_min,
     branched_min_arms), marked "suggested by the measures; pending review";
  4. else "Pending review".
A suggestion is never written to valley_assessments.csv: only a reviewed class goes there.

    render:
      valley_summary:
        decimals: {km2: 2, km: 1, m: 0, deg: 1}     # defaults shown
        suggest_type: true
        # type_text: {en: "elongated open corridor valley", es: "valle corredor alargado y abierto"}
"""
from common.paths import run_id as _run_id   # v0.14.0: theme folders
import csv
import math

DEFAULTS = ['FLOOR_AREA','FLOOR_MAJOR_EXTENT','FLOOR_MINOR_EXTENT','FLOOR_ELEV_MEAN','FLOOR_SLOPE_MEAN','FLOOR_ELONGATION']
LABELS = dict(zip(DEFAULTS, ['Valley floor','Major extent','Minor extent','Mean elevation','Mean slope','Length-to-width']))
LABELS.update({'FLOOR_CENTERLINE_LENGTH':'Length along valley','FLOOR_MEAN_WIDTH':'Mean width',
               'FLOOR_ELONGATION_CL':'Length-to-width','FLOOR_ARM_COUNT':'Arms',
               'FLOOR_ENCLOSURE':'Enclosed by higher ground','FLOOR_SURROUND_RELIEF':'Surrounding relief',
               'FLOOR_DROP':'Edges dropping away','FLOOR_REGIONAL_POSITION':'Height in the region'})

UNIT_ALIASES = {'km²':'km2','degree':'deg','degrees':'deg','°':'deg','meter':'m','metre':'m','1':''}
UNIT_SYMBOLS = {'km2':'km²','deg':'°','':''}
DECIMALS = {'km2':2,'km':1,'m':0,'deg':1}


def prepare(cfg, run_dir):
    opt = cfg['render'].get('valley_summary', {})
    if not opt.get('show', False): return None
    def read(name):
        with (run_dir/name).open(newline='', encoding='utf-8-sig') as f: return list(csv.DictReader(f))
    def current(rows):
        if not rows or any(r['valley_uid'] != cfg['valley_uid'] or r['run_id'] != _run_id(run_dir) for r in rows):
            raise ValueError('Poster summary requires current-run valley data')
        return rows
    metrics = {r['metric_code']:r for r in current(read('valley_metrics.csv'))}
    columns = int(opt.get('columns',3))
    if not 1 <= columns <= 4: raise ValueError('valley_summary.columns must be 1–4')
    items=[]
    for code in opt.get('measures',DEFAULTS):
        r=metrics.get(code)
        if r is None: raise ValueError(f'Poster summary metric not computed: {code}')
        v=float(r['value']) if r['value'] else math.nan
        u=UNIT_ALIASES.get(r['unit'],r['unit'])
        dec=int({**DECIMALS,**(opt.get('decimals') or {})}.get(u,2))
        value=(f'{v:,.{dec}f}'+('' if u=='deg' else ' ')+UNIT_SYMBOLS.get(u,u)).strip() if math.isfinite(v) else 'N/A'
        if code=='FLOOR_ELONGATION': value=f'{1/v:.2f} : 1' if math.isfinite(v) and v>0 else 'N/A'
        if code=='FLOOR_ELONGATION_CL': value=f'{v:.1f} : 1' if math.isfinite(v) else 'N/A'
        if code=='FLOOR_ARM_COUNT': value=f'{int(v)}' if math.isfinite(v) else 'N/A'
        if code in ('FLOOR_ENCLOSURE','FLOOR_DROP'): value=f'{100*v:.0f}%' if math.isfinite(v) else 'N/A'
        if code=='FLOOR_REGIONAL_POSITION': value=('regional_higher',f'{100*v:.0f}') if math.isfinite(v) else 'N/A'
        items.append((code,value))
    classes=[]
    if opt.get('show_classification',True) and (run_dir/'valley_assessments.csv').exists():
        for r in current(read('valley_assessments.csv')):
            if r['class_code'] not in ('NOT_ASSESSED','UNKNOWN',''):
                classes.append(r['class_code'].replace('_',' ').title())
    flags=sorted({r['quality_flag'] for r in metrics.values()}-{'not_flagged',''})
    return dict(items=items, columns=columns, classes=classes, show_classification=opt.get('show_classification',True),
                type_text=opt.get('type_text') or None,
                suggested=suggest(metrics, opt, (cfg.get('geomorphometry') or {}).get('shape')) if opt.get('suggest_type', True) and not classes else None,
                note_tail=cfg['valley_uid']+(' · '+', '.join(flags) if flags else ''))


def _value(metrics, code):
    r=metrics.get(code)
    try: v=float(r['value'])
    except (TypeError, ValueError, KeyError): return math.nan
    return v


def suggest(metrics, opt, shape_opt=None):
    """The type read from the measures with the pipeline's own rules (valley_shape.form_label and
    geomorphometry.shape.landform_types), so the poster and valley_profile.csv always agree.
    Returns {'kind': landform type, 'shape': [words]} or None if the measures are missing."""
    from valley.valley_shape import landform_type, DEFAULT_TYPES
    so = shape_opt or {}
    m = {k: _value(metrics, k) for k in metrics}
    m = {k: v for k, v in m.items() if math.isfinite(v)}
    e, arms = m.get('FLOOR_ELONGATION_CL'), m.get('FLOOR_ARM_COUNT')
    shape = []
    if e is not None:
        if arms == 0 or e < float(so.get('oval_min', 1.5)): shape.append('basin-shaped')
        elif e >= float(so.get('elongated_min', 3)): shape.append('elongated')
        else: shape.append('oval')
    if arms is not None and arms >= int(so.get('branched_min_arms', 3)): shape.append('branched')
    kind = landform_type(m, so.get('landform_types', DEFAULT_TYPES))[0] if 'FLOOR_ENCLOSURE' in m else None
    mins = float(so.get('ring_min_valid', .7))                    # same check as valley_profile.csv
    small = kind is not None and min(m.get('FLOOR_RING_VALID_FRACTION', 0), m.get('FLOOR_REGIONAL_VALID_FRACTION', 0)) < mins
    return {'kind': kind, 'shape': shape, 'window_check': small} if (kind or shape) else None


def _word(text, lang):
    """A type or shape word in that language (catalogue key lf_<words>), English if not catalogued."""
    from common.i18n import t
    try: return t('lf_' + text.replace(' ', '_').replace('-', '_'), lang)
    except KeyError: return text


def classification_line(summary, lang='en'):
    from common.i18n import t
    if summary['classes']:
        return t('classification',lang)+': '+' · '.join(summary['classes'])
    tt=summary.get('type_text')
    if tt:
        txt=tt.get(lang) or tt.get('en') if isinstance(tt,dict) else str(tt)
        return f"{t('type_word',lang)}: {txt}"
    sg=summary.get('suggested')
    if sg:
        shape=', '.join(_word(w,lang) for w in sg['shape'])
        txt=_word(sg['kind'],lang)+(f' ({shape})' if shape else '') if sg['kind'] else shape
        if sg.get('window_check'): txt+=' — '+t('window_check',lang)
        return f"{t('type_word',lang)}: {txt} — {t('suggested',lang)}"
    return t('classification',lang)+': '+t('pending_review',lang)

def height(summary):
    return 0 if summary is None else .65+.58*math.ceil(len(summary['items'])/summary['columns'])+(.35 if summary['show_classification'] else 0)

def draw(fig, summary, base, fig_h, color, lang='en', use_comma=False):
    if summary is None: return
    from common.i18n import t, num
    h=height(summary); cols=summary['columns']
    def text(x,y,s,**kw): fig.text(x,(base+y)/fig_h,s,ha='center',va='center',color=color,**kw)
    text(.5,h-.20,t('summary_title',lang),fontsize=10,fontweight='bold')
    for i,(code,value) in enumerate(summary['items']):
        x=(i%cols+.5)/cols; y=h-.57-(i//cols)*.58
        try: label=t(code,lang)
        except KeyError: label=code.replace('FLOOR_','').replace('_',' ').title()
        if isinstance(value,tuple): value=t(value[0],lang,pct=value[1])
        elif use_comma: value=num_text(value)
        text(x,y,value,fontsize=15,fontweight='bold'); text(x,y-.22,label,fontsize=8)
    if summary['show_classification']:
        text(.5,.39,classification_line(summary,lang),fontsize=8)
    text(.5,.14,t('experimental',lang)+' · '+summary['note_tail'],fontsize=7,alpha=.8)


def num_text(s):
    """1,234.5 km² -> 1.234,5 km² (decimal comma), leaving the ratio colon alone."""
    return s.replace(',', '\0').replace('.', ',').replace('\0', '.')
