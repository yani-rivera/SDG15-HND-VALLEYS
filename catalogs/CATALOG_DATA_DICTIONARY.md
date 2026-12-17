# Data dictionary

All IDs and codes are text; dates ISO 8601; longitude/latitude decimal degrees WGS84; area km²; percentages 0–100; metric value numeric with explicit unit; SHA-256 lowercase hexadecimal. Status and confidence are text; confidence is intentionally unset pending rubric.

## references.csv
`reference_id`, `citation`, `url`, `scope`

## countries.csv
`country_iso2`, `country_name`, `reference_id`

## departments.csv
`country_iso2`, `department_iso`, `department_ine`, `department_name`, `reference_ids`

## classification_dimensions.csv
`dimension_code`, `name`, `definition`, `evidence_required`, `reference_ids`, `cardinality`

## valley_classifications.csv
`dimension_code`, `class_code`, `definition`, `reference_ids`, `definition_origin`, `threshold_status`

## valleys.csv
`valley_uid`, `area_id`, `valley_name`, `country_iso2`, `inventory_status`, `boundary_status`, `reference_id`

## valley_assessments.csv
`assessment_id`, `valley_uid`, `dimension_code`, `class_code`, `method`, `status`, `confidence`, `evidence_reference_id`, `evidence_locator`, `assessment_date`, `taxonomy_version`

## valley_departments.csv
`valley_uid`, `department_iso`, `area_km2`, `percent_of_valley`, `boundary_version`, `evidence_reference_id`

## municipalities.csv
`municipality_ine`, `department_iso`, `municipality_name`, `reference_id`

## valley_municipalities.csv
`valley_uid`, `municipality_ine`, `area_km2`, `percent_of_valley`, `boundary_version`, `evidence_reference_id`

## rivers.csv (planned, not used yet)
`river_uid`, `river_name`, `external_id`, `reference_id`

## valley_rivers.csv (planned, not used yet)
`valley_uid`, `river_uid`, `relationship`, `evidence_reference_id`

## watersheds.csv (planned, not used yet)
`watershed_uid`, `watershed_name`, `external_id`, `reference_id`

## valley_watersheds.csv (planned, not used yet)
`valley_uid`, `watershed_uid`, `area_km2`, `percent_of_valley`, `evidence_reference_id`

## valley_relationships.csv
`parent_valley_uid`, `child_valley_uid`, `relationship`, `evidence_reference_id`

## valley_metrics.csv
`valley_uid`, `metric_code`, `value`, `unit`, `dem_sha256`, `method_version`, `geometry_version`, `run_id`

## profiles.csv
`valley_uid`, `profile_id`, `orientation`, `start_lon`, `start_lat`, `end_lon`, `end_lat`, `dem_sha256`, `run_id`


## metric_definitions.csv
`metric_code`, `unit`, `definition`, `reference_ids`, `method_status`