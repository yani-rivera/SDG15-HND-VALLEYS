# Honduras Valley Catalogue v0.1.0

Draft research register, 2026-12-14. Copy the CSVs into the existing catalogs/ directory after checking for name collisions. Do not overwrite areas.csv. UTF-8 CSV; identifiers are strings (retain leading zeroes). Empty fields mean missing, not zero. Semicolon separates reference IDs.

## Evidence and limitations
The nine dimensions are a project taxonomy informed by literature, not an ISO taxonomy. References indicate conceptual background, not endorsement of every proposed class. All thresholds require calibration; GEN, STR and PRC require independent geological evidence. DRN needs basin-scale hydrography. PLN shape descriptors can coexist. U-shaped geometry does not imply glacial origin. ENC is topographic, not hydrological closure. All ten inventory entries are candidates; possible overlapping or nested valleys must be resolved. Area IDs are tentative mappings to existing areas.csv; blanks require reconciliation. No valley polygons or administrative intersections were supplied. All 90 assessments are intentionally NOT_ASSESSED; UNKNOWN means an assessment was attempted but inconclusive. Do not mix status codes with substantive classes. Multiple substantive codes may be recorded where dimension cardinality permits; use separate assessment IDs.

## FAIR and integration
Keep raw DEM cache unchanged; register the exact cached input using SHA-256 and relative path. Publish the source DEM subject to redistribution rights, and document analysis and cartographic transformations separately. Use unsmoothed reprojected elevation for scientific metrics unless method specifies otherwise. Store valley polygons, floor polygons and administrative boundaries separately; map bounding boxes are not valley boundaries. Calculate intersections using a documented equal-area CRS or geodesic areas. Percentage denominator is the entire valley polygon. Record geometry versions and evidence. Never infer administrative coverage from a name. Preserve stable valley IDs after validation; do not recycle retired IDs. ISO 19110/19112 public abstracts were consulted, not full conformity assessed. ISO subdivision values checked against secondary snapshot, INE codes against official table. No municipality or river IDs invented.

## Keys
valleys: valley_uid; departments: department_iso; dimensions: dimension_code; classes: (dimension_code,class_code); assessments: assessment_id; references: reference_id. Relationship tables use the two entity IDs plus version where relevant. All reference IDs point to references.csv.

See DATA_DICTIONARY.md for column inventory. No DEM or pipeline code is modified or bundled in this catalogue-only release.
