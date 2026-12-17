"""Independent experimental terrain descriptors; no genetic interpretation."""
import csv
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]

def catalogue():
    with (ROOT/'catalogs/terrain_classification/terrain_classes.csv').open() as f:
        rows=list(csv.DictReader(f))
    with (ROOT/'catalogs/quality_flags/quality_definitions.csv').open() as f:
        rows+=list(csv.DictReader(f))
    return {(r['dimension'],r['code']):r['label'] for r in rows}

def classify(row,opt):
    t=opt['class_thresholds']
    def band(value,edges,names):
        return names[np.searchsorted(edges,value,side='right')] if np.isfinite(value) else 'unknown'
    return dict(slope_class=band(row['mean_slope_deg'],t['slope_deg'],['flat','gentle','moderate','steep']), position_class=band(row['mean_deviation_m'],t['position_m'],['depression','lower','intermediate','elevated']), ruggedness_class=band(row['mean_relief_m'],t['relief_m'],['smooth','moderate','high']), delineation_class=band(row['hole_pct'],t['hole_pct'],['selected','mixed','excluded']), quality_class='missing' if row['domain_valid_pct']==0 else ('uncertain' if row['domain_valid_pct']<100*opt['min_valid_fraction'] or row['uncertain_pct']>=100*opt['flag_fraction'] else 'valid'))
