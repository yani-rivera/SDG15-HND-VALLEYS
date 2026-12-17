# SDG15-HND-VALLEYS · Juticalpa–Catacamas · analysis release v1

**Valley:** Juticalpa–Catacamas, Olancho, Honduras (HN-VAL-JCAT-0001)
**Software:** SDG15-HND-VALLEYS v0.14 · **Author:** Yanira A Rivera (ORCID 0000-0003-3309-5256)
**Licences:** maps and data made by this work CC BY 4.0; code MIT; input data keep their own licences
(see `full_run/records/DATA_SOURCES.md`).

## What is in this record
- `full_run/`: one complete run of the pipeline, organized by theme. Start with `full_run/README.md` (every file)
  and `full_run/records/` (provenance, data sources, run report):
  - `terrain/`: GeoPackage for QGIS, interactive viewer, map posters
  - `valley/`: valley floor, measures, profiles, type and use
  - `land_use/`: land use on the floor per ICF map year, harmonized groups, change between years (tables)
  - `vegetation/`: seasonal greenness and moisture (Sentinel-2, Landsat)
  - `rain/`: CHIRPS monthly rain, normals, rain calendar

  Posters come in English (`en/`) and Spanish (`es/`).
- `chirps_input/`: the CHIRPS rain input as used, monthly GeoTIFFs clipped to the JCAT area, January 1981 to
  November 2026 (551 files, `chirps_YYYY_MM.tif`), so the rain analysis can be rerun without downloading.
  Source: Climate Hazards Center, UC Santa Barbara. Cite: Funk, C., Peterson, P., Landsfeld, M., et al. (2015).
  The climate hazards infrared precipitation with stations — a new environmental record for monitoring
  extremes. *Scientific Data* 2, 150066. https://doi.org/10.1038/sdata.2015.66
- `methodology/`: the methodology (PDF).
- The satellite composites used for the vegetation series are published as separate records (Sentinel-2,
  Landsat), linked below as "is derived from".

## Not included: rasters derived from ICF's maps
The land-use maps of the Instituto de Conservación Forestal (ICF), 2014, 2018 and 2024, were used for the
land-use and change analysis. This record holds every statistic computed from them (CSV tables in
`full_run/land_use/`), but **not the rasters derived from them** (the clipped land-use maps, the harmonized group
maps and the change map). No explicit licence for redistributing them was found. The original maps can be
downloaded from ICF:
- ICF forest monitoring (SIGMOF), forest cover: https://sigmof.icf.gob.hn/reportes/cobertura-forestal/
- ICF geoportal: https://geoportal.icf.gob.hn/

With those maps and the code (MIT, in this record's software version), the derived rasters can be remade exactly
(`full_run/records/provenance.json` lists the settings).

## Known limits of this version
- **2026 is incomplete.** December 2026 is not finished, and CHIRPS December 2026 is not yet
  published. A later version will complete the year.
- **Type and use are automatic drafts**, pending review. The thresholds and the ICF crosswalks are not yet
  calibrated in the field.
- **Monthly vegetation series:** this version holds the seasonal series. The monthly tables and posters will be
  added in a later version (the monthly composites are already in the composites records).

---

# SDG15-HND-VALLEYS · Juticalpa–Catacamas · publicación del análisis v1

**Valle:** Juticalpa–Catacamas, Olancho, Honduras (HN-VAL-JCAT-0001)
**Programa:** SDG15-HND-VALLEYS v0.14 · **Autora:** Yanira A Rivera (ORCID 0000-0003-3309-5256)
**Licencias:** mapas y datos de este trabajo CC BY 4.0; código MIT; los datos de entrada conservan sus propias
licencias (ver `full_run/records/DATA_SOURCES.md`).

## Qué contiene este registro
- `full_run/`: una corrida completa, organizada por tema. Empiece por `full_run/README.md` (todos los archivos)
  y `full_run/records/` (procedencia, fuentes de datos, informe de la corrida):
  - `terrain/`: GeoPackage para QGIS, visor interactivo, pósteres del mapa
  - `valley/`: fondo del valle, medidas, perfiles, tipo y uso
  - `land_use/`: uso de la tierra en el fondo por año de mapa del ICF, grupos armonizados, cambio entre años (tablas)
  - `vegetation/`: verdor y humedad por estación (Sentinel-2, Landsat)
  - `rain/`: lluvia mensual CHIRPS, normales, calendario de lluvias

  Los pósteres vienen en inglés (`en/`) y en español (`es/`).
- `chirps_input/`: la lluvia CHIRPS tal como se usó, GeoTIFF mensuales recortados al área de JCAT, de enero de
  1981 a noviembre de 2026 (551 archivos, `chirps_AAAA_MM.tif`), para repetir el análisis de lluvia sin
  descargar nada. Fuente: Climate Hazards Center, UC Santa Barbara. Citar: Funk, C., Peterson, P., Landsfeld,
  M., et al. (2015). The climate hazards infrared precipitation with stations — a new environmental record for
  monitoring extremes. *Scientific Data* 2, 150066. https://doi.org/10.1038/sdata.2015.66
- `methodology/`: la metodología (PDF).
- Los compuestos satelitales usados para las series de vegetación se publican en registros aparte (Sentinel-2,
  Landsat), enlazados abajo como "se deriva de".

## No incluido: rásteres derivados de los mapas del ICF
Los mapas de cobertura y uso de la tierra del Instituto de Conservación Forestal (ICF) de 2014, 2018 y 2024 se
usaron para el análisis de uso y de cambio. Este registro contiene todas las estadísticas calculadas con ellos
(tablas CSV en `full_run/land_use/`), pero **no los rásteres derivados** (los mapas de uso recortados, los mapas
de grupos armonizados y el mapa de cambio). No se encontró una licencia explícita que permita redistribuirlos.
Los mapas originales se pueden descargar del ICF:
- Monitoreo forestal del ICF (SIGMOF), cobertura forestal: https://sigmof.icf.gob.hn/reportes/cobertura-forestal/
- Geoportal del ICF: https://geoportal.icf.gob.hn/

Con esos mapas y el código (MIT, versión indicada en este registro), los rásteres derivados se pueden rehacer
exactamente (`full_run/records/provenance.json` registra la configuración).

## Límites conocidos de esta versión
- **2026 está incompleto.** Diciembre de 2026 no ha terminado, y CHIRPS de diciembre de 2026 aún no
  se publica. Una versión posterior completará el año.
- **El tipo y el uso son borradores automáticos**, pendientes de revisión. Los umbrales y las tablas de
  equivalencia del ICF aún no están calibrados en campo.
- **Series mensuales de vegetación:** esta versión contiene las series por estación. Las tablas y pósteres
  mensuales se agregarán en una versión posterior (los compuestos mensuales ya están en los registros de
  compuestos).
