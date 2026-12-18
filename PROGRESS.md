# PROGRESS.md

Updated 2026-12-18. The earlier phase plan below describes the deleted L_ViceVersa map. The user requested a clean new world and approved the new default paths.

## Paper Florida

The new editor and game default is `/Game/ViceVersa/Maps/L_PaperFlorida`. Tools > Paper Florida > Ocean Drive brings the camera to South Beach. World Partition uses a 256 m grid with a 768 m loading range. After a guarded level reload, 877 actor descriptors and 862 imported meshes were verified. Eight ground checks and a two-way northern border collision check passed.

The [source and coverage guide](docs/PaperFlorida-sources.md) lists the measured inputs and estimates. The coast, major routes and land-cover layers span the state. Detailed streets and building exteriors cover eight neighborhoods. Height defaults, inferred road widths, flat terrain and bridges, stylized façades, and procedural marine habitats remain approximations. The former airport and deleted map were not restored.

The PIE walk scenario `20261217T201108Z-D5D9E78B` moved 5.06 m. Corrected pavement allowed the car to travel beyond the previous 90 cm obstruction. On the RTX 3070 the 600-frame 1080p PIE sample `Saved/Profiling/CSV/Profile(20261217_151211).csv` averaged 71.41 fps with one 47.85 ms frame and a local memory peak of 4,120 MiB. This sample predates the final extension of the northern backdrop. A packaged statewide benchmark, full street coverage, surveyed elevations and bathymetry remain outstanding.

### Fixes (2026-12-18)

On 18 December the 26 re-draped treeline tiles were re-imported into the existing treeline meshes, and the map and 25 external actor packages were re-saved (commit `8460ab4e`; `Saved/Logs/Vice_Versa.log` shows the treeline mesh updates). The shoreline and reef fixes are C++ code changes. The bridge decks exist only as generated data in `Saved/PaperFL/bridge_gaps.json` and are not imported into `L_PaperFlorida` yet.

- **Bridge decks.** New tool `tools/paperfl/bridge_gaps.py` runs after `cities.py`, `routes.py` and `state_streets.py`. It reads Overture `2026-12-16.0` `is_bridge` flags and width rules, and adds 3.6 cm road-layer strips only where a flagged bridge centerline has no deck inside the seven 1.5 km district squares. Output `Saved/PaperFL/bridge_gaps.json` (generated, not yet imported into the map): 18 tiles and 433 triangles in Tampa (6 tiles), Miami (5), Orlando (5), Jacksonville (1) and Pensacola (1). Key West and Tallahassee had no gap; South Beach is not covered by this tool.
- **Shoreline edges.** `ViceVersaGeography.cpp` (`FTile::Build`) reads the 3 x 3 neighbouring `Cover.pft` tiles before terrain is built. If any of the four land-cover cells touching a raised elevation node has code 0 (not land), the node is reset to 0 height. This keeps the FWC shoreline where the 32 m DEM raises a node beside water. `Border.pft` (578-byte height tiles) is loaded once into a static map and applied to the ground heights of the same 3 x 3 neighbourhood with the district feather, so streamed tiles near the northern backdrop use its heights.
- **Sign grounding.** `tools/paperfl/drape_edge.py` adds `base_height(height, a, b)`: the lowest terrain along a vertex edge, including internal 32 m grid lines and NW-SE diagonals, with an 8 cm margin. Sign posts (the first four quads of each sign) and card bottoms now extend down to that low point; boards, lettering and canopies keep the uniform ground lift. The check step was updated for the dropped feet. The tool reports 26 treeline tiles, 25 closures, 76,843 cards and 64,557 raised groups. The 26 regenerated treeline tiles were imported into the existing treeline meshes.
- **Reef shelf depth.** `ViceVersaPlayerCharacter.cpp` caps the procedural shelf near José Cuervo Reef. `Sounding()` limits the shelf level to 0 on ocean cells X 6616..6619, Y 6808..6811 and keeps one-step slopes outward. `BuildCell()` forces habitat type 5 (Sand flats) instead of `Habitat(K)` on the 3 x 3 cells around cell 6617, 6809. Shelf sinkholes are skipped on that 3 x 3 shelf, and the procedural fish school is skipped only at cell 6617, 6809, because the World Partition cell holds the mapped school. Inside the inscribed disk of the 26-sided reef platform (radius 1,072 cm around world (23,821,356.84, 24,505,106.44) cm), the depth gauge shows "José Cuervo Reef" as the site and a floor depth of about 6.1 m (20 ft), the Miami-Dade catalog sounding. The ocean debug log now says "procedural base" instead of "bottom".

## Historical work

## Done

- Saved WORLD_RULES.md at the project root.
- Phase 0 report. No file in Content was changed.
- Phase 1 (World Partition in place, GeoReferencing, startup map, graphics settings, Lumen Lite default, RT switch, guide image at real coordinates).
- Phase 2 (TPA at its real location and heading; runway 1L/19R checked with GeoReferencing).
- Chunk streamer time-slicing + prefetch (Phase 0 era; see below). Later disabled in Phase 1.

### Phase 0 report

- Engine: Unreal Engine 5.8.4-58902052+++UE5+Release-5.8 (5.8.4, CL 58902052).
- Open level: L_ViceVersa, `/Game/ViceVersa/Maps/L_ViceVersa.L_ViceVersa` (7,084 actors before Phase 1).
- Maps: `L_ViceVersa` (game world), `FloridaState/FL_XX_YY` (1,261 chunk maps), `SouthFL/SF_XX_YY` (225 chunk maps), `Content/Untitled.umap` (not the game world).
- TPA: 623 `VVA_*` actors; runway `VVA_Runway_01L_19R` length 3,353.3 m, yaw -178.27 deg in the old layout.
- Other builds (all in L_ViceVersa): `VV_*` 533, `SF_*` 5,233, `TB_*` 137, `KL_*` 330, `FL_*` 226.
- Florida image: `FloridaStateOverview`, 780 x 760 km plane at (-4865173, -1605420, -60) cm, texture `T_FL_StateOverview` 3900 x 3800 px.
- State extent: 780 x 760 km, 1 UU = 1 cm, no shrinking.

### Chunk streaming (2026-12-17, before Phase 1)

- `ViceVersaChunkStreamer.cpp` (body only): sets streaming CVars in `BeginPlay`; prefetches next column/row/corner within 300 m (`ChunkPrefetchCm = 30000`, 0.25 s per chunk), non-blocking loads. `ViceVersaPerfCapture.cpp` logs the CVars.
- Checks: Live Coding passed; Shipping rebuilt (`Saved/Logs/package-20261217-025614.log`); crossing run `Saved/FloridaState/out/crossing/20261217-022526` (editor open, fast GPU state): 2,336 frames, mean 6.42 ms, max 10.76 ms, 0 frames over 16.67 ms, VRAM flat 3,571.8 MB.
- Caveat: with the editor open the 8 GB card is almost full (editor ~3.7 GB + DWM ~1.8 GB); some runs were in a slow GPU state (10-44 ms). Clean numbers need the editor closed.
- In Phase 1 the streamer was disabled (see below): its actor stays in the level, `ChunkNames` is empty.

### Phase 1 (2026-12-17)

- Backup before any change: `Saved/Phase1Backup/20261217-032159/` (L_ViceVersa.umap 694,576,364 B, Config, Vice_Versa.uproject, Content/ViceVersa/Airport, Source/Vice_Versa, PROGRESS.md, WORLD_RULES.md).
- Source and project:
  - `Vice_Versa.uproject`: plugin `GeoReferencing` enabled.
  - `Source/Vice_Versa/Vice_Versa.Build.cs`: `GeoReferencing` added to private dependencies.
  - `Source/Vice_Versa/VVGameOptions.cpp`: new pause-menu row "Lumen mode" (0 = Ray tracing off, 1 = Lumen Lite, 2 = Full Lumen); 0 sets RayTrace 0 + GI 1 + Reflections 1, 1 sets 1/1/1, 2 sets 1/3/3; row shows the effective mode from the stored values. Defaults: LumenMode 1, Lighting 1, Reflections 1, RayTrace 1, GraphicsAPI 1 (DirectX 12). Saved `[ViceVersa.GameSettings]` files with old keys still load; an old saved 3/3/1 shows "Full Lumen". Hints updated. Header unchanged.
  - `Source/Vice_Versa/ViceVersaPerfCapture.cpp`: `VVPerfCvarsText` logs `r.Lumen.FinalGatherMethod` (the other two Lumen cvars were already logged).
  - `Source/Vice_Versa/ViceVersaPlayerCharacter.cpp`: `FPaperJet::Read` converts portal/landing (tag[5]) and flight-track rows through `AGeoReferencingSystem::GeographicToEngine` (grid metres -> lat/lon with the project constants LAT0 27.9754694, LON0 -82.5332475, KX 98382.5, KY 110818.6, offset 144/-505; altitude = Z cm / 100); yaw = row yaw + east yaw from `GetENUVectorsAtEngineLocation`; old-layout fallback with a warning if the level has no GeoReferencingSystem.
- Config:
  - `Config/DefaultEngine.ini`: `EditorStartupMap=/Game/ViceVersa/Maps/L_ViceVersa` added (`GameDefaultMap` already set); `[SystemSettings]` adds `r.RayTracing.Enable=1`, `r.RayTracing.EnableOnDemand=0` (was 1), `r.Lumen.HardwareRayTracing=True`, `r.Nanite.ProjectEnabled=True`; duplicate `DefaultGraphicsRHI` line removed.
  - `Config/Windows/WindowsEngine.ini`: DX12 SM6 default (`DefaultGraphicsRHI_DX12`, `+D3D12TargetedShaderFormats=PCD3D_SM6`, Vulkan formats cleared). The old file defaulted to Vulkan SM6.
- Level before conversion (editor Python, map saved):
  - "Is Spatially Loaded" off: `VV_Sky`, `TB_Sky`, `VV_DayNightCycle` + 12 children `VV_SunRay_00..11`, `VV_OceanFar`, `FloridaStateOverview`, `FloridaChunkStreamer`. Already off: `VV_PostProcess`, `VV_PlayerStart`, `VVA_DailyLife`, `VVA_SkyConnectPlayback`.
  - `FloridaStateOverview`: editor-only actor (already non-spatial).
  - `FloridaChunkStreamer`: `ChunkNames` cleared (was the 1,261 chunk names) -> streamer inactive. Actor and chunk maps kept.
- World Partition conversion in place (commandlet `WorldPartitionConvertCommandlet`, `/Game/ViceVersa/Maps/L_ViceVersa`, `-ReportOnly` dry run then real run):
  - Logs: `Saved/FloridaState/out/wp_convert_report.log`, `Saved/FloridaState/out/wp_convert.log`: "CONVERSION COMPLETED SUCCESSFULLY", 0 error(s), 9 warning(s) (engine/plugin noise), 7,161 packages saved.
  - `L_ViceVersa.umap`: 694,576,364 B -> 13,990 B. `Content/__ExternalActors__/ViceVersa/Maps/L_ViceVersa`: 7,086 actor packages (730 MB); `Content/__ExternalObjects__/...`: 72 objects; generated `Content/ViceVersa/Maps/L_ViceVersa.ini`, `L_ViceVersa_HLODLayer_Merged.uasset`, `L_ViceVersa_HLODLayer_Instanced.uasset`.
  - Conversion-time settings in `L_ViceVersa.ini`: EditorHashClass WorldPartitionEditorSpatialHash (CellSize 12,800), RuntimeHashClass WorldPartitionRuntimeHashSet.
  - Runtime partition (`WorldPartitionRuntimeHashSet_0`, partition `MainPartition`, `RuntimePartitionLHGrid`): CellSize 25,600 cm (256 m), LoadingRange 76,800 cm (768 m) (conversion default was 12,800 / 25,600; set to the rule values). Editor hash CellSize 12,800 left as generated.
- GeoReferencing:
  - Actor `GeoReferencingSystem` spawned at (0,0,0), non-spatial (always loaded), `EPlanetShape::FlatPlanet`, ProjectedCRS `EPSG:32617`, GeographicCRS `EPSG:4326`, `bOriginLocationInProjectedCRS=false`, OriginLatitude 27.975469, OriginLongitude -82.533248, OriginAltitude 0.
  - Check: `GeographicToEngine(27.975469, -82.533248, 0)` = (0, 0, 0) cm.
  - Plugin runway 1L (27.963294, -82.542355) -> (-91,284.27, 133,767.55) cm; 19R (27.993539, -82.541328) -> (-76,950.84, -201,211.60) cm; distance 3,352.86 m.
- Florida guide image (moved and scaled with the plugin, least-squares fit of a rotated rectangle to the four grid corners at local (-520000..260000, -412200..347800) m):
  - Location (-13,076,848.7, 2,301,710.8, -60) cm, yaw 1.3306 deg, scale 781,467.9 x 761,457.4 (781.5 km x 761.5 km). "Is Spatially Loaded" off, editor-only on.
  - Max corner residual from the true projected corners: 12,368.8 m (one flat plane cannot follow the UTM curvature of the lat/lon grid).
- M_VVA_PaperGlass: `UsedWithInstancedStaticMeshes` was off (PIE warning, default material in game); set and saved.

### Phase 2 (2026-12-17)

- TPA moved to the GeoReferencing frame (old upright layout -> lat/lon with the state constants -> plugin -> engine cm):
  - 619 root `VVA_*` actors moved (615 static meshes, 2 LevelSequenceActor, 1 AmbientSound, 1 Actor). The 4 `VVA_TramGlass*` children follow their parents (zero relative offset).
  - New location per actor: `GeographicToEngine(lat, lon, Z/100)`; new yaw = old yaw + yaw of true east at that point (0.7359 to 0.7441 deg over the airport; the old `-45` yaw offset is gone).
  - Bounds of the 623 TPA actors after the move: x -84,119..78,015 cm, y -96,315..131,686 cm, z 0..2,580 cm (z unchanged, +10 m datum kept).
- World-space data converted with the plugin:
  - `VV_Jet` tag[5] portal + landing on 7 hulls; `VV_Steps` tags[6..8] on 16 step belts; `VV_Curtain` tags[3..104] on `VVA_LinenCurtains` (102 panels, yaw + east yaw).
  - `LS_VVA_AirportLife`: 140 bindings, 7,672 location keys, 1,632 yaw keys; `LS_VVA_SkyConnect`: 2 bindings, 908 location keys, 908 yaw keys. Defaults and keys converted; no old or wrong-layout value left (checked).
  - `VV_Ped_*` / `VV_Traffic_*` Route arrays are at the village, not TPA; left as they are.
- Runway check (actor `VVA_Runway_01L_19R`):
  - Actor location (-84,118.55, -33,726.23, 1,007.10) cm, yaw -177.5489 deg.
  - Actor length 3,353.42 m (mesh half length 167,670.9 cm). Plugin 1L->19R distance 3,352.86 m. Difference 0.56 m (0.017 %): matches 3,353 m, no rescale needed.
  - Actor endpoints vs plugin: 1L error 0.24 m, 19R error 0.32 m. Heading: actor -87.5489 deg, plugin -87.5499 deg.
  - `VVA_Runway_01R_19L`: (45,722.99, -2,198.69, 1,009.3), yaw -177.5527. `VVA_Runway_10_28`: (78,014.76, 55,606.43, 1,011.5), yaw -87.5468.
- PIE check (editor open, PID 6892; repeated after the audit fixes, editor PID 15212):
  - Spawn at the village: 698 actors loaded by WP streaming around the player (KL 320, FL 171, TB 65, SF 58, VV 33, ...), GeoReferencingSystem and the persistent actors present.
  - Teleport to the 1L threshold (-90,500, 130,000, 2,100) cm: runway 1L markings, grass, sky and ocean render. Screenshot in `Saved/FloridaState/out/` run notes (temp capture `vv_pie1.jpg`).
  - Teleport to the apron (25,000, -20,000, 2,600) cm, noon: 550 VVA actors loaded; terminal, tower, jet bridges, aprons, taxiways render at the new location (`vv_pie2.jpg`).
  - Log: `GenerateStreaming for 'L_ViceVersa' ... 68.5 ms`; `VV pause settings: DLSS 1, FSR 1, hardware RT 1, API DirectX 12, running DirectX 12, PIE 1`; `VV rendering: method 2, DLSS 0, FSR 0, 100.0%, RT 1`; no GeoReferencing warning.
- Persistence checked after a clean editor restart (editor-closed read back): 25 persistent actors (incl. `GeoReferencingSystem`), 7,087 actor descs, all 623 TPA actors at the new positions, tags and both sequences clean, guide image and WP partition values on disk.

### Phase 2 follow-up fixes (after the audit, 2026-12-17)

- `FPaperJet::Read`: the portal/landing points in `VV_Jet` tag[5] were already converted to engine space in Phase 2, but the new C++ converted them again (old-layout helper `TpaOldWorldToEngine`). Fixed: `Portal = FVector(Number(0), Number(1), Number(2))`, `Landing = FVector(Number(3), Number(4), Number(5))`; the old-layout helper is removed. Flight-track rows stay state-grid metres and are still placed with the GeoReferencing plugin. Editor rebuilt and restarted (PID 15212).
- World Partition streaming hid the airport gameplay actors at spawn (the village is 93 km from TPA): the one-time `TActorIterator` scans in `BeginPlay` (`FTerminalOrder::Bind`, `FPaperAirTravel::Bind`) found 0 escalators / 0 jets. Fix: all `VVA_*` actors that carry gameplay tags (VV_Outlet, VV_Staff, VV_ClaimBag, VV_Tray, VV_Tickets, VV_Bank, VV_Computer, VV_Curtain, VV_CabinPart, VV_Travel, VV_Jet, VV_Steps, VV_Baggage) are non-spatial (always loaded): 347 actors (`Saved/FloridaState/out/phase2_pin.py`). The other 276 TPA actors still stream by WP cells.
- Verified after the restart: 7,087 actor descs, 372 non-spatial (347 pinned VVA + 2 LS actors VVA_DailyLife/VVA_SkyConnectPlayback + 23 persistent incl. GeoReferencingSystem, guide, sky actors). PIE spawn log: `VV terminal: 16 escalators, 711 curtain pairs`, `VV airport: 7 scheduled flights, 12 machines` (7 jets parsed, all machines found); no missing material usage warning, no GeoReferencing warning.

## Guessed

- Origin altitude 0 m (the rules give latitude and longitude only; TPA geometry keeps its +10 m vertical datum above it).
- Planet shape FlatPlanet (state scale, not planet scale).
- "Lumen Lite" default = `sg.GlobalIlluminationQuality 1` (GI Medium: `r.Lumen.FinalGatherMethod=0`) + `sg.ReflectionQuality 1` (SSR reflections), with hardware ray tracing on (`r.RayTracing.Enable=1`, `r.Lumen.HardwareRayTracing=True`). Applied at player `BeginPlay` by `VVOptions::Start` (so a fresh GameUserSettings gets it, the pause menu shows it, and a saved `[ViceVersa.GameSettings]` wins). The other scalability groups stay at `DefaultGraphicsPerformance=Maximum`.
- `r.RayTracing.EnableOnDemand` was 1 in the project; set to 0 with `r.RayTracing.Enable=1` so RT is on from boot and the option detection (`bRT`) sees it. Default engine limit is unchanged otherwise.
- Full Lumen mode = GI 3 + Reflections 3; ray tracing off = RayTrace 0 + GI 1 + Reflections 1.
- Guide image fit: the state image is one flat plane, so after moving it to the UTM frame the corners deviate up to 12.4 km (1.6 % of 780 km) from the projected lat/lon grid; the center is exact and yaw/scale are least-squares. Replacing it with a subdivided mesh is an option if the guide must match closer.
- GeoReferencing plugin log suggests "Enable World Bounds Checks" off in World Settings for large terrains; not changed.
- Old builds (VV village, SF, TB, KL, FL layers) stay at their old-layout world positions (around 8.1M, -4.5M cm) until the user approves their locations; the village spawn and its WP cells load correctly there. `VV_PlayerStart` stays at the village.
- `FloridaChunkStreamer` is disabled by empty `ChunkNames`; the 1,261 `FL_*` chunk maps and `Content/ViceVersa/FloridaState` assets are untouched. Their frame is still the old custom layout.
- `ViceVersaPerfCapture.cpp` pose coordinates are still old-layout (perf harness only, Phase 4).
- Shipping package not rebuilt after Phases 1/2 (Phase 4).
- Performance in the new world not measured yet (Phase 4).
- Pause-menu Lumen mode row and the Rendering page row height (54 -> 48) were not looked at on screen; the Lumen Lite quality levels (GI 1, Reflections 1) are not printed in the log (only `method 2 ... RT 1` and `hardware RT 1`), they come from the code and the default values.
- Airport gameplay binding relies on the 347 pinned actors; a fully streaming-safe rebind is not implemented (not needed while those actors are always loaded).
- `Saved/FloridaState/out/phase2_apply.py` is the first (wrong Y sign) script; the final values came from `phase2_fix.py` + `phase2_fix3.py`; `phase2_pin.py` pins the gameplay actors.

## Next

- Phase 3: build a 2 x 2 km test area beside TPA (no overlap with TPA) from OSM roads/buildings/sidewalks, USGS 3DEP terrain/heights and NAIP as imagery reference; convert positions with the GeoReferencing plugin; paper look; compact data + WP cells, not millions of actors.
- Phase 4: package, measure FPS, VRAM and stutter with ray tracing on and off; fix before expanding. Update `ViceVersaPerfCapture.cpp` poses to the new frame (TPA now at the origin).
- Phase 5: expand tile by tile, Tampa first, then county by county.
- User approval needed before moving the other builds (beach house, SF, TB, KL, FL) to their real locations.
- Optional: subdivided guide image if the 12.4 km corner deviation matters; origin altitude from 3DEP if wanted.
