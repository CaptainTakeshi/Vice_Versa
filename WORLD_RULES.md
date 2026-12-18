# VICE VERSA: FLORIDA WORLD RULES

Saved 2026-12-17. Map name filled in: L_ViceVersa (/Game/ViceVersa/Maps/L_ViceVersa).

> **Update 2026-12-18:** the old `L_ViceVersa` map was deleted. The game world is now Paper Florida: `/Game/ViceVersa/Maps/L_PaperFlorida` (World Partition, 256 m cells, 768 m loading range). Rules below that name `L_ViceVersa`, the airport or the first map describe the earlier plan and are historical. Current map details, sources and limits are in `README.md` and `docs/PaperFlorida-*.md`.

## GOAL
One walkable, 1:1 scale Florida with a construction paper look.
For now build only the world: land, water, buildings, roads,
streets and sidewalks. No mechanics beyond walking.

## THE MAP TO USE
- The level open in my editor now, L_ViceVersa, with the Florida
  image in it, IS the game world. Build in that level.
- Never create, duplicate or rename any map, including test maps.
- If you can't access this level, stop and tell me.
  Don't make a substitute.
- Keep the Florida image as an editor-only guide with
  "Is Spatially Loaded" turned off. Move and scale it to match
  real coordinates. If you can't tell how, ask me.
- Take exact positions from map data, not from the picture.

## HARD RULES
1. Never delete, overwrite or rebuild my work without asking.
2. 1 Unreal unit = 1 cm. Never shrink or compress distances.
3. Don't invent extra content. When data is missing, use the
   defaults below and log it.
4. Do one phase at a time, report, and wait for my OK.

## DATA
- Roads, buildings, sidewalks: OpenStreetMap
- Terrain and building heights: USGS 3DEP elevation and lidar
- Imagery reference: USDA NAIP
- Do not download, trace or model from Google Maps or Earth.

## PLACEMENT
- Use the GeoReferencing plugin, EPSG:32617, for the whole state.
- World origin at Tampa International Airport:
  27.975469, -82.533248
- Convert all coordinates with the plugin, not your own math.

## MY AIRPORT
- I already built Tampa International Airport (TPA). Use it,
  don't remake it.
- Put it in this level at its real location and heading.
  If it's in another file, keep that file as a backup only.
- Check runway 1L (27.963294, -82.542355) to
  19R (27.993539, -82.541328): 3,353 m.
  If mine doesn't match, tell me before rescaling.
- Generate nothing on top of it.
- My other builds (like my beach house) also move into this
  level, after I approve their location.

## LOOK
Flat colors, paper grain, cut-out edges, simple shapes.
Use matte lit materials with no shine, so lighting works but
it still looks like paper. Nothing realistic.

## GRAPHICS
- DirectX 12, Shader Model 6.
- Lumen lighting and reflections with hardware ray tracing.
- Virtual Shadow Maps, with Nanite on supported meshes.
- On Unreal 5.8 or newer, default to Lumen Lite
  (Global Illumination: Medium).
- Add a setting to switch: ray tracing off / Lumen Lite /
  full Lumen.

## PERFORMANCE: RTX 3070 8 GB, 1080p, 60 fps, under 6.5 GB VRAM
- Upscale with DLSS Quality, or TSR.
- World Partition streaming on. Start with 256 m cells and
  768 m loading range, then tune.
- HLODs for distance, instanced meshes for repeated objects.
- Few small shared textures, one master material.
- Don't save millions of actors. Generate generic buildings and
  roads from compact tile data. Only landmarks are hand-placed.
- If it misses 60 fps, show me the numbers and options.
  Don't turn features off without asking.

## DEFAULTS
- Building height: OSM, then lidar, then by building type.
- Sidewalks: follow OSM. If untagged, add them on city streets,
  never on highways.

## PHASES
0. Change nothing in the project's content. Report engine
   version, the open level's name and path, all maps, where TPA
   and my other builds are, the Florida image's size, and how
   you'll scale statewide.
1. Confirm I've backed up the project. If the level isn't World
   Partition, convert it with Tools > Convert Level with
   "In Place" ticked. Make it the editor startup and game default
   map. Set up GeoReferencing and the graphics settings.
2. Bring in TPA and verify it.
3. Build a 2 x 2 km test area beside TPA.
4. Package it. Measure FPS, VRAM and stutter with ray tracing
   on and off. Fix before expanding.
5. Expand tile by tile: Tampa first, then county by county.

Keep PROGRESS.md updated: done, guessed, next.
