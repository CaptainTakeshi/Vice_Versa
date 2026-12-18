# Paper Florida map sources

This record covers the generators in [tools/paperfl](../tools/paperfl/) and the 17 December 2026 data pull for `/Game/ViceVersa/Maps/L_PaperFlorida`. It describes generated layers. Import and runtime checks are separate.

The map uses projected meters at 100 Unreal units per meter. The origin is Tampa International Airport at 27.975469° N, 82.533248° W. The generators use WGS 84 / UTM zone 17N (EPSG 32617), with east positive X and south positive Y. The importer checks the Ocean Drive spawn against Unreal GeoReferencing. The single planar projection introduces distance distortion across Florida, especially in the western Panhandle. Elevation, street grades and building interiors are outside these datasets and generators.

## Finding the detailed neighborhoods

In the editor use **Tools → Paper Florida → Ocean Drive** to return to the starting neighborhood. The menu also has seven city views and **State overview**. During map opening, allow a few seconds for the editor to load the map actors. A camera above 20 km, outside the map or at the Tampa origin resets to Ocean Drive. The editor shows the full map while World Partition streams cells around the player in game. The points below are on generated pavement in world centimeters. Only Ocean Drive has a player start.

| Neighborhood | X, Y in cm | Footprints | Road segments | Mapped sidewalks | Mapped crossings |
| --- | --- | ---: | ---: | ---: | ---: |
| South Beach, Ocean Drive | `23796315, 24378121` | 845 | 307 | 418 | 235 |
| Tampa | `739766, 301645` | 418 | 1,135 | 769 | 75 |
| Downtown Miami | `23173862, 24451360` | 386 | 791 | 349 | 81 |
| Key West | `6959547, 37942724` | 3,133 | 561 | 146 | 32 |
| Orlando | `11382236, -6179194` | 480 | 796 | 153 | 65 |
| Jacksonville | `8778342, -25989375` | 453 | 734 | 140 | 51 |
| Tallahassee | `-16423861, -27677250` | 738 | 1,064 | 291 | 193 |
| Pensacola | `-44695228, -28555095` | 1,058 | 779 | 107 | 92 |
| **Total** | | **7,511** | **6,167** | **2,373** | **824** |

Counts come from `Saved/PaperFL/streets/stats.json` and `Saved/PaperFL/city_stats.json`. A single street can contribute multiple segments. Counts exclude the statewide highway layer and exclude supplemental sidewalks drawn from road class. South Beach covers about 1 × 2 km. Each other area covers a 1.5 × 1.5 km square, clipped at water. The statewide OSM extract cached as `streets/florida.osm.pbf` is separate from these eight generated neighborhoods.

## Screenshots

Editor captures of `/Game/ViceVersa/Maps/L_PaperFlorida`, taken 18 December 2026 with the **Tools → Paper Florida** views:

| View | Image |
| --- | --- |
| Ocean Drive, South Beach | ![Ocean Drive, South Beach](screenshots/paper-florida-ocean-drive.webp) |
| Downtown Miami | ![Downtown Miami](screenshots/paper-florida-miami.webp) |
| Tampa | ![Tampa](screenshots/paper-florida-tampa.webp) |
| Key West | ![Key West](screenshots/paper-florida-key-west.webp) |
| Orlando | ![Orlando](screenshots/paper-florida-orlando.webp) |
| Florida state overview | ![Florida state overview](screenshots/paper-florida-state-overview.webp) |

## Credits and licenses

* Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [Overture Maps Foundation](https://overturemaps.org/). The [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) covers OSM data. Overture lists its Base, Buildings and Transportation themes under ODbL and lists additional upstream credits, including Microsoft Global ML Building Footprints and Esri Community Maps contributors, in its [attribution guide](https://docs.overturemaps.org/attribution/). These generators use release `2026-12-16.0`. See the [OSMF attribution guidance for games](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines#Computer_games_and_simulations) when preparing player-facing credits. Review the ODbL provisions on sharing adapted databases before distributing data.
* © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. [Zanaga et al. (2022), ESA WorldCover 10 m 2021 v200](https://doi.org/10.5281/zenodo.7254221), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Overture's general credit lists 2020. The Florida land-cover records examined in this release identify version 2021 in `sources`. The project selects, simplifies, clips, recolors and triangulates patches. See [ESA's data and acknowledgment guidance](https://esa-worldcover.org/en/data-access).
* Shoreline © Florida Fish and Wildlife Conservation Commission. Boundary and highway data come from the U.S. Census Bureau. The individual sources are linked below. This file documents provenance and does not add a credits screen to the game.

## Geography and interpretation

| Layer | Inputs and processing | Limits and authored details |
| --- | --- | --- |
| Florida ground | [FWC Florida Shoreline 1:12,000, polygon layer 2](https://gis.myfwc.com/hosting/rest/services/Open_Data/Florida_Shoreline_1to12000_Scale_Polygon/MapServer/2). The generator processed 15,470 source features, repaired invalid geometry and triangulated 40 km tiles. | Flat ground with mapped water openings. Simplification tolerances are 1 m on the Miami Beach island, 2 m on southern islands selected by latitude and 5 m elsewhere. Some inland waters and small coastal details are missing. Feature counts include mainland polygons and do not measure island count. |
| Northern boundary | Shared state lines from [Census TIGERweb](https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer/0), simplified to 25 m. The backdrop uses [2025 state cartographic boundaries, 1:500,000](https://www.census.gov/geographies/mapping-files/2025/geo/carto-boundary-file.html). | A roughly 12 km strip of Georgia and Alabama hides the map edge. Gap fill, trees, collision panels and highway closure signs are scenery. Signs are placed on selected highway approaches about 50 m from mapped endpoints. `drape_edge.py` extends the bottoms of sign posts and tree-line cards to the lowest terrain along each bottom edge, including 32 m grid seams. |
| Regional cover | Overture Base `land_cover`, derived from ESA WorldCover. The script selects large urban, forest, mangrove, crop and wetland patches and clips them to the ground. The projected area of the resulting triangles is about 108,430 km². | Region-scale color overlay. Generalization, a green margin at water edges and the underlying green fill limit block-level fidelity. |
| Major routes | [2025 Florida primary and secondary roads](https://www2.census.gov/geo/tiger/TIGER2025/PRISECROADS/tl_2025_12_prisecroads.zip) plus [Palm Beach County All Roads](https://www2.census.gov/geo/tiger/TIGER2025/ROADS/tl_2025_12099_roads.zip) for a US 1 connection. The selection includes S1100, US routes and the MacArthur Causeway connection. | Centerlines become flat ribbons with nominal 13 m or 11 m widths. Simplification uses 2.8 m or 0.65 m around the Keys. Statewide bridge decks, paint and crossings are approximations; district bridge decks are recovered separately (next row). No statewide ramp or traffic network is supplied. |
| Ocean Drive | [OSM map API extract](https://api.openstreetmap.org/api/0.6/map?bbox=-80.136,25.771,-80.126,25.789) and Overture Buildings. The spawn is [node 99135642](https://www.openstreetmap.org/node/99135642). Local sand and foam use the mapped OSM beach edge where it extends beyond the FWC coastline. | Road widths use defaults, with supplemental sidewalks along selected streets. The district includes 357 mapped tree positions and 147 inferred positions. Street props follow mapped points with clearance checks. The stop-sign offsets and the Ocean Drive / 10th Street sign location are inferred. Palms, umbrellas, towels, facades and lifeguard tower shapes are illustrative. |
| Other urban areas | Overture Buildings `building`, Transportation `segment` and Base `water` in seven 1.5 km squares around Tampa, downtown Miami, Key West, Orlando, Jacksonville, Tallahassee and Pensacola. | Road widths and supplemental walks follow street classes. Across the eight areas, 4,626 footprints use source heights, 134 use floor counts, 2,741 use defaults and 10 lifeguard towers use custom forms. These areas cover selected neighborhoods only. |
| District bridges | Overture Transportation `segment` road flags (`is_bridge`) and width rules in the seven 1.5 km city squares, from the cached `2026-12-16.0` Florida road file. `tools/paperfl/bridge_gaps.py` adds a 3.6 cm road-colour strip only where a flagged bridge centerline has no deck; `cities.py` dry-land clipping had removed those decks. | Generated in `Saved/PaperFL/bridge_gaps.json`, not yet imported into `L_PaperFlorida`: 18 tiles and 433 triangles in Tampa (6), Miami (5), Orlando (5), Jacksonville (1) and Pensacola (1). Key West and Tallahassee had no gap. Decks are flat strips on the road layer, not surveyed clearance. |

The [2025 Miami-Dade Woolpert aerial](https://imageserverintra.miamidade.gov/arcgis/rest/services/WGS1984_WebMercator/2025_Woolpert_WGS1984_WebMercator/ImageServer), [City of Miami Beach Lummus Park guide](https://www.miamibeachfl.gov/city-hall/parks-and-recreation/parks-facilities-directory/lummus-park/) and existing Google overview reference sheet informed visual checks. The generators do not trace or embed those images.

## Marine and sky references

The [Miami-Dade artificial reef catalog](https://www.miamidade.gov/resources/environment/documents/artificial-reef-catalog.pdf#page=6) locates José Cuervo Reef at 25°46.134′ N, 80°07.694′ W, with 20 ft depth and 9 ft relief. The [county buoy listing](https://miamidade.gov/global/environment/reefs/mooring-buoy-locations.page) and [dive-site description](https://divespots.com/jose-cuervo/) give local context. The [Florida Museum bluestriped grunt profile](https://www.floridamuseum.ufl.edu/discover-fish/species-profiles/bluestriped-grunt/) informed fish design. The depth gauge reports the catalog's 20 ft (6.1 m) floor and the name José Cuervo Reef inside the inscribed disk of the 26-sided reef platform (radius 10.72 m around world 23,821,356.84, 24,505,106.44 cm). The procedural habitat shelf around the platform is capped to fit the 35 m reef mesh. Reef layout, individual animals, vegetation, nearby seafloor, cloud cutouts and wave effects are artistic interpretations. The map contains no statewide survey of marine life or bathymetry.

## Reproducing the layers

Run the scripts from the project root with Python 3.12, NumPy, Shapely 2.2 and DuckDB 2.0.1 with `spatial` and `httpfs`. Run each as `python tools/paperfl/coast.py`, substituting the next script name in order. Generated files in `Saved/PaperFL/` may be overwritten. Preserve the source cache with a release if exact reproduction matters. OSM, FWC and TIGERweb endpoints are live, and Overture queries require access to the pinned S3 release.

| Order | Scripts | Outputs under `Saved/PaperFL/` |
| --- | --- | --- |
| 1 | `coast.py` | `coast.json`, `border.json`, `beach.json`, `miamibeach.geojson`, `coast_stats.json` |
| 2 | `streets.py`, then `beach.py` and `furniture.py` | `streets/scene.json`, `streets/walks.json`, `streets/trees.json`, `streets/shore.json`, `streets/stats.json`, `detail.json`, `furniture.json` |
| 3 | `routes.py`, `border.py`, `cover.py`, `cities.py`, `marine.py`, `backdrop.py` | `routes.json`, `edge.json`, `cover.json`, `cities.json`, `city_stats.json`, `marine.json`, `backdrop.json` |
| 4 | `drape_edge.py`, `bridge_gaps.py` (after step 3 and `state_streets.py`) | `bridge_gaps.json` (18 bridge deck tiles, 433 triangles; not yet imported). `drape_edge.py` reads `edge.json` in memory, checks it and returns the fixed 26 treeline tiles for `editor.py` re-import; it writes no file. |

The ten mesh files contain 862 source meshes. Use these counts to check a regenerated cache. World Partition loads a subset at runtime. `drape_edge.py` fits the 26 tree-line tiles to `Elevation.pft`, `Cover.pft` and `Border.pft`; it reports 26 treeline tiles, 25 closures, 76,843 cards and 64,557 raised groups. `bridge_gaps.py` recovers the district bridge decks that dry-land clipping removed and writes them to `Saved/PaperFL/bridge_gaps.json` for import.

| Mesh file stem | Meshes | Contents |
| --- | ---: | --- |
| `coast` | 172 | 143 ground and 29 northern backdrop tiles |
| `backdrop` | 1 | Distant mainland from Census cartographic boundaries, without gameplay collision |
| `routes` | 208 | Major roads and paint |
| `edge` | 52 | 26 tree lines and 26 invisible barriers |
| `cover` | 139 | Land-cover patches |
| `streets/scene` | 53 | 26 building and 27 road meshes |
| `detail` | 37 | Palms, sea foam and umbrellas |
| `furniture` | 22 | South Beach street furniture |
| `cities` | 175 | 25 meshes for each of the seven additional districts |
| `marine` | 3 | Clouds and sun, reef, school of fish |

For editor imports, `editor.py` expects the open World Partition map, its configured GeoReferencing actor and PIE stopped. Use the project's live-editor workflow. Call `environment()`, then `load_tiles()` with the mesh file stems above in bounded batches, then `local_detail()`. For example, `load_tiles('coast', 0, 12)` processes indices 0 through 11. The importer skips actor labels already in the level, including unloaded World Partition descriptors. Regenerating JSON alone does not refresh previously imported geometry.

The importer applies `pavement.py` to local road and town meshes. It keeps the horizontal layout intact and places asphalt, curbs and paint below the car's 5 cm clearance. Run `python tools/paperfl/pavement.py` to check the adjustment against the cached source tiles. With changes saved, `check.py` starts a VibeUE walk scenario. Poll its scenario ID separately and inspect the game capture.
