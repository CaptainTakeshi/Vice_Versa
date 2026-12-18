# Vice Versa

**A massive open-world game set in a 1:1 paper-cutout Florida.**

Vice Versa is a massive open-world action parody built in Unreal Engine 5.8. It rebuilds the state of Florida at full 1:1 scale as a hand-cut paper world: the statewide coastline, major routes and land cover in one streaming map, with detailed streets, sidewalks and buildings in eight neighborhoods to explore.

> **Status:** Active development. The Paper Florida world (`/Game/ViceVersa/Maps/L_PaperFlorida`) is the current editor and game default map. The statewide coast, major routes, land cover and indexed geography data are in place. Eight neighborhoods have detailed streets, sidewalks, buildings and props. A packaged statewide build and full street coverage are still in progress.

---

## Screenshots

All screenshots are editor captures of the current Paper Florida map, taken with the **Tools → Paper Florida** views.

| | |
|:--:|:--:|
| ![Ocean Drive, South Beach](docs/screenshots/paper-florida-ocean-drive.webp) | ![Downtown Miami](docs/screenshots/paper-florida-miami.webp) |
| *Ocean Drive, South Beach* | *Downtown Miami* |
| ![Tampa](docs/screenshots/paper-florida-tampa.webp) | ![Key West](docs/screenshots/paper-florida-key-west.webp) |
| *Tampa* | *Key West* |
| ![Orlando](docs/screenshots/paper-florida-orlando.webp) | ![Florida state overview](docs/screenshots/paper-florida-state-overview.webp) |
| *Orlando* | *Florida state overview* |

---

## The World

Vice Versa takes place in a full-scale Florida, built from measured public data and drawn as cut paper.

- **Paper Florida (statewide, 1:1 scale)** — the full Florida landmass with mapped water openings, a northern state-border backdrop, 208 major-road meshes and large land-cover patches (about 108,430 km²). The origin is Tampa International Airport (27.975469° N, 82.533248° W); the map uses UTM zone 17N (EPSG:32617) through Unreal's GeoReferencing plugin. 1 Unreal unit = 1 cm.
- **World Partition streaming** — 256 m cells with a 768 m loading range. The map has 877 actor descriptors and 862 imported paper meshes, so the engine streams only the cells around the player.
- **Eight detailed neighborhoods** — South Beach (Ocean Drive), Tampa, Downtown Miami, Key West, Orlando, Jacksonville, Tallahassee and Pensacola. Together they contain 7,511 building footprints, 6,167 road segments, 2,373 mapped sidewalks and 824 mapped crossings. Buildings use source heights, floor counts or type defaults.
- **Statewide geography index** — compact binary files in `Content/ViceVersa/Geography/` hold the statewide data: 8.3 million building footprints, 5.6 million street lines, 140 million elevation points (USGS 3DEP, 32 m grid) and 140 million land-cover cells (ESA WorldCover, 10 m). A smaller `Border.pft` adds height overrides for the northern border backdrop.
- **Ocean, reefs and sky** — paper ocean water, a reef and fish school off Miami, and cut-out clouds and sun.
- **Editor views** — **Tools → Paper Florida** has a camera view for each neighborhood plus **State overview**. **Ocean Drive** is the player start.

### Art Direction

Everything in the world is cut from paper:

- Matte paper surfaces with flat colours, paper grain and cut-out edges.
- A paper sky, sun, moon, stars and clouds that move through a full 24-hour colour cycle.
- Hard paper shadows that stretch and swing with the sun.
- Florida wet-season rain, grey fronts and paper lightning bolts.
- A screen-space paper lens flare.
- A clean, flat UI built from paper cards and cut-out icons.

---

## Features

- **Open world** — explore the state on foot or by car while World Partition streams the world around you.
- **Third-person character** — walk, sprint, jump and look with the mouse. Doors open when you push them.
- **Cars** — get into parked cars and drive them.
- **Day-night cycle and weather** — an animated 24-hour cycle with a wet-season storm and rain, built into one actor.
- **Pause menu and settings** — a flat paper menu with **Lumen mode** (Ray tracing off, Lumen Lite, Full Lumen) and a **Graphics API** switch. The game restarts to apply the graphics API and keeps your launch arguments.
- **Loading screen** — a paper card with a progress bar and rotating scenes while the map loads.
- **Game systems in the project** — the Vertical Slice systems (phone, vice wheel, town life, mission chapter) remain in the project. The current focus is the Paper Florida world: land, water, buildings, roads, streets and sidewalks.

### Controls

| Action | Input |
|---|---|
| Move | `W` `A` `S` `D` |
| Look | Mouse |
| Jump | `Space` |
| Enter / exit a car | `E` |
| Pause menu | `P` or `Esc` (developed and tested with `P`; `Esc` stops Play In Editor) |

---

## Technology

- **Engine:** Unreal Engine 5.8, installed build.
- **Code:** a single C++ runtime module, `Vice_Versa` (`Source/Vice_Versa`), plus Blueprints and UMG widget Blueprints under `Content/`.
- **Rendering:** DirectX 12, Shader Model 6, with Lumen global illumination and reflections with hardware ray tracing, Nanite, Virtual Shadow Maps, Substrate and dynamic lighting. **Lumen Lite** (Medium GI) is the default; the pause menu switches between ray tracing off, Lumen Lite and Full Lumen. NVIDIA DLSS and AMD FSR are enabled.
- **Streaming:** World Partition with 256 m cells, a 768 m loading range and HLOD layers.
- **Coordinates:** GeoReferencing plugin, EPSG:32617, world origin at Tampa International Airport.
- **Build targets:** `Vice_VersaEditor` for development and `Vice_Versa` for packaged Windows builds.
- **Tooling:** Python generators in `tools/paperfl` build the Paper Florida data from open sources; editor scripts live in `Content/Python`; `tools/package.ps1` packages Windows builds.
- **Performance target:** 8 GB VRAM (RTX 3070 class) at 1920x1080, 60 fps, under 6.5 GB VRAM. A 600-frame 1080p Play In Editor sample averaged 71.4 fps with one 47.9 ms frame and a 4,120 MiB local memory peak. A packaged statewide benchmark is still outstanding.

### Repository Layout

```
Vice_Versa.uproject        Unreal project file
Source/Vice_Versa/         C++ game code (character, cars, day-night cycle, streaming, UI, etc.)
Config/                    Engine, game, editor and input settings
Content/ViceVersa/Maps/    L_PaperFlorida.umap (default map) and HLOD layers
Content/ViceVersa/PaperFlorida/   Imported Paper Florida meshes (862 meshes)
Content/ViceVersa/Geography/      Statewide binary map indexes (*.pft, stored in Git LFS)
Content/ViceVersa/         Other paper game content: Airport, Ocean, Phone, UI, Materials, Audio, Power, Art, Data
Content/__ExternalActors__/       World Partition actor data for L_PaperFlorida
Content/__ExternalObjects__/      World Partition object data for L_PaperFlorida
Content/Blueprints/        Game mode and player Blueprints
Content/Python/            Editor Python scripts
Content/Skills/            Editor skill assets (tooling, not game content)
Plugins/VibeUE/            Editor tooling plugin source (MIT)
tools/paperfl/             Paper Florida map data generators and checks
tools/                     Packaging, asset and editor helper scripts
docs/                      Map sources, geography format, screenshots and data credits
.agents/                   Project notes and conventions for contributors
PROGRESS.md                Build progress log and current status
WORLD_RULES.md             World scale, data and performance rules
```

---

## Getting Started

### Requirements

- Unreal Engine 5.8 (installed build).
- Windows 10/11 with a DirectX 12 GPU (8 GB VRAM recommended).
- [Git LFS](https://git-lfs.com/) — the level file `Content/ViceVersa/Maps/L_PaperFlorida.umap` and the geography files `Content/ViceVersa/Geography/*.pft` (about 1.25 GB) are stored with Git LFS.

### Clone

```bash
git lfs install
git clone https://github.com/CaptainTakeshi/Vice_Versa.git
cd Vice_Versa
git lfs pull
```

### Required Plugins

- **GeoReferencing** — built into Unreal Engine; enabled for statewide map coordinates.
- **ProceduralMeshComponent** — built into Unreal Engine; builds generated paper meshes.
- **VibeUE** — editor tooling plugin. Its source is in `Plugins/VibeUE`; build it with the project, or reinstall it from its source.
- **NVIDIA DLSS**, **AMD FSR** and **StreamlineNGXCommon** — third-party SDK plugins that are not stored in this repository. Install them into `Plugins/`, or disable them in `Vice_Versa.uproject`.
- **ModelingToolsEditorMode**, **ModelContextProtocol**, **AllToolsets**, **PythonScriptPlugin**, **KismetAI**, **AIAssistant** — editor tooling plugins listed in `Vice_Versa.uproject`.

### Open and Run

1. Open `Vice_Versa.uproject` in Unreal Engine 5.8.
2. The default map is `/Game/ViceVersa/Maps/L_PaperFlorida`.
3. In the editor, use **Tools → Paper Florida → Ocean Drive** to move the camera to the starting neighborhood. Ocean Drive is the only neighborhood with a player start.
4. Press **Play** in the editor to start the third-person character.
5. For a packaged Windows build, run `tools/package.ps1`.

### Notes

- `Saved/`, `Intermediate/`, `Binaries/`, `DerivedDataCache/` and `.vs/` are local build and cache folders and are not in the repository.
- The `*.umap` files and `Content/ViceVersa/Geography/*.pft` files use Git LFS. A normal clone gets the full files when Git LFS is installed.
- Map generators need Python 3.12 with NumPy, Shapely, Pillow and DuckDB. See [docs/PaperFlorida-sources.md](docs/PaperFlorida-sources.md) and [docs/PaperFlorida-geography.md](docs/PaperFlorida-geography.md) for the data pipeline, file formats and rebuild steps.

---

## Map Data and Credits

Paper Florida is generated from open data. See [docs/PaperFlorida-sources.md](docs/PaperFlorida-sources.md) and [docs/PaperFlorida-geography.md](docs/PaperFlorida-geography.md) for the full sources, processing notes and limits.

- **Map data:** © OpenStreetMap contributors and Overture Maps Foundation (Open Database License 1.0).
- **Shoreline:** Florida Fish and Wildlife Conservation Commission, Florida Shoreline 1:12,000.
- **Boundaries and highways:** U.S. Census Bureau TIGERweb and TIGER/Line.
- **Elevation:** U.S. Geological Survey 3DEP (public domain).
- **Land cover:** © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021), CC BY 4.0.

---

## License

Vice Versa is proprietary software. All rights are reserved. You may not copy, modify, distribute, or sell the game or its source code without written permission. See [LICENSE](LICENSE) for the full terms.

---

## Legal

Vice Versa is an unofficial fan-made parody. It is **not affiliated with, sponsored by, or endorsed by Rockstar Games or Take-Two Interactive Software, Inc.** Grand Theft Auto and all related names and trademarks are the property of their respective owners.

All rights to the original code, art and design in this repository are reserved by the author. The project is proprietary; see [LICENSE](LICENSE) for the full terms. Third-party plugins keep their own licenses; see `Plugins/VibeUE/LICENSE` for the VibeUE plugin. Unreal Engine code is not part of this repository and is governed by the Unreal Engine End User License Agreement.
