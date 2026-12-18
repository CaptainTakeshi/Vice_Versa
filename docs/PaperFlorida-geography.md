# Paper Florida statewide geography

The five files in `Content/ViceVersa/Geography/` provide indexed data for nearby terrain and scenery. The runtime loads Buildings, Streets, Elevation and Cover. `Border.pft` is a sparse PFE1 elevation override for the northern border backdrop; the runtime applies it to streamed tiles near the border, and `tools/paperfl/drape_edge.py` also reads it to drape the edge meshes. Buildings and streets leave room for the [eight separately generated neighborhoods](PaperFlorida-sources.md). The counts below describe the exported data, independently of how many tiles Unreal draws.

| File | Magic | Nonempty tiles | Bytes | Coverage |
| --- | --- | ---: | ---: | --- |
| Buildings.pft | PFB1 | 209,753 | 489,289,828 | 8,344,395 exterior rings |
| Streets.pft | PFS1 | 344,800 | 267,334,656 | 5,557,204 line records from 3,199,963 source segments |
| Elevation.pft | PFE1 | 565,091 | 340,184,798 | 140,195,834 distinct land nodes |
| Cover.pft | PFC1 | 564,382 | 158,026,976 | 140,195,625 classified land cells |
| Border.pft | PFE1 | 2,401 | 1,445,418 | Sparse height overrides for the northern border backdrop (scenery); the runtime also applies them in its 3 x 3 tile neighbourhood |

![Editor state overview of the Paper Florida map: the 1:1 Florida landmass with land-cover colours and water](screenshots/paper-florida-state-overview.webp)

*Editor state overview of `/Game/ViceVersa/Maps/L_PaperFlorida` (18 December 2026).*

## Runtime terrain rules

`ViceVersaGeography.cpp` reads the nine `Cover.pft` tiles around each terrain tile. A raised elevation node is reset to 0 when any of the four land-cover cells touching it has code 0 (missing land). This keeps the FWC shoreline where the 32 m grid raises a node beside water or outside the state land mask. The runtime also applies `Border.pft` heights (578-byte, 17 x 17 tiles) to nodes in its 3 x 3 tile neighbourhood, with the same 400 m district feather as the other heights. `tools/paperfl/drape_edge.py` repeats these rules when it drapes the edge meshes.

## Sources, credits and limits

* **Buildings and streets.** © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), Overture Maps Foundation. Overture release `2026-12-16.0`, Buildings, Transportation and Base themes, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See [Overture's upstream credits](https://docs.overturemaps.org/attribution/), including Microsoft Global ML Building Footprints and Esri Community Maps contributors. Review [game attribution guidance](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines#Computer_games_and_simulations) and ODbL database sharing terms before distribution.
* **Heights.** 5,737,669 exteriors use a source height, 62,326 use floor counts at 3.35 m per floor and 2,544,400 use defaults based on type or area. The exporter filters by centroid and spans the courtyards of 4,670 footprints. The file omits interiors.
* **Roads and paths.** Before splitting lines at tile boundaries, the exporter counted 327,354 mapped sidewalk ranges and 218,960 crossing ranges. It added 554,340 inferred sidewalk underlays along selected urban roads without a mapped path near the midpoint. Only 7,857 ranges had source width rules. Other widths use defaults. Bridge and tunnel flags indicate structure type, and levels indicate stacking order.
* **Land mask.** Shoreline © Florida Fish and Wildlife Conservation Commission, [1:12,000 polygons](https://gis.myfwc.com/hosting/rest/services/Open_Data/Florida_Shoreline_1to12000_Scale_Polygon/MapServer/2), simplified by 1–5 m. Streets use the [U.S. Census Bureau TIGERweb state boundary](https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer/0).
* **Elevation.** U.S. Geological Survey [3DEP](https://www.usgs.gov/3dep-product-news), [U.S. public domain](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits). The exporter bilinearly samples 28 one-arc-second bare-earth rasters. Heights reference NAVD88 without a local tide correction. All sampled land nodes had data. A 32 m grid can miss small islands, curbs and abrupt grade changes.
* **Land cover.** © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. [Zanaga et al. (2022), ESA WorldCover 10 m 2021 v200](https://doi.org/10.5281/zenodo.7254221), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Eight [ESA rasters](https://esa-worldcover.org/en/data-access) were reprojected, sampled at cell centers and clipped to land. Class 10 indicates tree cover, without individual tree positions. ESA classifies 3,647,729 cells inside the land mask as water.

## Tile format

WGS 84 / UTM 17N (EPSG 32617) uses Tampa International Airport (27.975469° N, 82.533248° W) as the local origin. X increases east and Y south. One projected meter equals 100 Unreal units. Distortion increases in the western Panhandle.

Each little-endian file starts with `<4sIII` (magic, 512 m tile size, tile count, raster step in meters or zero). Each sorted `<iiQII` directory entry holds signed X and Y tile indices, absolute payload byte offset, byte length and record or sample count. Floor each world coordinate divided by 51,200 cm to get its index. Each layer omits empty tiles independently.

| Payload | Encoding |
| --- | --- |
| PFB1 | Per exterior, `<HH` height in decimeters and vertex count, then clockwise `<ii` local XY centimeter pairs with implicit closure. Vertices may extend beyond the centroid tile. |
| PFS1 | Per line, `<HHBB` full width in centimeters, vertex count, kind and flags, then `<ii` local XY centimeter pairs. Kinds 0–4 mean road, walk, crossing, cycle and highway. Flag masks 1, 2 and 4 mean bridge, tunnel and inferred walk. If mask 128 is set, level is `((flags >> 3) & 15) - 5`. |
| PFE1 | 17 × 17 signed 16-bit centimeter heights at 32 m intervals, including shared edges. −32768 means missing or masked. |
| PFC1 | 16 × 16 unsigned bytes at 32 m cell centers. Codes are 0 missing, 10 trees, 20 shrubs, 30 grass, 40 crops, 50 built, 60 bare or sparse, 80 water, 90 wetland and 95 mangroves. |

Both grids store rows from north to south, each running west to east. Center and corner sampling leave 731 shoreline tiles with elevation only and 22 with cover only.

## Checkout and rebuild

The `.pft` files use Git LFS. Check the sizes above after checkout. If you have small pointer files, run `git lfs pull --include="Content/ViceVersa/Geography/*.pft"` against a remote holding the objects. The game needs the binary files. Git ignores the generator cache under `Saved/PaperFL/`.

Run [the generators](../tools/paperfl/) with assertions enabled. Tested with Python 3.12.10, NumPy 2.5.5, Shapely 2.2.0, Pillow 13.0.0 and DuckDB 2.0.1 with the matching `spatial` and `httpfs` extensions installed.

1. For a clean rebuild, use an empty working directory and absolute script paths. Each script reads and writes relative to the current directory. From the project root, `python tools/paperfl/state_buildings.py` verifies an existing file and checks local statistics when available. It builds only if the file is absent. The other three exporters replace existing outputs after validation.
2. Run `coast.py` for the FWC land mesh and Census boundaries, then `cover.py` for the street generator's urban filter. This filter queries Overture Base on every run. Run `state_buildings.py`, `state_streets.py`, `state_elevation.py` and `state_cover.py` in turn. Compare the outputs with the table above.
3. For offline builds, retain about 2.63 GB under `Saved/PaperFL/`. Preserve `coast.json`, `cover.json`, all of `fwc/` and the Parquet, GeoTIFF and `stats.json` files under `state/<layer>/`. Skip the first two scripts when those caches are complete. Elevation uses the raw FWC pages to select rasters. Streets needs `fwc/states.geojson` and `cover.json` even when `Cover.pft` exists.

Cold builds require the pinned Overture S3 release, ESA, USGS, FWC and Census services. USGS `current` and live boundaries can change. Parallel input ordering can also change binary record order. Preserve the original LFS objects for byte-identical copies.
