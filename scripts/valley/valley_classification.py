"""Assisted assessment: evidence inventory, no uncalibrated automatic assignments."""
from common.paths import run_id as _run_id   # v0.14.0: theme folders
import csv
from datetime import datetime, timezone
from tanaka_pipeline.config import resolve


def assess(cfg, run_dir, profiles):
    catalog = resolve(cfg, cfg['catalogs']['valley_measures'])
    def read(path):
        with path.open(encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))
    dimensions = read(catalog / 'classification_dimensions.csv')
    classes = read(catalog / 'valley_classifications.csv')
    template = read(catalog / 'valley_assessments.csv')
    metrics = read(run_dir / 'valley_metrics.csv')
    by_code = {r['metric_code']: r for r in metrics}
    if any(r['valley_uid'] != cfg['valley_uid'] or r['run_id'] != _run_id(run_dir) for r in metrics):
        raise ValueError('Assessment requires metrics from the current valley and run')
    flags = sorted({r['quality_flag'] for r in metrics})
    trans = [p['id'] for p in profiles if p['type'] == 'transverse']
    long = [p['id'] for p in profiles if p['type'] == 'longitudinal']
    def evidence(ids):
        return '; '.join(f'{k}={by_code[k]["value"]} {by_code[k]["unit"]}' for k in ids if k in by_code)
    plan = evidence(['FLOOR_MAJOR_EXTENT','FLOOR_MINOR_EXTENT','FLOOR_ELONGATION','FLOOR_EXTERIOR_COMPACTNESS'])
    profile_refs = lambda ids: '; '.join(f'profile_{i}.csv' for i in ids)
    info = {'PLN': (plan, 'valley_metrics.csv', 'Review candidate geometry and completeness'),
            'CXS': ('', profile_refs(trans), 'Review multiple representative transverse profiles'),
            'SYM': ('', profile_refs(trans), 'Review opposing sides of representative transverse profiles'),
            'LNG': ('', profile_refs(long), 'Verify axis alignment and downstream direction'),
            'ENC': ('', '', 'Define surrounding valley boundary and assess barriers')}
    rows = []
    for d in dimensions:
        code = d['dimension_code']
        values, locator, action = info.get(code, ('', '', 'Obtain external evidence: '+d['evidence_required']))
        allowed = [r['class_code'] for r in classes if r['dimension_code']==code and r['class_code'] not in ('UNKNOWN','NOT_ASSESSED')]
        old = next((r for r in template if r['valley_uid']==cfg['valley_uid'] and r['dimension_code']==code), {})
        rows.append(dict(assessment_id=old.get('assessment_id') or f'{cfg["valley_uid"]}-{code}', valley_uid=cfg['valley_uid'], dimension_code=code, class_code='NOT_ASSESSED', method='assisted_review', status='pending_review' if locator else 'evidence_required', confidence='', evidence_reference_id='', evidence_locator=locator, assessment_date='', taxonomy_version=old.get('taxonomy_version') or '0.1.0', run_id=_run_id(run_dir), quality_flags=';'.join(flags), available_measurements=values, allowed_classes=';'.join(allowed), review_action=action, reference_candidates=d['reference_ids']))
    path = run_dir / 'valley_assessments.csv'
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        w=csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    return path
