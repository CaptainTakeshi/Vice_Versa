# UE Project Context

**2026-12-17, Paper Florida.** The current startup and game world is `/Game/ViceVersa/Maps/L_PaperFlorida`. The older map inventory below is historical. See `docs/PaperFlorida-sources.md`.

- An ocean-only editor view can mean the saved World Partition region was empty. Use Tools > Paper Florida > Ocean Drive. The map-open hook loads the editor tiles, unhides PF_Sky and guards against nested Slate ticks while loading. PIE still streams spatial actors.
- The car sweeps a box with only 5 cm of clearance. Keep crosswalks and cycle lanes below this with `tools/paperfl/pavement.py`.
- A shared edge with more than two triangles gets dropped by Geometry Script. Split those vertices before appending and verify the saved render triangle counts with `tools/paperfl/verify.py`.

*Engine: UE 5.8.4 (installed build). Last verified: 2026-12-14.*

Read this file before you plan any Unreal work. It records only facts that were read from the
project files, the asset registry or the editor. Anything not proven is marked `[unknown]`.
If a fact here is wrong, correct this file in the same change.

## Status, 2026-12-14 (log times are UTC, five hours ahead of local time)

Short summary of the live state. Section 9 gives the grant detail and section 11 the plugin detail.

| Item | State |
|---|---|
| Grant for Blueprint work | Automatic. `Content/Python/init_unreal.py` grants `mcp` `edit`, `create` and `delete` on `/Game`, label `auto-mcp`, at every editor start. Proven 2026-12-12 02:03 local (`grant-412b3f134e09`) for `edit,create`; `delete` was added at the user's request on 2026-12-12. |
| Grant for the panel | `grant-15ee4ef94cc3`, label `panel-default`, `/Game`, `edit` and `create`, made at startup on 2026-12-11 at 20:13 local. It does not cover MCP callers. The id was `grant-27f33c684219` before the 20:13 restart. |
| Plugin DLL | Built 2026-12-11 at 18:50:28, 19727872 bytes, newer than every source file. |
| Plugin source | 218 files, all plain ASCII, 0 non-ASCII characters. |
| MCP log setting | `[Core.Log]` `LogModelContextProtocol=Log` in `Config/DefaultEngine.ini`. Tool lines show, and the MCP client restart errors show a few times per launch. The 20:13 launch cleared the log folder; it held four such lines when read at 20:18 local. |
| Backups | `Saved/VibeUE-Source-backup-20261211` (original plugin source), `SkillAssetsBackup` (32 skill assets), `Saved/Blueprints-backup-20261211-183550` (the two real Blueprints), `*.bak-20261211` and later `*.bak-*` copies next to each edited file. |
| Editor now | Process 15884 (latest VibeUE signal 2026-12-18 07:24 UTC). The open map is `/Game/ViceVersa/Maps/L_PaperFlorida`. Kismet MCP listens on 8323; VibeUE and Epic toolsets on 8000. |

**Two clocks.** The editor log writes UTC, five hours ahead of local time on this machine. A log line at 23:51 is 18:51 local. After 19:00 local the log date is also one day ahead: a log line at 00:11 on 2026-12-12 is 19:11 local on 2026-12-11. Notes here name one clock or the other, so read the label.

### Verified on 2026-12-11

- `BP_Player` movement with real key and mouse input: 3 runs, about 550 u/s, no errors.
- Plugin ASCII sweep built four times. Every build gave `Result: Succeeded`.
- All 91 tool sets load. 1,891 tool descriptions scanned: none from VibeUE has a non-ASCII character.
- All 1,640 changed source lines compared with the backup. 4 read oddly, and no meaning changed.
- 32 skill assets match `SkillAssetsBackup` byte for byte. The editor sees the same 32.
- Grant write path proven with a test node added to and deleted from `BP_Player`.
- Four comment lines that ended a list with `...` and a bracket now read normally. The plugin rebuilt with `Result: Succeeded`.

### Verified on 2026-12-11 after the 19:03 restart

- The editor restarted at 19:03 local on 2026-12-11 and the map `/Game/Untitled` opened. It holds 140 actors, or 76 before the HLOD cells load.
- The three test Blueprints were deleted. `/Game/Blueprints` holds `BP_GameMode` and `BP_Player`, and the registry holds 181 entries under `/Game`.
- The registry lists 91 tool sets, all with unique names.
- The new grant `grant-e11f737a433b` passed a real write: a variable added to and removed from `BP_GameMode` (`[authz-3]`, `[authz-4]`), and the asset was put back.


## 1. Snapshot

| Fact | Value |
|---|---|
| Engine | UE 5.8.4, changelist 58902052, branch ++UE5+Release-5.8 (installed build, not a source build) |
| Engine install | `C:\Users\Administrator\Epic Games\UE_5.8` |
| Project file | `C:\Users\Administrator\Documents\Unreal Projects\Vice_Versa\Vice_Versa.uproject` |
| Project name | Vice_Versa |
| Project ID | 1EF395704DEBF41E9B2CC2A2EC8F3FDA |
| Type | C++ game project with Blueprints |
| Genre | [unknown] - nothing in the project states a genre |
| Default map | `EditorStartupMap` and `GameDefaultMap` = `/Game/ViceVersa/Maps/L_PaperFlorida` in `Config/DefaultEngine.ini:71-72`. The editor and the packaged game start on it. |
| Default GameMode | `/Game/Blueprints/BP_GameMode.BP_GameMode_C` (set as `GlobalDefaultGameMode`) |
| Platform target | Windows, DX12, SM6 |
| Tooling | VibeUE + Epic AI toolsets on `http://127.0.0.1:8000/mcp`; Kismet MCP on `http://127.0.0.1:8323/mcp` |

## 2. Content inventory - what actually exists

The asset registry holds 181 entries under `/Game`, read again after the restart at 19:03 local on
2026-12-11. The four items below are the project content, and 32 of them are skill assets. The rest
are level actors and HLOD cells of the one map.

Authored assets:

- `/Game/Blueprints/BP_GameMode` - parent `GameModeBase`. Empty graphs. BeginPlay and Tick events exist, no nodes.
- `/Game/Blueprints/BP_Player` - parent `Character`. No functions and no macros. Four Boolean input variables: `bHeldForward`, `bHeldBack`, `bHeldLeft`, `bHeldRight`.
- `/Game/Untitled` - the only map. World Partition, with a tiled landscape.
- `/Game/Skills/Skill_UE_*` - 32 agent skill assets. Tooling, not game content.

`/Game/Blueprints` holds only `BP_GameMode` and `BP_Player`. The three test Blueprints from
2026-12-11 (`BP_CreateProbe`, `BP_CreateProbeCopy`, `BP_GrantTest`) were deleted on 2026-12-11 at
19:05 local, and their files are gone from disk.

Not present. Search before you assume any of these exist:

- No Input assets (no `IA_*`, no `IMC_*`).
- No Animation Blueprint and no Animation Sequence.
- No UI: no Widget Blueprint, no HUD class.
- No materials or material instances.
- No Data Table, Data Asset, user enum or user struct.
- No AI: no Behavior Tree, Blackboard, State Tree or EQS.
- No Gameplay Ability System content.
- No save game class.
- No `Content/Maps` folder.

## 3. Level `/Game/Untitled`

- World Partition is on. `WorldPartitionEditorSettings` is in `DefaultEngine.ini`, and HLOD0 cells exist in `Content/__ExternalActors__`.
- Landscape is present: one `Landscape` actor plus 64 `LandscapeStreamingProxy` actors, so the terrain is tiled and streamed. Do not treat it as one small mesh.
- One `PlayerStart` actor remains, at (0, 0, 100) with yaw 0. A second start at (-200, 0, 92) was removed on 2026-12-11, so the spawn point is now fixed.
- Sky and lighting, one of each: `DirectionalLight` (yaw 43.7), `SkyLight`, `SkyAtmosphere`, `VolumetricCloud`, `ExponentialHeightFog`, and a sky sphere mesh (`SM_SkySphere`).
- One `CameraActor` at (-900, 0, 400). The two static meshes are `SM_SkySphere` at (0, 0, 0) and `Floor_Main` at (0, 0, -60).
- 140 actors in all, counted again on 2026-12-11: 64 landscape streaming proxies, 64 World Partition HLOD actors, the landscape, five sky and light actors, the camera, the player start, two static meshes, and the two World Partition helpers `WorldDataLayers` and `WorldPartitionMiniMap`. The HLOD actors stream in a moment after the map opens, so a count taken at once reads 76. No gameplay actors yet: no enemies, no pickups, no triggers.

## 4. Gameplay framework

| Role | Class | Source of truth |
|---|---|---|
| GameMode | `BP_GameMode` (parent `GameModeBase`) | `GlobalDefaultGameMode` in `DefaultEngine.ini` |
| Default Pawn | `BP_Player` (parent `Character`) | `BP_GameMode` class default `DefaultPawnClass` |
| PlayerController | `PlayerController` (engine) | `BP_GameMode` class default |
| HUD | `HUD` (engine) | `BP_GameMode` class default |
| GameState | `GameStateBase` (engine) | `BP_GameMode` class default |
| PlayerState | `PlayerState` (engine) | `BP_GameMode` class default, read 2026-12-11 |
| GameInstance | `GameInstance` (engine) | project settings default, read 2026-12-11 |
| Subsystems | none | no `U*Subsystem` in the module |

The C++ class `AVice_VersaGameModeBase` exists but nothing references it. The live GameMode is
the Blueprint `BP_GameMode`.

`BP_GameMode` also carries a `SpriteComponent`, the default Blueprint billboard icon. Nothing
uses it, and it does not affect play.

`BP_Player` components, in tree order:

1. `CameraBoom` - `SpringArmComponent` (root)
2. `FollowCamera` - `CameraComponent`
3. `BodyMesh` - `StaticMeshComponent`
4. `Mesh` - `SkeletalMeshComponent`, inherited. Animation mode is AnimationSingleNode with no animation asset (changed 2026-12-11). The project has no skeletal mesh at all, so this component is still empty.
5. `CharacterMovement`, `CapsuleComponent`, `ArrowComponent`, `InputComponent` - inherited

The rig is a third-person shape, and the Blueprint now moves it. Event Tick adds controller yaw from the
mouse delta, then applies forward and right movement from four held-key flags. Key events W, S, A, D
and Space Bar set those flags and call `Jump`. There are still no input assets and no mapping context.

## 5. Input

- Stack: Enhanced Input. `DefaultPlayerInputClass=EnhancedPlayerInput` and `DefaultInputComponentClass=EnhancedInputComponent` are set in `DefaultInput.ini`.
- Mapping contexts: none. No asset adds one, and no Blueprint adds one at runtime. Movement comes from
direct key events on `BP_Player` (W, S, A, D, Space Bar) and mouse delta on Event Tick.
- Legacy axis and action configs: the defaults only, all the standard gamepad and VR axes. Nothing custom.
- Console key: Tilde.

## 6. Rendering and the hardware budget

Project settings (`DefaultEngine.ini`):

- DX12 with `PCD3D_SM6`, hardware class Desktop, graphics performance Maximum.
- Lumen for GI and reflections (`r.DynamicGlobalIlluminationMethod=1`, `r.ReflectionMethod=1`).
- Virtual Shadow Maps on. Substrate on. Ray tracing on.
- Static lighting off (`r.AllowStaticLighting=0`). This project has no baked lighting path.
- Extended default luminance range on. Skin cache shaders on.

Machine that runs it: Ryzen 9 5900X, 64 GB RAM, RTX 3070 with 8 GB VRAM.

**Budget rule:** 8 GB VRAM is the limit. Lumen, Virtual Shadow Maps and Nanite all compete for
it. Keep texture sizes and Nanite density modest and check the frame cost before you add heavy
content. Do not enable features that raise the VRAM floor without saying so.

## 7. Modules and build

One runtime module, `Vice_Versa`. Flat layout: `.h` and `.cpp` sit side by side in
`Source/Vice_Versa/`, with no Public/Private split.

| Module | Host | Public deps | Private deps |
|---|---|---|---|
| `Vice_Versa` | Runtime, Default | Core, CoreUObject, Engine, InputCore | none |

- Targets: `Vice_Versa` (Game) and `Vice_VersaEditor` (Editor). No Client, Server or Program target.
- `DefaultBuildSettings = BuildSettingsVersion.V7`. `IncludeOrderVersion` not set.
- `PCHUsage = UseExplicitOrSharedPCHs`.
- No Slate, no OnlineSubsystem, no third-party library.
- No engine fork. The engine is an installed build.

Build command (verified paths):

```
"C:\Users\Administrator\Epic Games\UE_5.8\Engine\Build\BatchFiles\Build.bat" Vice_VersaEditor Win64 Development -Project="C:\Users\Administrator\Documents\Unreal Projects\Vice_Versa\Vice_Versa.uproject" -WaitMutex
```

For a rebuild and relaunch, use `Plugins/VibeUE/BuildAndLaunchGame.ps1`. Pass `-Map` when the task
targets a level other than the default.

## 8. Plugins

In `Plugins[]` of the `.uproject`:

| Plugin | Used for |
|---|---|
| `ModelingToolsEditorMode` | Editor modelling. Editor-only (`TargetAllowList: [Editor]`) |
| `ModelContextProtocol` | MCP endpoint for editor tools |
| `AllToolsets` | Registers the Epic editor toolsets |
| `PythonScriptPlugin` | Python inside the editor |
| `KismetAI` | Kismet MCP server (Blueprint and source editing). MCP writes need an authority grant first |
| `AIAssistant` | In-editor assistant panel |
| `VibeUE` | Services, skills and Python API. The project plugin lives in `Plugins/VibeUE` |

Not enabled, but their settings are present:

- **CommonUI** - `[/Script/CommonUI.CommonUISettings]` and three `CommonUI.*` cvars are in `DefaultGame.ini`, but the plugin is not in `Plugins[]`. Decide one way or the other before building UI.
- **EnhancedInput** - built in and enabled by default in 5.8. The input classes are set, so it is live.

### The import path is fixed

`Plugins/VibeUE/Source/VibeUE/Private/Module.cpp` escapes each space in the import path before it
writes the `@` line (lines 229 to 233):

```
FString EscapedPath = SamplePath.Replace(TEXT(" "), TEXT("\\ "));
Body = FString::Printf(TEXT("@%s\n"), *EscapedPath);
```

So import mode writes `@C:/Users/Administrator/Documents/Unreal\ Projects/...`, and the line
survives the first space. Do not patch this again. The backup from the change is
`Module.cpp.bak-20261212-import`, and the DLL built after it is the one in the status table.
Section 11, item 9 gives the test result and the reason copy mode is still the default.

## 9. Tool ownership - who edits what

Three owners act on the editor: Epic's engine toolsets, Kismet, and VibeUE. One task has one
owner, so two agents never edit the same asset.

**Session key for the `[authz-N]` ids.** The numbers start again at each editor session, and the two
sessions below used some of the same numbers for different events. Ids from the session before the
19:03 restart on 2026-12-11: `[authz-7]`, `[authz-19]`, `[authz-20]`. That log is gone, so these
cannot be checked again. The 18:30 create pass of that session also used 14; cite it by its time,
not by the number. Ids from the session after the restart: `[authz-3]` to `[authz-11]`, then
`[authz-14]` and `[authz-15]` in the 19:58 test. The 20:13 restart began a third session, so every id
above belongs to an earlier one. Read the time next to an id; a number alone is not proof of an event.

| Task | Use this | Do not use |
|---|---|---|
| Find, save, move or duplicate an asset | Epic `AssetTools`, or `unreal.EditorAssetLibrary` in Python. The Kismet gate does not cover either one. | Kismet `search_assets` only searches |
| Delete an asset | The editor user, in the Content Browser | A script or an Epic tool used to get past a Kismet refusal. Neither is gated, so a script must not use them to bypass one. |
| Read a Blueprint graph | Kismet `read_blueprint` (real pins plus `asset_revision`) | VibeUE or Epic graph readers |
| Add or wire Blueprint nodes | Kismet `insert_node` then `edit_blueprint` | VibeUE `build_graph` |
| Blueprint variables, components, interfaces | Kismet `manage_blueprint` | - |
| Widget Designer layout | Kismet `read_widget` / `edit_widget` | VibeUE `WidgetService` |
| Material graph | Kismet `read_material` / `edit_material` | VibeUE `MaterialService` |
| Anim Blueprint state machine | Kismet `manage_state_machine` | VibeUE `AnimGraphService` |
| Anim sequence keyframes | VibeUE `AnimSequenceService` | - |
| Landscape, foliage, terrain, map blockout | VibeUE (`LandscapeService`, `FoliageService`, `terrain_data`) | the engine has none |
| Performance and frame time | VibeUE `PerformanceService` | the engine has no measuring tools |
| Start or stop PIE | Epic `EditorAppToolset` | VibeUE defers to it |
| Logs | Epic `LogsToolset.GetLogEntries` (in-memory log) | Kismet `read_logs` - fails on Windows, see trap 15 |
| Screenshot | VibeUE `capture_image` | Epic capture tools return base64 text |
| Gameplay tags | Epic gameplay tag toolset | VibeUE only bulk-adds |
| State Tree, Behavior Tree, EQS nodes | Epic toolsets | VibeUE only bindings and repair |
| Niagara modules and renderers | Epic Niagara toolsets | VibeUE only colour, curves, HLSL |
| Data tables, data assets | Epic `DataTableTools` / `DataAssetTools` | - |
| User enums and structs | VibeUE `EnumStructService` | - |

Rules:

1. One writer per asset per task. Finish with one tool, let it save, then switch.
2. Re-read before you edit with Kismet. `expected_revision` fails on purpose when another tool changed the asset.
3. Keep asset editors closed during writes.
4. Batch with VibeUE `execute_python_code` when the task is multi-step and does not need Kismet revision tokens. The endpoint runs in tool-search mode and registers only `list_toolsets`, `describe_toolset` and `call_tool`. So give the tool name and leave out the toolset:

   ```
   call_tool(tool_name="execute_python_code", arguments={"code": "import unreal\nprint('ok')"})
   ```

   Add `toolset_name` only for an engine toolset (Epic's `AssetTools`, `SceneTools` and the rest). On a top-level VibeUE tool the call fails. Keep one script under about 30 seconds. The reply lists `saved_packages` and `dirtied_packages`. Check them, because the script saves by itself.

5. Kismet blocks MCP callers until a grant exists. `Content/Python/init_unreal.py` re-creates one at every editor start: `mcp`, `edit`, `create` and `delete` on `/Game`, label `auto-mcp`. **Agents do not stop for this.** A write is refused only if that script did not run. The manual line, same scope:

   ```
   KismetAI.Authority.Grant mcp edit,create,delete /Game auto-mcp
   ```

   The four fields are entry points (`panel`, `mcp`, `rest`, `http_agent_run`), operations (`edit`, `create`, `delete`), folders, and an optional label. `/` means every mount, so never widen the scope past the folder the task needs. Check with `KismetAI.Authority.List` and remove with `KismetAI.Authority.Revoke agent-blueprints` (an id, a label, or `all`).

   If a write still returns `AUTHORITY_REQUIRED`, run the grant line yourself through `execute_python_code` (call `unreal.SystemLibrary.execute_console_command` with the command text), then retry the write once. Do not switch to another tool only to get the write done. A grant covers compiles too, so `compile_blueprint` needs `edit` as well.

   Epic AssetTools and Python are not behind this gate. Tested 2026-12-11 18:56 local (23:56 in the log) on fresh assets. AssetTools.delete on BP_DeleteProbe returned true, and two seconds later the file was gone and the registry clean. unreal.EditorAssetLibrary.delete_asset on BP_DeleteProbe2 did the same. Neither wrote an authz line and neither got AUTHORITY_REQUIRED, so the gate does not stop them. Since 2026-12-12 the gate allows delete, so use the gated Kismet path and no prompt is needed. The project has no source control, so name the exact asset before a delete.

   A loaded asset is the exception. BP_GrantTest and BP_CreateProbeCopy had been opened earlier; their deletes removed the object and the registry entry but left the .uasset on disk, and the copy came back on the next scan. After a restart, delete leftovers before you open them, or use the Content Browser, which removes the file. Both were deleted on 2026-12-11 at 19:05 local.

   Update, 2026-12-12 02:03 local (07:03 UTC). **Solved: the grant is automatic.** `Content/Python/init_unreal.py` runs a revoke and a grant for label `auto-mcp` at 3, 12 and 30 seconds after each editor start. The log showed `Granted grant-412b3f134e09` at 02:03:06, and a Kismet `compile_blueprint` on `BP_Player` passed right after it. Kismet keeps grants in memory only, so this script is the only way to keep one. `OPS` in that file is `edit,create,delete` since 2026-12-12, at the user's request, so delete, rename and move pass too. This is now proven, not assumed: the restart at 20:13 local dropped `grant-e11f737a433b`, and `KismetAI.Authority.List` in the new session showed one grant only, the panel one (`grant-15ee4ef94cc3`, `/Game`, `edit` and `create`). Earlier restarts also dropped `grant-cd0aabf545c9` and `grant-0afe2cb1498e`. The folder was granted again at 20:17 local on 2026-12-11 as `grant-fab13da84310` (label `agent-blueprints`, `mcp`, `/Game/Blueprints`, `edit` and `create`), and `List` then showed 2 active grants. The startup script now re-creates it after every restart, so there is no manual step. Do not widen the grant beyond `edit,create,delete` on `/Game` without asking the user.

   Scope tested on 2026-12-11 at 19:16 local (00:16 in the log on 2026-12-12): a variable add to
   `/Game/ScopeProbe/BP_ScopeProbe` was refused with `AUTHORITY_REQUIRED` (`[authz-5]`), and nothing
   changed. The probe asset was deleted after the test.

What the `mcp` grant covers, tested on 2026-12-11. The tests ran under `grant-0afe2cb1498e`, label
`agent-blueprints`, with `edit` and `create` on `/Game/Blueprints`. The id changes at each restart,
but the rights each operation needs do not change. Tested again under `grant-e11f737a433b` on
2026-12-11 at 19:12 local: a variable added to and removed from `BP_GameMode` passed as `edit`
(`[authz-3]`, `[authz-4]`), and the asset was put back as it was. Blueprint edits and node adds and
removes pass as `edit`. Asset create passes as `create`. The create refusal came from the earlier
session as `[authz-7]`, under the `edit`-only grant. A Blueprint created in
`/Game/Blueprints/_Scratch` on 2026-12-11 at 19:21 local passed (`[authz-6]`) and was deleted after
the test. Asset delete is refused with `[authz-8]`, tested on a fresh Blueprint in
`/Game/Blueprints` on 2026-12-11 at 19:26 local, with the asset left in place, and it was removed
after the test. Rename and move are refused because both also need `delete`: retested on 2026-12-11
at 19:28 local, rename as `[authz-10]` and move as `[authz-11]`, with the asset left in place. A
second test at 19:58 local, on a scratch Blueprint in `/Game/Blueprints/_Scratch`, gave rename
`[authz-14]` and move `[authz-15]`, both refused for the missing `delete` right, and the scratch
asset was deleted after the test.
Duplicate passes as `create` (`[authz-19]`), and save passes as `edit` (`[authz-20]`), both from the
earlier session, tested at 23:41 in the log (18:41 local) on 2026-12-11. The `[authz-N]` numbers
start again at each editor session, so a number alone does not name an event. `[authz-7]`,
`[authz-19]` and `[authz-20]` come from the session before the 19:03 restart, and that log is gone,
so they cannot be checked again. `[authz-3]` to `[authz-11]`, plus `[authz-14]` and `[authz-15]` at
19:58 local, come from the session after it. Both sessions used 14, for different events. No cell in the
table below is unknown. `delete` was added at the user's request on 2026-12-12, so the refusals below describe the earlier `edit,create` grant.

| Operation | Rights the gate needs | Result (tests on 2026-12-11, before `delete` was granted) |
|---|---|---|
| Edit a Blueprint, add or remove a node | `edit` | passes |
| Create an asset or folder | `create` | passes since 18:30 local, in the earlier session; retested 2026-12-11 19:21 local under `grant-e11f737a433b`, `[authz-6]` |
| Delete an asset | `delete` | refused, `[authz-8]`, on 2026-12-11 at 19:26 local under `grant-e11f737a433b`; the asset was left in place |
| Rename or move an asset | `delete` + `create` | refused; tested 2026-12-11 19:28 local: rename `[authz-10]`, move `[authz-11]`; tested again 19:58 local: rename `[authz-14]`, move `[authz-15]` |
| Duplicate an asset | `create` | passes, `[authz-19]` from the earlier session |
| Save an asset | `edit` | passes, `[authz-20]` from the earlier session |

### After an editor restart

Do these four steps before you trust the editor again. A restart used to drop every grant; the startup script now re-adds one about 3 seconds in.

1. Check that MCP answers: call `list_toolsets` through `call_tool`. No answer means the editor is still loading. Wait and try again.
2. **Do not check the grant.** It is automatic: label `auto-mcp`, `/Game`, edit + create + delete, re-created at every editor start. An agent must never ask the user for `KismetAI.Authority.List`; the MCP endpoint does not expose it. Just do the write. If it is refused, run the grant line above once and retry.
3. Check Play In Editor only when the task needs it: `IsPIERunning`. Start it with `vibeue.exec_tool(EditorToolset.EditorAppToolset, StartPIE)`. A bare tool name does resolve: a bare `IsPIERunning` call worked at 20:07 local on 2026-12-11. Pass bSimulate false, playMode PlayMode_InViewPort, and warmupSeconds 2. Stop with `EditorToolset.EditorAppToolset.StopPIE`.
4. Never block the game thread while you hold a key. A Python sleep inside the same call stops the world from ticking, so the pawn cannot move and the test looks like a failure. Hold the key and wait from outside the game, for example with a shell sleep between two calls.

## 10. Conventions

- Naming: Epic defaults. Prefixes `BP_`, `IA_`, `IMC_`, `WBP_`, `M_`, `MI_`, `ABP_`, `AM_`, `AS_`.
- C++: `VICE_VERSA_API` per declaration. `AVice_VersaGameModeBase` is the current example.
- Object references: `TObjectPtr` in `UPROPERTY`.
- Log categories: none defined. Add a category before you log.
- Flat source layout. One class per file. File name equals the class name without the prefix.
- Asset paths are full: `/Game/Blueprints/BP_Player`.
- Colours are 0.0 to 1.0.

## 11. Known gaps and traps

1. ~~Missing Animation Blueprint~~ **Resolved 2026-12-11.** `BP_Player` Mesh is now AnimationSingleNode with no anim asset, so it no longer asks for a missing ABP. The project still has no skeletal mesh.
2. ~~No project default map~~ **Resolved 2026-12-14.** `GameDefaultMap=/Game/ViceVersa/Maps/L_ViceVersa` is set in `Config/DefaultEngine.ini:66`, so the editor and the packaged game start on that map.
3. ~~Two PlayerStarts~~ **Resolved 2026-12-11.** One scene start remains, `VV_PlayerStart` at (700, -380, 120), yaw 90. A bare VibeUE `StartPIE` call also adds a temporary `PlayerStartPIE0` at (0, 0, 0), and the game can choose it; teleport the pawn to `VV_PlayerStart` for a lane walk.
4. **No source control.** There is no `.git` folder. Nothing can be reverted. Create the repo before large edits.
5. **`CommonUI` settings with no plugin.** The ini asks for CommonUI behaviour the plugin cannot provide.
6. **`AVice_VersaGameModeBase` is dead code.** Nothing references it. Either use it or delete it.
7. **8 GB VRAM.** See section 6 before you add content.
8. ~~Dead exec path in `BP_Player`~~ **Resolved 2026-12-11.** Kismet found an unreachable second copy of the movement chain in the EventGraph: `AddControllerYawInput` feeding the W/S/D/A branches and `Jump`. Event Tick drove the other copy, so nothing reached this one. 28 orphan nodes were deleted in one atomic `edit_blueprint` call, the Blueprint recompiled with 0 errors and 0 warnings, and it saved. The graph now holds 35 nodes and 6 entry points. The `BeginPlay` and `ActorBeginOverlap` events are gone, so no loose ends remain there.

9. **The VibeUE plugin is modified - it is not stock.** On 2026-12-11 the guide marker in `Plugins/VibeUE/Source/VibeUE/Private/Module.cpp` (line 210) was patched from an em dash to a plain `-`, and every other non-ASCII character in that file was replaced too, so `VibeUE.GenerateAgentConfig` writes a plain ASCII `AGENTS.md`. The plugin was rebuilt, and it loads with no warnings. A plugin update from Epic or Fab will overwrite this change. Backups sit next to the file as `Module.cpp.bak-20261211`, `Module.cpp.bak2-20261211` and `Module.cpp.bak-20261212-import`. On the same day the whole plugin source was converted to plain ASCII: 218 source files, 131 of them changed, 3,674 characters replaced (em dashes, box-drawing banners, arrows, degree signs). All four batches built with `Result: Succeeded`. Two later builds followed: the Fab comment fix and the four list-ending comments, and the plugin loads after each. A copy of the original source tree sits at `Saved/VibeUE-Source-backup-20261211`. The current DLL is the build from 2026-12-11 at 18:50:28, 19,727,872 bytes, newer than every source file in the plugin. After any change to plugin code, follow `.agents/rebuild-checklist.md`. On 2026-12-11 at 18:50 local (23:50 in the log) the `@import` path in the same file was patched to put a backslash before each space, because both Claude Code and Gemini CLI end an import at the first space. Import mode now writes `@C:/Users/Administrator/Documents/Unreal\ Projects/...`; it was tested and the line holds the backslash at index 40. A failed import is silent, so keep copy mode unless an agent resolves the link.

10. **The MCP log level is set in config.** `Config/DefaultEngine.ini` ends with `[Core.Log]` and `LogModelContextProtocol=Log`, set 2026-12-11. At `Log` the editor log shows the useful `Running tool: ...` lines, and it also shows the `Unknown session id ... client should reinitialize` errors that the MCP client sends after each editor restart. The 20:13 launch cleared the log folder; the 19:03 log held two lines, and earlier logs held four to seven. They come at the start of a session. Change the value to `Fatal` to hide the whole category and those errors, and lose the tool lines with them. `Warning` is the worst choice: it hides the tool lines and still prints the errors. A backup sits at `DefaultEngine.ini.bak-20261211`.

11. **Ten Epic tool descriptions contain a dash - leave them alone.** Niagara (4), Blueprint (4), UMG (1) and material instance (1) descriptions hold an em dash or en dash. They come from the installed engine, not this plugin. Tool names, parameter names and the plugin JSON are plain ASCII, the text reaches the client intact, and any patch would be lost at the next engine update. Do not re-open this.

12. **The agent guide gives the skill count as `39 skill packs, 90 skills in all`.**
`VibeUE.GenerateAgentConfig` writes the count into `AGENTS.md`, `CLAUDE.md` and `GEMINI.md` from
`Plugins/VibeUE/Content/samples/AGENTS.md.sample`. The live count comes from the editor log line
`VibeUE: registered 90 skill(s)`, read on 2026-12-11. `Plugins/VibeUE/Content/Skills` holds 92 markdown
files: 39 `SKILL.md` packs and 53 sub-docs, so 39 packs plus 51 registered sub-docs make 90. The two
files under `references/` folders are not registered, and one earlier line said `39 skill packs, 92
skills in all`, which counted them. The sample said `~88` until 2026-12-11, then 91, then 90. Edit the
sample, never the generated files. Two edits on 2026-12-11 changed the sample: the count line, and the `currentMap` example, which now says `/Game/Untitled`. Their backups are `AGENTS.md.sample.bak-20261212-count` and `AGENTS.md.sample.bak-20261212-map`; those names use the UTC date, which is one day ahead after 19:00 local. A copy-mode run copies the sample word for word: on 2026-12-11 at
20:03 local the sample read `39 skill packs, 90 skills in all`, and the block in all three files
matched it line for line. If the two differ, fix the sample or the block, then compare them first.

13. **Notes inside the VibeUE block are lost.** The `BEGIN VibeUE` to `END VibeUE` block in the three agent files is rewritten on every generate run. A gotcha added there disappears. Put project rules in this file, or outside the markers, where the pointer and Freebuff note sit.

14. **The "Project files to read first" section comes from the sample.** Since 2026-12-11 it lives in `Plugins/VibeUE/Content/samples/AGENTS.md.sample`, as the last section after a `---` rule. A generate run writes it inside the `BEGIN VibeUE` block of `AGENTS.md`, `CLAUDE.md` and `GEMINI.md`. Edit the sample, not those three files: the next run replaces their copy, and a hand edit there is lost. The sample backup from that change is `AGENTS.md.sample.bak-20261211-ptr`. The gate limits line and the gotcha line sit outside the block in all three files, and survive a
run. Checked with a copy-mode run on 2026-12-11 at 19:33 local: the three files came out identical,
the block matched the sample line for line, and everything after `<!-- END VibeUE -->` was
unchanged apart from one extra blank line. Pre-run copies sit next to each file as
`*.bak-20261211-pregen`. The run writes the `BEGIN VibeUE` and `END VibeUE` marker lines with a plain
line break. A copy-mode run at 20:04 local on 2026-12-11 left all three files with 368 CRLF breaks and no lone LF, checked directly after the run with no conversion in between. So no conversion is needed now; still check after a run that the three files match each other. That run behaved the same way: the ponytail section, the gate-state bullet, the gotchas bullet
and the Freebuff note were all still there, and the text matched the pre-run copies apart from one
blank line. Copies from that run are `*.bak-20261211-pregen2`.

**Another client may be writing these files.** The sample skill count line changed at 20:02 local on 2026-12-11 to `39 skill packs, 90 skills in all`, and at 20:04 local the map example changed to `/Game/Untitled`, leaving `AGENTS.md.sample.bak-20261212-map`. The console command only reads the sample: `Module.cpp` builds the path at line 168 and never writes it. Some log runs are this chat's own tests through the MCP endpoint: `COMMAND_SENT` at 01:02:36, 01:02:50 and 01:04:26. But a run right after 01:17:27 printed `MISS` for two texts this chat had already replaced, and a report of `lines 372 | bare LF 4`, which matches no file this chat keeps (the context file is 376 lines and the agent files are 368). So something else on the same endpoint is running scripts. A `codex.exe` process was running from 19:40 local, but in a read-only sandbox, so it cannot be the writer. Expect the sample and the three agent files to change under you: read the sample's last write time and compare the block to it before you trust a copy.

15. **Kismet `read_logs` fails on Windows - proven 2026-12-12 01:50 UTC (20:50 local on 2026-12-11).** The plugin opens the live log with `IFileManager::CreateFileReader`, which asks for read share only. The editor holds that file open for writing, and Windows refuses the second handle, so the call returns `LOG_NOT_FOUND` for a file that exists. Proof: opening `Saved/Logs/Vice_Versa.log` with share `Read` fails, and with `ReadWrite` it succeeds. The code is `KismetAIModule.cpp` line 17747 in release 0.10.2, and the bug remains in 0.10.4
(the latest release, tested 2026-12-14). Use Epic's log tool instead, on the 8000 endpoint: `call_tool` with `toolset_name` `EditorToolset.LogsToolset`, `tool_name` `GetLogEntries`, and `arguments` `{"pattern": ".*", "category": "", "maxEntries": 100}`. `pattern` is required, and `category` must be empty because it defaults to `LogsToolset`, which is not a real category.

16. **Kismet is a separate MCP server, not an engine toolset.** `call_tool` with `toolset_name` `KismetAI.KismetAIToolset` fails with `Toolset not found` and lists 100+ registered toolset names. Kismet tools (`read_blueprint`, `insert_node`, `edit_blueprint`, `read_source`) come from `http://127.0.0.1:8323/mcp` and are called directly. Use `call_tool` and `toolset_name` only on the 8000 endpoint (VibeUE and Epic toolsets).

17. **Do not restart the editor for a small C++ change - added 2026-12-12.** Live Coding is on and works in this project. A change to a .cpp function body needs Ctrl+Alt+F11 only. A Blueprint, material, widget, level, data or Python change needs no build and no restart. Restart only for a header change that adds, removes or reorders a UCLASS, UPROPERTY, UFUNCTION or UENUM member, a class layout or base-class change, a Build.cs / Target.cs / .uproject change, a new file or module, VibeUE plugin code, or a Live Coding patch that fails. The BuildAndLaunchGame.ps1 line in section 8 and step 2 of .agents/rebuild-checklist.md apply to plugin rebuilds only - both stop the editor. Say the reason in one line before any restart. The same rule sits at the end of AGENTS.md, CLAUDE.md and GEMINI.md, outside the VibeUE markers, so a generate run keeps it.

18. **Blender and Krita are the fallback, not the first tool - added 2026-12-12.** Both are installed through Steam: Blender 5.3.1 at `C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe`, Krita 5.3.5 at `C:\Program Files (x86)\Steam\steamapps\common\Krita\krita\bin\krita.exe`. Use them only when the editor cannot do the job: a painted texture, a decal or a UI sprite (Krita), or a complex model, UV unwrap, rig with skin weights or normal bake (Blender). Run them headless: `--background --python` for Blender, `<in.kra> --export --export-filename <out.png>` for Krita, but only with no Krita window open: otherwise the file opens in that window and no export is written (seen 2026-12-12). Export into `Saved/ArtExport/`, then import into `/Game/ViceVersa/`. Keep the .blend or .kra source under `Content/ViceVersa/Source/`. The full rule sits at the end of `AGENTS.md`, `CLAUDE.md` and `GEMINI.md`, and in the three rule files.

## 12. Team and process

- Team size and roles: [unknown]. One machine, one project.
- Source control: none yet. No `.git`, no Perforce.
- Review bar: [unknown].
- Docs: `AGENTS.md`, `CLAUDE.md` and `GEMINI.md` are generated from the VibeUE plugin. Edit the plugin file, not these, or the next generate run overwrites them.
- Skill library: `Content/Skills` (32 assets) and `.agents/skills` (7 folders). A byte-for-byte copy of the 32 assets sits in `SkillAssetsBackup`, checked on 2026-12-11.

## 13. Free setup (2026-12-12)

- **The free AI is Freebuff.** It already has both editor servers: `unreal engine` on 8000 and `Kismet` on 8323, plus `Shell` and `Windows`. No key and no subscription is needed for agent work.
- **Every app now has both servers.** `.cursor/mcp.json`, `.gemini/settings.json`, `.vscode/mcp.json`, `.kiro/settings/mcp.json` and `.codex/config.toml` mount `unreal-mcp` (8000) and `Kismet` (stdio through `C:\Users\Administrator\kismet-mcp.py`). Claude gets Kismet from its global `kismetai` entry. The launcher reads the editor's own key file; never copy the token into a config.
- **The Kismet panel needs its own model.** It stays empty without a key. Free choices: a Google Gemini API key (free tier, no card, prompts may be used to improve Google products) or Ollama / LM Studio on a local port. This is optional: the MCP tools work without the panel.
- **No paid key is required.** A 2026-12-12 test of the exact launcher command returned a valid initialize reply from `kismetai` 0.10.2.
## 14. Working defaults (2026-12-12)

- **Ponytail is always on.** Take the smallest change that fully solves the task. No extras, no "for later" code. End with one or two lines on what you skipped and any risk. The user never types "ponytail".
- **You split the work, not the user.** When the user states a goal, divide it by asset (level, Blueprint, material, UI, input) and do the independent parts at the same time. Never ask the user to name agents or choose tools.
- **One writer per asset.** Reads run in parallel. Two agents must not edit the same asset at once; Kismet refuses the stale edit by design.

## 15. Vice Versa scene facts (2026-12-12)

- **The scene level is `/Game/ViceVersa/Maps/L_ViceVersa`.** Content lives under `Content/ViceVersa/`. `Content/Python/viceversa_step1.py` builds the materials, post process and look test; `viceversa_step2.py` runs it and places `VV_BeachHouse` at (800, 600). Both scripts are safe to re-run and replace only their own actors.
- **Palette colours are display-referred.** `M_VV_NeutralTone` replaces the tonemapper and writes the colour straight to the back buffer. Send the hex value unchanged; a converted linear value shows a darker colour on screen. The PIE capture and the sampled pixels agree.
- **Python `unreal.Rotator` positional arguments are not pitch/yaw/roll.** `unreal.Rotator(-6, 37, 0)` gave pitch 37, yaw 0, roll -6. Always pass keywords: `unreal.Rotator(pitch=..., yaw=..., roll=...)`. C++ `FRotator(Pitch, Yaw, Roll)` is normal.
- **Unfocused PIE runs at 3 FPS and thin floors tunnel.** A 10 cm ground let the physics cube and the pawn fall through. The sand slab is now 2 m thick. Call `unreal.PerformanceService.set_background_throttling(False)` for unattended PIE checks.
- **Play uses `AViceVersaPlayerCharacter` and `AViceVersaGameMode`.** The level's World Settings `DefaultGameMode` is `/Script/Vice_Versa.ViceVersaGameMode`, whose `DefaultPawnClass` is the character; `VV_LookCamera` no longer auto-possesses. `VV_PlayerStart` is on the sand at (700, -380, 120), yaw 90. A bare VibeUE `StartPIE` call added a `PlayerStartPIE0` at (0,0,0) and spawned the pawn there; the lane checks teleported the pawn to `VV_PlayerStart` first.
- **The project has no legacy input mappings.** Neither `Config/DefaultInput.ini` nor the engine `BaseInput.ini` defines `+AxisMappings`, so `BindAxis("MoveForward")` alone does nothing. `AViceVersaPlayerCharacter::SetupPlayerInputComponent` adds W/S/A/D, mouse, arrow and Space mappings to the local `UPlayerInput` and calls `ForceRebuildingKeyMaps(false)`; `true` restores config defaults and drops them. It runs on every possession and skips the add when W is already mapped, so a respawn cannot double the axis speed. The log line `ViceVersa input: MoveForward has N keys` shows the result.
- **`VV_Sky` had BlockAll collision and ejected everything inside it.** The sphere is scaled to a 60 m radius, so the pawn spawned inside it and slid to the world edge. `set_collision_enabled(NO_COLLISION)` alone left the profile at BlockAll; `viceversa_step1.py` now also sets the `NoCollision` profile. Cheapest PIE check: the pawn stands still at z≈90.
- **`inject_key` reaches the game in both Play modes.** In-viewport Play needs one real click on the game view first (it focuses the viewport); after that a 2 s W hold walked the pawn 8.7 m. `is_input_key_down` can read false even while the hold moves the pawn, so judge delivery by the pawn, not the flag. Floating PIE needs no click. Measured 2026-12-12: W 418-645 cm forward, S backward, A/D strafe, Space held 0.3 s jumps 117 cm. A Space **tap** does not jump because `StopJumping` clears the pending jump in the same frame.
- **Mouse look needs real OS input.** Raise the Preview window with `SetWindowPos`/`SetForegroundWindow`, click it, then send `mouse_event(MOUSEEVENTF_MOVE)` deltas: 150 px right gave +21.9 deg yaw, 100 px down gave -14.6 deg pitch, and the camera forward Z went negative (looks down). `PlayerController.InputPitchScale` is negative, so the Up arrow needs a **-1** mapping; with +1 the Up arrow looks down while the mouse stays correct.
- **The porch view needed two visibility fixes, not a collision fix.** The body used the pink house material and vanished against the pink wall, so it now uses `MI_VV_Sun` (yellow) with the cream head. The body and head also hide when the camera comes closer than 135 cm: the 115 cm paper body fills the frame at about 133 cm, and the actor tick runs after the spring arm so it reads the shortened length. Measured 2026-12-12: walking up the stairs, the pawn stops at y=248 with the capsule 42 cm from the wall and the arm stays 427 cm back (no clip). Facing out at the landing, the arm collapses to 30.5 cm and the body hides; on the stairs the arm stops at 130 cm on the stair ramp. The camera keeps its level default (a -10 degree tilt was tried and cut as a global change).
- **The beach house is a hollow paper cutout with four rooms you can walk into.** Teal siding `#7EAEA1` with darker plank strips `#5E8B82`, white trim `#F7F2E4`, dark gable roof `#48453F` with the ridge front to back so the porch sees the stepped gable triangle, wood porch, railings and stilts. The shell is 8.6 x 8.5 m (eave 528, ridge 655); the deck top at 274 cm is the interior floor; walls are 20 cm thick and lined with cream planks, dark beams and a ceiling fan. Front-left kitchen (fridge with magnets, green uppers, counter, sink, tall side window), front-right living (couch with coral and bamboo pillows, coffee table, three bamboo screens, lamp with a sun-yellow shade, framed picture, hanging plant), back-right bedroom (coral bed, dresser, slatted window), back-left hall (white back and side doors with wood casings, bench, coat rail). The front doorway stays at local x -170..-50 (world 630..750); the bedroom doorway is at world 820..940; interior frames use `MI_VV_Wood` and baseboards `MI_VV_Line`; the extra colours are `MI_VV_Floor`, `MI_VV_Metal`, `MI_VV_Fabric`, `MI_VV_Couch`, `MI_VV_Bamboo` and `MI_VV_Line`. A C++ `FRotator` Pitch is positive up, so the right roof slope needs Pitch -14.5; with +14.5 the two slabs open like wings. Re-run `viceversa_step2.py` after any house C++ change: it deletes and re-places `VV_BeachHouse` (556 components) and saves the level. Walked 2026-12-12: a 5 s W hold from `VV_PlayerStart` went 14.5 m through the door to the back hall (y 1068, z 364); a second walk entered the bedroom at x 880 and reached the back wall, so the lane and the bedroom doorway are clear. **Live Coding does not rebuild default subobjects:** a constructor change compiled with result Succeeded, but the CDO kept 224 parts and a new spawn was a mixed 179; quit, build and relaunch fixed it, then step2 gave 556. Check the CDO part count after a constructor change.
- **A material instance created after the editor started leaves the character on the default material.** The player body is `MI_VV_Sun`; the class default object is built when the class loads, so a new instance shows `WorldGridMaterial` until the next editor launch. `AViceVersaPlayerCharacter::BeginPlay` now loads the path again when the body still has the default material.
- **The step 1 material rebuild is skipped when the assets already exist.** `DeleteMaterialExpression` asserted (`!IsRooted`) after a crashed save. `run(..., rebuild_materials=True)` forces it; without the flag existing graphs are kept.
- **Every surface is flat paper with no outlines (2026-12-12).** `Content/Python/viceversa_step3.py` builds `MPC_ViceVersa` and four masters: `M_VV_PaperFibre` (two grain octaves, `Color` x `Tint`), `M_VV_SkyGradient` (Bottom to Top by vertex normal, `SkySpan` 2.4 and `Falloff` 0.7 before `Saturate`), `M_VV_SunDisc`, `M_VV_SunBand`; every `MI_VV_*` is re-parented to `M_VV_PaperFibre`. Run step3 after step1, because step1 re-parents the instances back to `M_VV_Paper`.
- **The outline hulls are gone from the C++ constructors.** `ViceVersaBeachHouse` dropped from 556 to 442 components and `OUTLINE PARTS` reads 0; the unused `M_VV_Outline` / `MI_VV_Outline` assets stay on disk. Live Coding does not rebuild default subobjects (see the 556 note above), so after a constructor change quit, build, relaunch, then re-run `viceversa_step2.py`.
- **`MPC_ViceVersa` carries every colour of the cycle:** `Tint`, `SkyTopColor`, `SkyBottomColor`, `SunColor`, `SunBandColor`. `AViceVersaDayNightCycle` (`ViceVersaDayNightCycle.h/.cpp`) interpolates six keys (05.5 / 08 / 12 / 17 / 18.6 / 21) and writes them at 10 Hz; `CycleSeconds` 240, `TimeOfDay` 18.6, `bAnimate` true. `AViceVersaGameMode::BeginPlay` spawns one when the level has none, and one is placed at (0,0,0) as `VV_DayNightCycle`.
- **An MPC colour into a float3 multiply must be masked to RGB.** `Tint` is a 4-component MPC output, so `Multiply` against a float3 made the whole material fail with `Arithmetic between types float3 and float4 are undefined` and the scene went black. Insert a `ComponentMask` (RGB) between the collection parameter and the multiply.
- **The sun is one flat disc plus five stripe boxes on a 90 degree yaw pivot.** The disc radius is 1150 and the five stripes are 62 tall, 175 apart. `PlaceSun` lays the stripes out on every refresh (position, chord width, visibility), so a change to those constants shows at once. Keep the stripe count at five: Live Coding patches the constructor but not the class default object, so extra stripe components need a respawn or a restart. The pivot's rotation must be applied to the offset in code: `PivotRotation.RotateVector(FVector(SunDepth, Horizontal, Height))`. Without it the sun sits 90 degrees off screen. `Horizontal = SunSweep - 2 * SunSweep * Progress` with `SunSweep` 2600, so the sun sets on the right of the default view. At 18.6 it stands at world (1560, 4200, 1469). From `VV_PlayerStart` the house hides it, so look from the sand or use the editor camera.
- **Setting a PIE or editor time from Python needs a tuple:** `cycle.call_method('SetTimeOfDay', (18.6,))`. A bare float fails with `'args' (float) must be 'tuple'`. `unreal.StaticMeshComponent` has no `get_component_location`; read `get_editor_property('relative_location')`.
- **Checking the cycle without PIE:** snapshot `unreal.ViewportService.get_viewport_info()`, call `get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(location, rotation)`, `capture_image` with `source` `editor`, then restore the pose from the snapshot. Verified this way at 08:00 (pale blue sky, low sun), 12:00 (blue zenith, pale sun high), 18:36 (magenta to pink sky, yellow disc with orange stripes) and 22:00 (deep purple sky, pale moon with no stripes).
- **The clouds are flat paper discs placed by `Content/Python/viceversa_clouds.py` (2026-12-12).** Nine clouds of six puffs each, 46 static mesh actors labelled `VV_Cloud_*`, all tagged `ViceVersaClouds`; the script deletes its own actors before it places them again. `M_VV_Cloud` is unlit: the colour is `SkyBottomColor` mixed 30 percent toward `SunColor`, so a cloud follows the cycle with no key of its own, plus the two paper grain octaves. It sways on World Position Offset, so no actor tick is needed and no header change and no restart either. Faces point at the middle of the scene through `pitch -90, yaw bearing + 180` on a cylinder; actors are 4 cm thick.
- **World Position Offset is multiplied by the actor scale, so every puff of a cloud must have the same size.** With per-puff sizes the puffs drifted by different amounts and a cloud tore itself apart over about a minute. With one size per cloud the sway stays rigid, and the amount is small (46 to 64) because the scale is about 8.6. The sway runs on local +Y, which is the sideways axis of a cloud after its rotation, so clouds move along their own tangent.
- **The sun is one model: a disc with stripes and rays, no halo (2026-12-12).** The wide 1250 halo disc is gone. It sat 80 cm behind the striped disc and read as a second sun. `Content/Python/viceversa_light.py` now places twelve flat rays (1230 to 1980 out, 52 wide, 4 cm thick) in `M_VV_SunRay`: unlit, opaque, `SunBandColor` plus the paper grain, so the rays match the stripes. `M_VV_SunGlow` (unlit, `SunBandColor` mixed 55 percent toward `SunColor`, `GlowLift` toward white, a swell of `0.94 + 0.06 * sin(Time * 0.9)`) is kept for `MI_VV_Flare` only. A real light would do nothing here, because every surface is unlit.
- **A translucent ray material is not clean enough for a fade.** A first `M_VV_SunRay` was translucent with `opacity = 1 - NightAmount`; at night the rays still left faint pale lines across the moon disc. The rays are opaque now and `PlaceSun` hides the tagged actors at night instead, the same way it hides the stripes.
- **The ray actors are attached to the cycle actor's `SunPivot` component**, so they travel with the sun all day and go out at night with the disc. Find the pivot with `cycle.get_components_by_class(unreal.SceneComponent)` and the name `SunPivot`, set every part to `ComponentMobility.MOVABLE`, then `attach_to_component(pivot, "", KEEP_WORLD, KEEP_WORLD, KEEP_WORLD, False)` after the world pose is set. The actors carry the tag `ViceVersaSunRay`; `PlaceSun` walks the world for that tag and sets `GetRootComponent()->SetVisibility(bDay, true)`.
- **Do not build a ray rotation with `compose_rotators` plus `get_forward_vector`.** A rotator with pitch -90 has its forward vector straight down, so every ray landed 1400 cm under the sun and edge on. Use `unreal.MathLibrary.make_rot_from_xz(direction, normal)` with the ray direction built from the disc plane axes (sideways and up); then the thin axis stays on the sun normal and the ray shows its flat face.
- **The sun and the moon share one arc and now carry paper faces (2026-12-12).** `M_VV_SunDisc` and `M_VV_SunBand` are built by `_body` in `viceversa_step3.py`: the MPC colour masked to RGB, times a paper grain octave (`GrainStrength` 0.035). The disc also gets four UV-space craters that fade in only at night: night is `saturate((0.55 - luminance(Tint)) * 3.33)`, so the noon, golden and sunset keys give 0 and the night key gives 0.81. Craters darken by 0.30 with a hard edge (8 x ratio), so they read as cut paper. `PlaceSun` already shortens the night arc and scales the disc to 0.72, so the moon is the same disc, smaller, with a face.
- **NEVER delete a material expression that Python has already read.** `delete_material_expression` asserts `!IsRooted` (UObjectBaseUtility.h:209): the Python wrapper roots the node, then the delete marks it for garbage. On 2026-12-12 this emptied `M_VV_SunDisc`, killed the editor's Python interpreter (later calls failed with `SystemError: unknown opcode` and `0xC0000005`), and wedged the game thread for 260 s until an approved restart through `tools/editor-restart-guard.ps1`. Grow a graph in place instead: pass the existing node as `_body(..., base=<existing CollectionParameter>)`, reconnect Emissive to the new multiply, keep the old node as an unused leaf. Fixing a wrong constant is a property write on that node, not a rebuild.
- **A capture taken right after a level load can be overexposed and white.** The first shot after the 2026-12-12 restart showed a white scene with a glow at the frame edge; the next shot a minute later was correct. Capture, and if the image is blown out, capture once more before changing anything.
- **The flare ghosts stay off the sun: `FlareReach` runs 1.10 to 2.10 (2026-12-12).** A reach under 1.0 put a ghost on the sun disc itself when the sun sat near the middle of the frame. Judge the change in PIE: the editor has no player camera.
- **The lens flare is real screen space, so the loop moves it, not the script (2026-12-12).** `Content/Python/viceversa_flare.py` builds `MI_VV_Flare` (an instance of `M_VV_SunGlow` with `GlowLift` 0.75) and places six thin paper pieces, discs and 45 degree diamonds, tagged `ViceVersaFlare` and `FlareSlot0` to `FlareSlot5`. `AViceVersaDayNightCycle::PlaceFlare`, called from `ApplyTimeOfDay`, reads the player camera manager, puts each piece at 1400 cm in front of the camera on the mirrored line from the sun through the screen middle, turns it to face the camera, and hides the set when the sun is behind the camera. A fixed 3D chain does not work: it stays next to the sun from every angle.
- **The editor has no player camera, so `PlaceFlare` returns early there** and the pieces keep the pose the script gave them, on the line from the sun to (0,0,300). Judge the flare in PIE, not in the editor viewport. Seen at 18:24 in PIE on 2026-12-12: a pale disc over the pawn and ghost discs over the porch and the left wall.
- **The paper shadows are hard slabs, and the loop swings them (2026-12-12).** The scene has three: `HouseShadow` on `VV_BeachHouse` (1100 cm run), `BoxShadow` and `PalmShadow` on `VV_LookTest` (240 and 220 cm). `AViceVersaDayNightCycle::UpdateShadows`, called from `ApplyTimeOfDay`, finds every component whose name ends in `Shadow`, points it away from the sun, stretches it from 0.9 to 3.2 times by the sun height, lifts it 25 cm above the sand, and hides it at night.
- **Florida weather is built into the day cycle, not a second actor (2026-12-12).** `AViceVersaDayNightCycle` writes two more scalars, `StormAmount` and `RainAmount`, and darkens a copy of the palette key before `WriteCollection`: a wet season cell builds from 13:30, breaks 15:00 to 17:30, clears by 19:30, and a slow swell (`sin(TimeSeconds * 2PI / 420)`) leaves about three afternoons in ten dry. `Content/Python/viceversa_weather.py` builds `M_VV_Rain` (unlit translucent, MPC `Tint`, opacity `RainAmount * 0.42`, World Position Offset that falls 1600 cm and loops with a phase from the world position) and `M_VV_Bolt` (`Tint * 1.35`), then places 239 thin drops (`VV_Rain_###`, tag `ViceVersaRain`, never inside the house footprint) and three joined zigzags of four slabs (`VV_Bolt_NN_S`, tag `ViceVersaBolt`, `BoltIndex<n>`). `PlaceWeather`, called from `ApplyTimeOfDay`, shows the drops while `RainAmount > 0.02` and flashes one bolt for 0.09 of a 2.7 s period while `StormAmount > 0.45`. Verified in the editor at 16:00 (full rain, grey sky, pale sun, bolt on show) and 10:00 (no drop, no bolt).
- **A paper lightning bolt needs width, and each slab must span two points.** Slabs 5 cm wide at 4 km vanished, and a slab placed by its middle with a 45 degree roll left gaps. Each piece now runs from the point above to the point below, scaled to the distance, with `make_rot_from_xz((0, 1, 0), direction)`, 55 cm wide. A forced bolt needs `animate` off on the cycle first: `PlaceWeather` rewrites every visibility at 10 Hz.
- **The stretch base is a component tag, not a stored scale.** `Content/Python/viceversa_shadows.py` writes `ShadowRun=<cm>` on each slab. A cached authored scale creeps: a Live Coding patch clears statics, the slab is then read in its moved pose, and each patch makes the shadow longer. Add the tag when a slab is added, and run the script again.
- **The late shadow keeps growing instead of freezing at 3.2 (2026-12-12).** The 8 degree elevation floor, not the 3.2 cap, was the real limiter: from 20:30 on the raw stretch held at 1/tan(8 deg) = 7.12, so every slab stood still for the last hour of the day. The floor is 2.5 degrees now, and the cap creeps with the raw value (`3.2 + 0.5 * saturate((raw - 3.2) / 25)`), so the house shadow runs 36.1 m at 20:30, 37.7 m at 21:00 and 39.5 m at 21:30, its longest. The 18:36 reference is unchanged at 27.5 m. Checked in PIE on 2026-12-12 with `SetTimeOfDay` reads; at 21:18 the tip still lands on the sand, not the sea. The moon shadow follows the same curve, so it is longest just after moonrise and shortens as the moon climbs.
- **The house keeps a faint moon shadow after 21:30 (2026-12-12).** Only `HouseShadow` stays visible at night; `BoxShadow` and `PalmShadow` still switch off with `bDay`. `UpdateShadows` swaps in `MI_VV_ShadowNight` (a copy of `MI_VV_Shadow` with `Color` 0.90, 0.79, 0.56, about the sand colour with 5 percent taken out) and swaps the day instance back at 21:30. The paper material multiplies `Color` by the MPC `Tint`, so this reads as a faint dark band on the night sand: measured 8 to 9 out of 255 levels darker than the sand beside it at 23:00. The slab run is unchanged at 1100 cm, so the moon shadow is the same 35 m as the evening one. Seen in PIE at 23:00 on 2026-12-12; a hide-the-slab A/B capture proved the band's shape.
- **Live Coding fails without a message when a Play session is running or when UBT finds nothing to build (2026-12-12).** `LiveCoding.Compile` then logs only `Live coding failed, please see Live console`. Stop PIE first, and when the source did change but the log stays silent, read the compiler text from `C:/Users/Administrator/AppData/Local/UnrealBuildTool/Log.txt` (for example `error C2039: 'SetMaterial': is not a member of 'USceneComponent'` - cast the slab to `UStaticMeshComponent`). If UBT answers `Target is up to date` and no patch lands, `touch` the `.cpp` and compile again.
- **A slab without the `ShadowRun=` tag grew by up to 3.2x per refresh and caused the night `InverseFast` errors (2026-12-12).** `HouseShadow` on the beach house had no tag (the level copy was never tagged), so `UpdateShadows` fell back to its current scale, wrote the stretched length back into that scale, and read it again 10 Hz later. At night the sun is low, so `Stretch` pins at 3.2 and the slab reached a scale of 2.1e32 in seconds; the world transform went NaN and the renderer logged `NaNs found on Bounds for Primitive HouseShadow` plus `TMatrix<T>::InverseFast()` errors about 10 times a second. The fallback now caches the first seen scale in a static map and the run is clamped to 10..5000 cm, and `AViceVersaBeachHouse` adds the tag in its constructor. The level copy was tagged by hand and saved. Verified in PIE at 22.5 with animate on: `HouseShadow` held scale 35.2 for 12 s and the log stayed at 758 `InverseFast` lines (the last one 22:35:45, before the 22:37:23 patch).
- **All three doors swing only when the player pushes them, and each shut pose is a tag (2026-12-12).** `Content/Python/viceversa_doors.py` attaches each leaf's knob and panes to it (`attach_to_component` with `KEEP_WORLD` on location, rotation and scale) and writes `DoorHome=x,y,z,yaw,swing,hingeEnd` on the leaf: the front `DoorPanel` (+95, +1), the `BackDoor` into the hall (-95, -1) and the `SideDoor` into the room (-95, -1). A leaf is solid (`BlockAllDynamic`, set by the same lambda in the constructor and by the script), so a shut door stops the player. `AViceVersaPlayerCharacter::Tick` reads the tag, works the hinge out from the widest local axis and the hinge end, and moves a leaf only inside 120 cm while the player walks into it faster than 35 cm/s. A blocked capsule has no speed left, so the push also reads `GetCharacterMovement()->GetCurrentAcceleration()`, which keeps pointing at the door while W is held. Each leaf keeps an angle and an angular speed in a static map: a push carries it on, damping stops it at the end of the swing, and past 200 cm from the leaf it is pulled shut again at 110 deg/s squared. Seen in PIE on 2026-12-12: a sweep through the shut front door stopped the capsule at y 243.8 from y 230; half a second of W opened it to yaw -175 and the player walked in to y 434; four seconds after the player was moved 400 cm away the leaf was back at yaw 90 on its own. The back door reached -95 with its window, two mullions and knob on the same yaw, the side door -95 with its knob. `ViceVersaBeachHouse` writes the same tag in its constructor, but Live Coding does not rebuild the class default object, so after a constructor change run `viceversa_doors.py` on the placed house instead of waiting for a restart. A C4458 warning is an error here: a local named `Owner` in an actor file fails the patch with `declaration of 'Owner' hides class member`, and the reason is only in `Intermediate/Build/Win64/x64/UnrealEditor/Development/Vice_Versa/<file>.cpp.sarif`. The door knob (`DoorKnob`, `DoorKnobRose`) is made in `AViceVersaBeachHouse::OnConstruction`, not in the constructor, so a patched placed house gets it only from a real re-spawn (`spawn_actor_from_class` at 800,600,0, then `viceversa_doors.py`): a location nudge does not re-run construction and Live Coding never rebuilds the class default object. A child of the door leaf inherits its 6 x 110 x 196 scale, so the knob needs `SetAbsolute(false, false, true)` plus offsets divided by the leaf scale, or it renders squashed flat. A restart throws every Live Coding patch away: after the 15:20 restart on 2026-12-12 the front door stayed shut with the player 40 cm from it, because the loaded module had no swing code at all, while the shut tag and the knob (both baked into the level) were still there. Touch `ViceVersaPlayerCharacter.cpp` and run `LiveCoding.Compile`, then start PIE and look for `ViceVersa doors: N door panels found` in `Saved/Logs/Vice_Versa.log`; that line is printed by the new body, so it proves the swing is live. The panel list is cached per world behind `static TWeakObjectPtr<UWorld>`, so the actor scan runs once instead of every frame. Seen on 2026-12-12: shut at yaw 90 with the player on the sand, yaw -175 and location (630.2, 344.8, 373) with the player 40 cm from the door, shut again after walking off.
- **A new Play session can leave the door cache dead, and a fast leaf snapped (2026-12-12).** The panel list is static and was keyed on the world pointer only. A new Play session can reuse the same `UWorld` address, so `Tick` skipped the scan while the cached weak pointers were dead: no leaf moved, though the shut leaf still blocked the player, and no `ViceVersa doors:` line appeared. `Tick` now rebuilds the list when any cached panel is invalid. `DoorMaxSpeed` fell from 320 to 190 deg/s, so the 95 degree front leaf takes about 0.5 s instead of 0.33 s, and the head sphere moved from 68 to 48 cm above the capsule so it sits on the torso instead of floating 18 cm over it. Seen in PIE on 2026-12-12 at the front door: a temporary push log gave angle 41 at 0.2 s and 82 at 0.45 s after contact; the knob rode the leaf to (631.7, 391) at yaw -175; the camera stayed at the full 420 cm on the porch and about 350 cm inside the doorway, with the body still shown. Spawn on the deck at z 400 to test the front door: at z 90 the player stands under the raised porch and the camera sees the deck from below.
- **The stars are paper discs on a dome and fade with one scalar (2026-12-12).** `Content/Python/viceversa_stars.py` builds `M_VV_Star` (unlit, translucent, `SunColor` x paper grain, opacity = `NightAmount` x `StarOpacity` x a twinkle) and `MI_VV_Star_A/B/C` (1.0, 0.72, 0.48 brightness), then places 190 flat cylinders on a 5400 cm dome, `pitch 90 + elevation`, facing the beach, tagged `ViceVersaStars`. Twinkle phase is `dot(WorldPosition, (0.013, 0.017, 0.011))` and `TwinkleSpeed` 1.8, so no two stars blink together and no per-star material instance exists. `night_parameter()` adds the `NightAmount` scalar to `MPC_ViceVersa`; `step3.py` now also writes that scalar, so it survives a step3 run. `AViceVersaDayNightCycle::NightAmountForHour` (`.cpp` only) ramps it 0 at 19.5 to 1 at 21.0, holds 1 to 4.5, and fades to 0 at 5.8; `WriteCollection` sends it with the five colours. Seen in the editor on 2026-12-12: 190 stars at 23:00, none at 12:00, half faded at 20:20.
- **A modal dialog freezes the editor and aborts MCP calls.** An `Overwrite Existing Object` prompt held the game thread for 95 s, `health.json` showed `gameThreadStallSeconds` 94.9, and every call returned `AbortError`. Prefer patching a live graph (`create_material_expression` + `connect_material_expressions`) over rebuilding an asset that may already exist.
## 16. Trap 19 - agents restarted the editor (2026-12-12)

- The log shows the editor close at 02:24:47 and reopen 11 seconds later with `-Map /Game/ViceVersa/Maps/L_ViceVersa`. That is `BuildAndLaunchGame.ps1`, run for a change that Live Coding could have patched.
- Why the old rule failed: the restart rule sat near the end of the rule files, and the VibeUE build section near the top says to use that script. The first rule an agent reads won.
- Fix: the block `EDITOR-RESTART-RULE` is now line 1 of `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` and `.github/copilot-instructions.md`, and it sits just after the front matter in `.cursor/rules/grant.mdc` and `.kiro/steering/grant.md`. The block sits outside the VibeUE markers, so `VibeUE.GenerateAgentConfig` keeps it.
- The only allowed restart path is `tools/editor-restart-guard.ps1`. It refuses without `-UserApproved`, and it writes every request to `Saved/AgentLogs/editor-restarts.log`.
- `BuildAndLaunchGame` is in the Shell tool `blockedCommands`, so a direct run through that tool is refused. To allow it again, remove that entry in the Shell tool settings.
- **Live Coding can be triggered from Python, no keystrokes.** `unreal.SystemLibrary.execute_console_command(world, "LiveCoding.Compile")` with `world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()` starts the same patch as Ctrl+Alt+F11. The log shows `LogLiveCoding: Display: Starting Live Coding compile.` then `Live coding succeeded`. Verified 2026-12-12 02:32 local on a `UE_LOG` line added to `AViceVersaPlayerCharacter::BeginPlay`; the line printed on the next PIE start, same editor PID.
- **`StartPIE` needs its full options object.** A bare `{}` fails with "input params are required". Pass `{"options": {"bSimulate": false, "playMode": "PlayMode_InViewPort", "warmupSeconds": 3}}`.
- **The Unreal MCP server takes many clients at once, so a chat that reports "0 tools" has a dead session id, not a busy port.** Checked 2026-12-12 on UE 5.8: 4 client sessions ran together, each `tools/list` returned the same 11 top-level tools, and a session idle 10 minutes still answered. `FModelContextProtocolServer` keeps `Sessions` as a plain array with no cap and no timeout, and `FModelContextProtocolSession::Status` only has `Initializing` / `Initialized`. A request with an unknown or old session id gets HTTP 404; with no id, HTTP 400. Session ids live in editor memory only, so every editor restart invalidates every connected chat. Fix in the chat: reconnect the Unreal connection or open a new chat; do not restart the editor. Probe script: `Saved/AgentLogs/mcp-client-probe.ps1` (initialize + `tools/list` + tool count, printed per session).

## Trap 20 (2026-12-12): never delete a material node that the editor roots

`MaterialEditingLibrary.delete_material_expression` marks the node as garbage, and
`MarkAsGarbage` asserts `!IsRooted()` (`UObjectBaseUtility.h:209`) on a rooted node. A
collection parameter is rooted while `MPC_ViceVersa` is loaded. The assert corrupts the
in-process Python interpreter: later calls fail with `unknown opcode`, then the editor
crashes with 0xC0000005, and Python stays dead until a restart. Seen in the log at
2026-12-12 08.23 UTC: `M_VV_SunBand` kept `MaterialExpressionCollectionParameter_0` and
`M_VV_SunDisc` was left with no nodes.

Fix, in place: `viceversa_step3._clear` skips collection parameters, and `_collection`
reuses the node that is already there by `parameter_name`. Do not delete-and-recreate.
After a hard Python crash the interpreter cannot be recovered in-process: one guarded
restart is the only cure.

## 17. Paper pause menu and where the pawn comes from (2026-12-12)

- `WBP_PauseMenu` (`/Game/ViceVersa/UI/WBP_PauseMenu`) is the paper pause menu. Its
  layout is generated by `Content/Python/viceversa_pause.py` (`build()` rewrites the
  whole tree, saves, and writes `Saved/WidgetPreviews/WBP_PauseMenu.png` at 1920x1080).
  The grain is `/Game/ViceVersa/UI/Textures/T_PaperGrain` (seamless 256x256, generated
  by `C:/tmp/papers.ps1`). The texture is bright, so on a dark card a 0.07 white tint
  is already a visible paper tooth; 0.28 turns plum grey. The flat panel uses 0.01
  (see the 2026-12-13 flat section): 0.03 already mottles the flat tone.
- **The pawn in PIE is `ViceVersaPlayerCharacter` (C++), not `BP_Player`.** The map is
  won by the C++ `ViceVersaGameMode` ("Game class is 'ViceVersaGameMode'" in the log),
  and `BP_Player` is not spawned. A pause graph added to `BP_Player` therefore never
  runs (verified 2026-12-12 18:14 local: P pressed, pawn still
  `ViceVersaPlayerCharacter`, nothing paused, no widget).
- The project module does **not** link `UMG`, so a C++ pause handler that creates a
  widget needs `PrivateDependencyModuleNames.Add("UMG")` in `Vice_Versa.Build.cs` and
  a full editor restart. This is the clean way to wire Escape.
- In PIE, the **Escape key stops the session** before the game sees it
  (`InputService.inject_key('Escape')` tore the world down at 23:14:06 in the log).
  Use `P` for testing, or keep Escape for the packaged game.
- `unreal.InputService.inject_key('p')` sends a key to the PIE viewport without OS
  focus; `unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()`
  starts a real PIE session and `..._end_play()` stops it.
- To screenshot a window without bringing it to the front, `C:/tmp/shotwin.ps1
  -Hwnd <hwnd> -Dst <png>` uses `PrintWindow`; `C:/tmp/shot.ps1` copies the visible
  screen instead.

### Pause menu hookup (2026-12-12, after the approved restart)

- `Vice_Versa.Build.cs` now links `UMG`; `ViceVersaPlayerCharacter.cpp` binds `Escape`
  and `P` (`FInputKeyBinding`, `bExecuteWhenPaused`, weak lambda) to toggle
  `WBP_PauseMenu`, `SetGamePaused`, `GameAndUI` input and the mouse cursor. Body-only
  change plus one Build.cs restart; Live Coding covers later edits.
- Verified in PIE on `L_ViceVersa`: first `P` logged `ViceVersa pause: menu open` and
  `is_game_paused` returned True; second `P` returned False.
- **Trap (my mistake, fixed):** a VibeUE cleanup that deleted "unconnected" Branch
  nodes matched every `K2Node_IfThenElse` carrying only connected exec pins, because
  `BlueprintPinInfo.is_connected` is False for unwired pins and the check used a
  truthy default. It removed the four movement branches of `BP_Player` as well. They
  were rebuilt (forward/back/right/left, `Get bHeld*` -> Condition) and the asset
  compiles and saves again. A copy from before is at
  `Saved/Autosaves/Game/Blueprints/BP_Player_Auto1.uasset`. Never delete nodes by a
  guess about pin connectivity: list the exact ids first.
- The editor window was minimized during the PIE test, so the composited menu over the
  game was not seen; the design is proven by
  `Saved/WidgetPreviews/WBP_PauseMenu.png`.

### Pause menu clicks (2026-12-13)

- The menu rows and the two mission lines are real `UButton`s (`RowMap` ... `RowSettings`,
  `RetryButton`, `RestartButton`). They were unbound, so nothing happened on a click.
- Each button got a live `On Clicked` event in the Widget Blueprint EventGraph, created with
  `unreal.BlueprintService.create_component_bound_event(BP, 'EventGraph', ButtonName, 'OnClicked')`
  and wired to one shared `Remove from Parent` node (8 exec links into one input is legal).
- `ViceVersaPlayerCharacter.cpp` now watches for that: a namespace `bool bPaperPauseOpen` plus
  `IsPaperPauseOpen()` (`IsValid() && IsInViewport()`) and a check at the top of `Tick` that
  resumes, restores GameOnly input and hides the cursor. `BeginPlay` sets
  `PrimaryActorTick.bTickEvenWhenPaused = true`, and Tick returns early while paused.
- Live Coding can be started headless-ish from `C:/tmp/livecoding.ps1`: it restores the editor
  window, focuses it and sends Ctrl+Alt+F11. The log line `LogLiveCoding: Display: Live coding
  succeeded` is the proof.
- Screenshot of the real paused game: `Saved/WidgetPreviews/pause_in_game.png`, taken with
  `C:/tmp/shotwin.ps1` (PrintWindow) on the editor window while PIE ran inside the viewport.
  `capture_image` is NOT registered on this endpoint, so PrintWindow is the way to see UMG.
- Click test without a human: `C:/tmp/clickat.ps1 -X <x> -Y <y>` clicks a point given in
  1200 px window-screenshot space and puts the cursor back. Map row = 114,172;
  Retry Checkpoint = 640,214.

### Graphics API restart (2026-12-16)

- The pause-menu **Restart now** and the startup saved-API check both relaunch the game.
  They must pass the current command line to the new process, minus the old RHI flag;
  otherwise `-windowed` and `-ResX`/`-ResY` are lost. Both call
  `VVOptions::RelaunchWithAPI`; the `RestartArgs` helper lives in `VVGameOptions.cpp`.
- `RestartArgs` is quote-aware: it splits the command line into tokens with Windows
  backslash rules (a backslash only escapes a quote; backslashes before whitespace are
  literal), keeps quoted values intact (including RHI flags inside quotes), removes
  standalone `-vulkan`, `-dx12`, `-d3d12`, `-dx11` and `-d3d11`, and drops the first
  token when it matches the executable path or its filename.
- The startup explicit-flag check uses `VVOptions::HasExplicitAPI()` with the same
  tokenizer, so a quoted `-dx12` or `-dx11` does not suppress the saved-API relaunch.
  `VVOptions::RunningAPI()` is shared by the pause menu and the startup check; it treats
  D3D11 as a separate running API (2), so the menu shows the restart notice and
  **Restart now** while running DirectX 11.
- Verified on the packaged `Release-Vulkan-8` build:
  - Startup saved DirectX 12 from Vulkan with
    `-windowed -ResX=800 -ResY=450 -nosound -foo="bar -dx12 baz"` relaunched with
    `-dx12 -windowed -ResX=800 -ResY=450 -nosound -foo="bar -dx12 baz"`; child title
    `PCD3D_SM6`, log `running DirectX 12`.
  - Pause-menu **Restart now** DirectX 12 to Vulkan and Vulkan to DirectX 12 with the
    same quoted argument preserved `-windowed` and the quoted `-dx12`; child titles
    `SF_VULKAN_SM6` and `PCD3D_SM6`.
  - A bare executable-name launch (`Vice_Versa.exe -windowed ...`) relaunched with
    `-dx12 -windowed -ResX=800 -ResY=450 -nosound`; the exe name was removed.
  - `-foo=C:\logs\ -dx11 -windowed -ResX=800 -ResY=450 -nosound` with saved DirectX 12
    did not relaunch; it ran D3D11 SM5 (`PCD3D_SM5`), log `running DirectX 11`. The menu
    switch from DirectX 11 to Vulkan relaunched with
    `-vulkan -foo=C:\logs\ -windowed -ResX=800 -ResY=450 -nosound` (no `-dx11`; the
    backslash argument preserved), title `SF_VULKAN_SM6`.
- Windowed test gotcha: the game applies `FullscreenMode` from `GameUserSettings.ini`
  at startup, so `-windowed` alone does not force an 800x450 window. Set
  `FullscreenMode=2` (Windowed) with `ResolutionSizeX=800`/`ResolutionSizeY=450` for
  the 800x450 menu coordinates.

### Retry Checkpoint and Restart Mission (2026-12-13)

- The pause menu's two mission lines now run C++ on the pawn:
  `RetryFromPaperPause` (public `UFUNCTION`, header) and `RestartFromPaperPause`.
  `OpenPaperPause` binds them with `UButton::OnClicked.AddDynamic` on
  `WidgetTree->FindWidget("RetryButton"/"RestartButton")`, so the widget graph does not
  need a cast. A header change needed one guard restart (build succeeded, PID 27016).
- Retry goes to the mission start, held in `PaperCheckpointLocation` and set in
  `BeginPlay`. Any level actor tagged `Checkpoint` replaces it when the player stands in
  its bounding box (the level has none yet, so retry currently means "back to spawn").
- Restart is `UGameplayStatics::OpenLevel(this, "/Game/ViceVersa/Maps/L_ViceVersa")`.
  In PIE this logs `LogLoad: LoadMap` and the new world spawns at `VV_PlayerStart`.
- The header function must be **public**: a namespace free function cannot bind a
  private member with `AddDynamic` (C2248).
- A local named `Controller` inside a Pawn member function is error C4458 (hides
  `APawn::Controller`). Use `PC`.
- Seeing the buttons for a click test: their normal brush is transparent, so the text is
  all you see. `WidgetService.set_brush` a bright tint, restart PIE, screenshot, then set
  the tint back to `(R=0,G=0,B=0,A=0)` and save.
- Clicking while paused needs the editor window focused. `C:/tmp/clickat.ps1` does
  `SetForegroundWindow` first. Measured hit points in the 1200 px window shot:
  Retry Checkpoint (748, 213), Restart Mission (748, 242) - these moved right when the
  mission block was right-anchored (they were 627 before). Re-measure if the layout
  changes again: hover the line and take a shot instead of trusting these numbers.
  **Superseded 2026-12-13:** the flat restyle moved the rows, so use the fresh points
  in the flat section below (Map row 67,219 in the PIE window; Retry 803,412 in the
  1444 px editor window).

### Bottom hint bar spans the screen (2026-12-13)

- `WBP_PauseMenu` had `BottomBar` on a fixed 1920 px canvas slot, so on a screen wider
  than 1920 the black bar stopped short and the dim wash showed past it. The slot now
  spans the width (`CanvasPanelSlot::SetAnchors` min (0,0) max (1,0), offsets 0/1000/0/80)
  and the `Hint` text is right-anchored (anchors 1,1, offsets -820/1016/780/50), so the
  text rides the right edge. **Superseded 2026-12-13:** the bar now starts at the side
  panel's right edge (left offset 540), not at 0, so it never covers the menu.
- Slots are reachable from Python by object path:
  `unreal.load_object(None, BP + '.WBP_PauseMenu:WidgetTree.Screen.CanvasPanelSlot_12')`.
  `WidgetBlueprint.WidgetTree` is protected, so the slot path is the way in. Call
  `bp.modify()` first or the package stays clean and `save_asset` returns False.
- `unreal.BlueprintService.compile_blueprint` answered "Failed to load blueprint" while
  the widget was dirty right after a direct slot edit; `unreal.BlueprintEditorLibrary
  .compile_blueprint(bp)` plus `EditorLoadingAndSavingUtils.save_packages` worked.
- `capture_preview(BP, 2560, 1080)` is the quick proof that a strip reaches the right
  edge; the PIE viewport here is only about 1514 px wide and cannot show the gap.

Correction to the row above: the bar and hint are pinned to the **bottom** edge too, not
only the right edge. `BottomBar` anchors (0,1)..(1,1) with offsets 0/-80/0/80 and `Hint`
anchors (1,1)..(1,1) with offsets -820/-64/780/50. That is pixel-identical at 1920x1080
and keeps both at the bottom edge on a taller or shorter screen. The builder functions are
`bottom_span()` and `bottom_right()` in `viceversa_pause.py`, and the asset matches them
(previews at 2560x1080 and 2560x900, plus a PIE shot).

The chapter block and the two mission lines now right-anchor too: `ChapterLabel`,
`ChapterName`, `RetryLine`, `RetryButton`, `RestartLine`, `RestartButton` use anchors
(1,0)..(1,0) and offsets left = -(width + 90), top = design y, right = width, bottom =
height. `right_edge(w, y, h, z)` in `viceversa_pause.py` builds that slot.

### Flat side menu, like the reference (2026-12-13)

- The menu is now a flat plum panel (`PANEL = "#262234"`) with a 0.03 white grain, a
  pink outline `VV` mark, small line icons and regular-weight labels. The selected row
  is a silver gradient bar (`T_RowGradient`) inset 20 px from the left; the panel runs
  to the bottom edge, and the black hint bar starts at the panel's right edge (x=540),
  so nothing covers the side menu at the bottom.
- Icons and the gradient are generated, not imported art: `Content/Python/viceversa_icons.py`
  writes 64x64 PNGs with a tiny pure-Python rasterizer and imports them to
  `/Game/ViceVersa/UI/Textures/Icons/T_Icon_{Map,Game,Store,Help,Camera,Settings}` plus
  `/Game/ViceVersa/UI/Textures/T_RowGradient`.
- **Trap: `EditorAssetLibrary.load_asset`, `does_asset_exist` and `list_assets` return
  empty in this editor session** (the registry answers `get_assets_by_path`, but the
  library does not). `WidgetService.set_brush` goes through the library, so every
  texture brush silently failed. Set brushes straight on the widget objects instead:
  `unreal.load_object(None, BP + '.WBP_PauseMenu:WidgetTree.<Name>')`, then
  `set_editor_property('brush', SlateBrush)` for Images and `set_editor_property(
  'widget_style', ButtonStyle)` for Buttons. `SlateBrush.ImageSize` is the deprecated
  `DeprecateSlateVector2D`, which Python cannot construct: set it with
  `brush.import_text('(ImageSize=(X=24,Y=24))')`.
- The outline-only `VV` needs three things on the TextBlock font: `outline_settings`
  with `outline_size` 3 and the pink `outline_color`, `separate_fill_alpha` True, and
  `color_and_opacity` alpha 0. `WidgetService.set_font` drops the colour, so set the
  `SlateFontInfo` struct directly.
- `build_layout(..., "replace")` keeps the EventGraph: after the rebuild a click on the
  Map row still closed the menu, and Retry still logged
  `ViceVersa pause: retry to checkpoint V(X=700.00, Y=-380.00, Z=90.15)`.
- **PIE can open in its own window** (`Vice_Versa Preview [NetMode: Standalone 0]`,
  found with `C:/tmp/wins.ps1`). `SetForegroundWindow` alone does not raise it; use
  `C:/tmp/focus.ps1 -Hwnd <hwnd>` (ShowWindow + AttachThreadInput), then
  `C:/tmp/key.ps1 -Key P -Hwnd <hwnd>` and `C:/tmp/clickwin.ps1 -Hwnd <hwnd> -X -Y`
  (raw window pixels). `focus.ps1` un-maximises the window, so restore it with
  `C:/tmp/maximize.ps1` afterwards.
- Fresh hit points: Map row (67, 219) in the 1286x760 PIE window; Retry Checkpoint
  (803, 412) in the 1444x1237 editor window while PIE runs in the viewport.

### Pause overlay and chapter block (2026-12-13)

- The flat dim wash is gone. `Dim` is now an `Image` whose brush is
  `/Game/ViceVersa/UI/Textures/T_PauseWash`, generated by `viceversa_icons.wash()`
  (320x180, dark plum 20/16/30, alpha 0.92 at the left edge down to 0.62 at the top
  right, plus a 0.04 vignette). Slate stretches it to the screen, so the
  game shows through a soft gradient: darkest left and bottom, lightest behind the
  chapter text.
- **The blur behind the menu is a post-process material, not UMG.** UMG cannot blur
  the 3D scene (Background Blur only blurs Slate content). `M_VV_PauseBlur`
  (`Content/Python/viceversa_blur.py`) is a post-process material at
  `BL_SCENE_COLOR_AFTER_TONEMAPPING`: one Custom node does a 17 tap blur of
  `SceneTextureLookup(UV, 14, false)` using the `TexCoord[0]` viewport UV, because
  `MaterialExpressionViewportUV` does not exist in this engine's Python. The taps
  sit at 0.012 UV (about 23 px at 1920) and 0.024 UV, and the camera stacks three
  copies of the material, so the kernel reads wide and smooth without a huge tap
  count. **A SceneTexture node cannot feed a Custom node as a texture:** its output
  is already a sampled colour, so `SceneTex.SampleLevel(...)` fails with "invalid
  format for vector swizzle" and "undeclared identifier". Use the helper.
- **Known warning:** saving the material logs two or three `Failed to compile
  Material ... Default Material will be used in game` lines with `Internal Error`
  for editor preview permutations of `FPostProcessMaterialPS`. The
  after-tonemapping permutation the camera uses compiles: PIE shows the blur. Do
  not chase the warning; if a cook ever loses the blur, replace the helper with a
  two-pass box blur.
- `ViceVersaPlayerCharacter.cpp` (namespace, body only, Live Coding) holds
  `SetPauseBlur(Character, bOn)` with a weak camera and a weak material pointer.
  On adds three `FWeightedBlendable(1.0f, Material)` entries to the follow camera;
  on close it removes every entry with that object from the stored camera, so the
  clear works even if the pawn is already gone. `OpenPaperPause` turns it on after
  the widget is up, `ClosePaperPause` turns it off, so the P key, Escape and a menu
  button all give a sharp game again. Checked in PIE on 2026-12-13: soft behind the
  open menu (`Saved/WidgetPreviews/pause_blur.jpg`), sharp after the menu closed
  (`pause_resumed.jpg`).
- Chapter block, all in `right_edge(...)` boxes 420 wide with a 60 px right margin:
  `CHAPTER 1` at y 150 (20 px, white, letter_spacing 120), `GONE FISHING` at 178
  (36 px bold pink, no outline), `RetryButton` at 268, `RetryLine` at 316,
  `RestartButton` at 346, `RestartLine` at 394 (1 px, white at 0.55 alpha). 420 was
  560: at a narrow 4:3 size the wider block reached into the side panel. The mission
  labels start at the rule's left edge, like the reference. A Button centres its
  content, so `Justification` alone does nothing: the TextBlock needs a slot with
  `Horizontal Alignment: Left` (`mission_label()` in the builder). The hint text
  ends on the block's right edge (margin 60). The two
  mission labels are left-justified, so both start at the block's left edge and the
  rule runs to the right edge, which is what the reference shows.
- **PIE in its own window needs `focus.ps1` before any click.** `SetForegroundWindow`
  alone leaves the PIE window behind the editor: the click lands on the editor and the
  button never fires. `C:/tmp/focus.ps1 -Hwnd <pie hwnd>` (ShowWindow + AttachThreadInput)
  then `C:/tmp/clickwin.ps1 -Hwnd <pie hwnd> -X -Y` works. The menu also opens without
  OS focus through `unreal.InputService.inject_key('p')`.
- **Size check without a resizable PIE window.** `r.setRes` and `MoveWindow` do not
  change the PIE window here (it stays at desktop size), so judge the layout with
  `WidgetService.capture_preview(BP, w, h)`, which renders the same widget at any
  size. Done for 2560x1080 (ultra-wide), 1440x1080 and 1024x768 (4:3) on 2026-12-13:
  the block keeps its 60 px gap and no longer touches the panel at 1024 wide
  (`Saved/WidgetPreviews/pause_wide.png`, `pause_four3.png`, `pause_small43.png`).
- Re-checked after this change in the separate PIE window (1286x760): Map row closed the
  menu, Retry logged `retry to checkpoint V(X=700.00, Y=-380.00, Z=90.15)`, Restart
  logged   `restart mission` and `LoadMap: /Game/ViceVersa/Maps/L_ViceVersa`.

### Town life: pedestrians and traffic (2026-12-14)

- `Content/Python/viceversa_life.py` deletes and places the town life: four paper
  pedestrians (`ViceVersaPedestrian`, labels `VV_Ped_Path_1`, `VV_Ped_Walk_1..3`) and
  two traffic cars (`VV_Traffic_1..2`), all tagged `ViceVersaLife`, then saves the
  level. Re-running it resets every actor to its route start.
- Pedestrians walk a route, pause at each waypoint, swing arms and legs, and use
  NoCollision so they pass through the player, cars and each other. The beach walker
  follows the sand; the three sidewalk walkers use street u/side points.
- Traffic is a two-point one-way street route on the north lane (side +150, clear of
  the parked cars at -220). `AViceVersaCar::AutoDrive` drives to the second point and
  teleports back to the first at the east end. The route ends lie outside the town, so
  the wrap is off screen.
- **`RouteIndex` is a UPROPERTY now** (`VisibleAnywhere`), so the saved start index
  survives PIE duplication, and `AutoDrive` no longer forces index 1. `VisibleAnywhere` is
  read-only to Python: set it with `actor.set_route(route, start_index)`, not
  `set_editor_property`. Car 1 saves 0, and its first tick on point 0 advances it to 1;
  car 2 saves 1 so it heads east from the mid-street spawn.
- Verified in PIE 2026-12-14 after the rebuild (editor 3908): for 96 s both cars held
  side 150.0 and yaw 16.0, stayed on index 1, and wrapped 9 and 10 times with no backward
  step. Car 2 was already at u=125 and moving east at t=0.4 s, and a reload of the level from
  disk read back 0 and 1, so the saved index survives both PIE and a reload.
  The four walkers were verified in the same level earlier. `Saved/VibeUE/Captures/life-street.png`
  shows a walker on the north sidewalk and the tan traffic car beside the parked pair.
- A car with `bAutoDrive` ticked and no usable route would sit parked and refuse a
  driver: fewer than two distinct route points, or `RouteSpeed` 0. `SanitizeAutoDrive`
  (file-local, called from `OnConstruction`, `Tick` and `PostEditChangeProperty`) sees
  that state, turns `bAutoDrive` off and logs a `Warning` with the actor label, so the
  car becomes a normal parked car the player can drive. `PostEditChangeProperty` (editor
  only, override under `WITH_EDITOR`) runs it when `bAutoDrive`, `Route` or `RouteSpeed`
  changes, so the details panel warns and corrects at edit time. `SetRoute` cannot make
  the state: it sets `bAutoDrive` from the point count.
- Traffic cars cannot be taken, and `AViceVersaCar::Enter` is the only owner of that
  rule: it refuses the seat when `bAutoDrive` and logs "is on a traffic route, no entry".
  `ToggleCar` collects free cars within 300 cm, sorts them by distance and calls
  `EnterCar` on each until one reports a driver, so a nearer traffic car cannot block a
  normal car in range. No `bAutoDrive` read remains in the character. Entry was the only
  way to take a car off its route.
- Traffic shoves a pawn out of the lane instead of braking: `Move` checks a 140x120x80
  box 260 cm ahead (constants in the anonymous namespace), then moves any pawn there
  1.2x ahead and 1x sideways (away from the car's centre line) for that tick. The pawn
  clears the car's width before the sweep: it leaves at side 313, 163 cm from the lane
  centre, while the car reaches 134 with the 42 cm capsule, so the margin is 29 cm.
  The car holds its route and cruise speed. A blocked normal car still stops.
- Verified 2026-12-14 after the town guard patch: 151 s of PIE with the player on the
  north sidewalk (side 405) and in the lane; both cars held side 150.0 and yaw 16.0,
  index 1, driver false, and wrapped 13 and 14 times. E at 232 cm did not enter; a
  second run pressed E during a real pass within 287 cm and got the refusal, and
  `VV_Car_Start` still opened and closed normally (driven true, then false).
- Verified 2026-12-14 after the Live Coding patches (no rebuild; body change): in PIE,
  `VV_Car_Start` (0 route points) was set to `bAutoDrive` true twice. Each time the value
  returned to false with "ViceVersa car: VV_Car_Start has AutoDrive but no usable route;
  traffic off", and E at 250 cm then entered the car (player z 130) instead of refusing.
  `VV_Traffic_1` with `RouteSpeed` set to 0 healed the same way and took a driver (z
  132.6); `VV_Traffic_2` kept `bAutoDrive` true, speed 700, side 150 and kept moving.
- Verified 2026-12-14 (Live Coding, header override patched without a restart): in PIE,
  `set_editor_property` on `bAutoDrive` with notification cleared it to false inside the
  same call, with the warning at 03:56:40 - that is `PostEditChangeProperty`. The same
  set with notify mode `NEVER` stayed true until the next tick, which then logged at
  03:56:49, so the two paths are separate and both work.
- Rebuilt through the guard 2026-12-14 four times. The fourth build (editor 22040,
  `Result: Succeeded`, DLL 23:03, car and UHT gen compiled) put the AutoDrive guard and
  `PostEditChangeProperty` in the DLL. PIE on it: both traffic cars ran 3 laps each
  (234 samples, auto true, 2 points, speed 700, side 150.0, median 661 cm/s, 0 warnings);
  `VV_Car_Start` (0 points) set to auto cleared to false inside the same call with the
  warning, and E then entered it (driven true, z 130).
- Earlier builds: first build (editor 6612, DLL 22:26)
  put the lockout and the shove in the DLL; E at 289 cm was refused and `VV_Car_Start`
  opened and closed. Second build (editor 24984, DLL 22:33) made the car the only owner:
  E at 290 cm logged the car's "is on a traffic route, no entry" and no car was taken.
  Third build (editor 4880, `Result: Succeeded`, DLL 22:38) added the nearest-first
  retry: traffic at 204.4 cm was refused, `VV_Car_Downtown_1` at 205.0 cm was entered,
  and `VV_Car_Start` entered and left. The first retry build failed with C2664 because
  `TArray<T*>::Sort` passes dereferenced references; the comparator takes `const T&`.
- Verified 2026-12-14: with the player in the north lane, car 2 held 660-662 cm/s
  (RouteSpeed 700), side 150.0 and yaw 16.0 through the shove. The player moved from
  side 150 to 313 and 70 cm ahead in 0.25 s, then the car passed. A second run with W
  held (the player walking back into the lane) held 660-676 cm/s and ended at side 313.
  The first patch failed on a missing `Engine/OverlapResult.h` include; the second
  succeeded, and the 90 cm push box left only 2 cm of margin, so it was widened to 120.
- Tooling: `tools/editor-restart-guard.ps1` splatted an array, so `-Map` went positionally
  into `ReadyTimeoutSec` and every `-Map` restart failed before the build. Fixed 2026-12-14
  with a named-parameter hashtable. If the launcher logs "could not be terminated" for
  UnrealEditor, the editor can still be exiting: check the process, then re-run the guard;
  it then finds no editor and builds and launches in one pass.

## 18. Paper loading screen (2026-12-14)

- `WBP_LoadingScreen` (`/Game/ViceVersa/UI`) is the paper card. `Content/Python/viceversa_loading.py`
  (`build()`) imports the four 1392x752 plates (`T_Load_Town/House/Storm/Night`), the torn edges and
  the tack into `/Game/ViceVersa/UI/Textures/Load`, then rewrites the layout. The WBP's four hidden
  `Plate1..4` images hold the brushes, so a packed build keeps the art.
- `UViceVersaLoadingScreen` (C++) owns the motion: 0.2 s fade in, eased bar to 90%, stop-motion
  jitter every 0.09 s, plate push-in, torn-strip slide every 4.5 s, hint every 3.5 s.
  `UViceVersaLoadingSubsystem` shows the card, warms the map package, travels after 0.45 s, and
  closes on `FCoreUObjectDelegates::PostLoadMapWithWorld` (0.3 s fill + 0.65 s hold + 0.3 s fade).
  `RestartFromPaperPause` calls `TravelToMap`. The card is not shown on the first Play load.
- **Measured 2026-12-14 (PIE, editor 4780):** pause menu > Restart Mission logged `show` at
  07:30:46.639, `travelling` 47.091, `LoadMap` 1.251 s, `map ready` 48.350, `removed` 49.607
  (2.97 s on screen). Frames showed 39% during the load, 100% after it, then the game; a W hold
  moved the pawn. No `show` line came before the click.
- The load blocks the game thread, so the card stands still for the 1.251 s load. Do not add a
  longer fake bar without a second thread or async level streaming.
- An image URL that ends `.jpg` can still be PNG data. `file` showed PNG and Unreal's JPEG
  importer failed; rename to `.png` before importing.
- `WidgetService.capture_preview` writes one file name for every size, so copy the PNG after each
  size when both previews are needed. `unreal.WidgetBlueprintFactory` and its `parent_class`
  property work from Python; `WidgetBlueprint` itself has no `parent_class` to read back.
- Two restarts in a row passed: `07:38:07` and `07:38:26` each showed, travelled and removed.
  `HandlePostLoadMap` clears the travel lock with or without a card, and the 20 s timeout removes
  the card even if it never ticks. The plates are drawn with a cover scale on screens wider than
  1.85:1, so they crop instead of stretching.
- `Config/DefaultGame.ini` always-cooks `/Game/ViceVersa/Audio`, `UI`, `Materials`, `Phone`,
  `Ocean` and `/Engine/BasicShapes`. `Config/DefaultEngine.ini` sets
  `GameDefaultMap=/Game/ViceVersa/Maps/L_ViceVersa`. Both read back through
  `EngineSettingsService` on 2026-12-14. The plates are 1392x752 (the generator's size) and
  upscale 1.38x at 1080p. The packaged build is covered in the next bullet.
- **Packaged check (2026-12-14),** built from `BuildCookRun` into `Saved/Packaged/LoadCheck`
  (Development, ~1.5 GB): run `tools/package.ps1`, which picks a free `KISMETAI_PORT` so the
  cook's Kismet server does not clash with the editor's 8323. The cook then has no errors and
  needs no `-IgnoreCookErrors`. `KismetAI` is `TargetAllowList: ["Editor"]` in `Vice_Versa.uproject`,
  so the game target does not load it. KismetAI 0.10.4 is the latest release (2026-12-12), and
  VibeUE 5.0 is the current UE 5.8 build; no plugin update was available. The package boots into
  `/Game/ViceVersa/Maps/L_ViceVersa` in 1.4 s. Restart Mission loads the map a second time (`pkg-game8.log`: two loads, no fatal,
  no `SkipPackage`), and the pause blur shows (`pkg8_pause.jpg`). `UpdateShadows` keeps its
  materials in `TStrongObjectPtr` statics and checks the house slab with `IsValid`, so a second
  load is safe. `DirectoriesToAlwaysCook` has `/Game/ViceVersa/Materials`, `/Game/ViceVersa/Phone`,
  `/Game/ViceVersa/Ocean` and `/Engine/BasicShapes`: the pause blur, player cutout,
  `DA_StarterPlan` and the 23 Ocean wake/splash/reef packages cook. The package logs no cutout
  ensure, no `DA_StarterPlan` skip, no pause-blur warning, no Ocean `SkipPackage` and no
  `Can't compile`. `M_VV_PauseBlur` needed a connected SceneTexture (PostProcessInput0) node so
  `SceneTextureLookup` exists; it compiles for SM5 and SM6. `pkg8_after.jpg` shows the level after
  the restart. The final rebuild (`package-dev11.log`) cooked with the port override and 0 errors;
  `pkg-game9.log` boots the map with no cutout/StarterPlan/blur/Ocean/fatal lines. Card frames:
  `pkg_card_town_35.jpg`, `pkg_card_town_39.jpg`, `pkg_card_beach_40.jpg`.
- The build needed an unrelated fix: `FMath::FRandRange(74,264)` in `ViceVersaPlayerCharacter.cpp`
  was an ambiguous int call under 5.8 warnings-as-errors; the literals are floats now.

- L_ViceVersa airport geometry and Sequencer share a +10 m vertical datum. Use Saved/AgentLogs/TPA-Scale-Live/VerifyAirport.py for the mapped layout. The older TPA4 probes assume the compressed map and ground height. Do not run the retired flatten.py mesh-copy experiment, which destabilized embedded Python.
- Airport flights use VV_Jet level actors, including VVA_CommercialApron for A10. VerifyAirport.py checks the sloping jetways. The old wings.py rebuilds the static planes and would disconnect the seven cabins. Save the current level after placement because a mesh save alone does not persist actors.
- Tampa Bay apron blend (2026-12-15): run `python tools/tampabay/blend_edges.py` then `python tools/tampabay/verify_blend.py`; apply with `editor_apply.py` (`meshes`, `trim_instances`, `verify`, `verify_locks`). Aprons stay 0.03 m outside AP/LEG, and `HISMComponent.remove_instances(list)` takes one argument. Do not rerun `blend_edges.py` on the already-trimmed manifest; restore `Saved/TampaBay/backup/before_blend` first (the script now aborts on an already-blended manifest unless `TB_BLEND_FORCE=1`). Offline apron JSON has 10,390 tris, while the live GeometryScript meshes have 9,427 because zero-area cm-rounded slivers are dropped. The old-ocean blue wedge inside AP (`KL_Ocean`) cannot be covered without writing geometry inside the lock.
- `VV_Sky` must be hidden on its sky component, not only the actor. For performance checks in PIE, call `PerformanceService.set_background_throttling(False)`, teleport the PIE pawn with movement mode `MOVE_NONE`, and read `PerformanceService.frame_timing()` (returns a JSON string in Python; `render_thread_ms` reads 0 here). Use `Saved/TampaBay/out/gpu_mem.ps1` for dedicated VRAM; `MemReport -full` D3D12 totals are virtual, not dedicated.
- **Packaged standalone measurement (2026-12-15):** launch `Saved/Packaged/LoadCheck/Windows/Vice_Versa/Binaries/Win64/Vice_Versa.exe` without `-log`; `-log` opens a separate debug console window that can be picked as the main window and steals keystrokes. Pick the game window by PID with the largest visible client rect, check it is 1920x1080, and keep it foreground for all synthetic console input. The default log is `Saved/Packaged/LoadCheck/Windows/Vice_Versa/Saved/Logs/Vice_Versa.log` (not beside the exe). `Fly` then `BugItGo X Y Z Pitch Yaw 0` holds ground poses; `CsvProfile Frames=180` creates the CSV as soon as capture starts, so wait until it is >1 KB and unlocked (`FileShare.None`) before moving it. CsvProfiler data rows can have one extra trailing field when EVENTS has text; use the header columns from the left. Packaged Development at 1920x1080 (VSync off, four ground-level poses) measured 4.38-5.29 ms mean frame / 4.06-5.01 ms GPU and 1827-1833 MiB (1.78-1.79 GiB) dedicated VRAM; details in `Saved/TampaBay/out/packaged_perf_measurements.json`.
- **Shipping package and perf capture (2026-12-15):** `tools/package.ps1 -ClientConfig Shipping` built `Saved/Packaged/LoadCheck` (`Saved/Logs/package-20261215-173843.log`, BUILD SUCCESSFUL, 0 errors, 5 warnings; exe `Vice_Versa-Win64-Shipping.exe` 169,385,472 bytes; `Vice_Versa-Windows.ucas` 443,107,088 bytes). The old Development archive is preserved at `Saved/Packaged/LoadCheck-Development`. Shipping compiles out console/stat/CsvProfile (`ALLOW_CONSOLE_IN_SHIPPING=0`, `CSV_PROFILER_ENABLE_IN_SHIPPING=0`), so normal Shipping stays standard without debug overhead. A dormant hook in `Source/Vice_Versa/ViceVersaPerfCapture.cpp` (called from `ViceVersaGameMode.cpp` `BeginPlay`) runs only with `-VVPerfCapture=<dir>`: it sets `r.VSync=0`, `t.MaxFPS=0`, time 12.0, `bAnimate=false`, teleports through the four ground poses, writes ready markers, holds 4 s, warms 1 s, records 600 wall-clock tick intervals per pose, writes `shipping_perf_raw.txt` and `done.txt`, then exits. Shipping writes user settings to `%LOCALAPPDATA%\Vice_Versa\Saved\Config\Windows\GameUserSettings.ini` and writes no game log. Raw cvars confirm `r.ScreenPercentage=100`, TSR (`r.AntiAliasingMethod=4`), DLSS/FSR off, Lumen HWRT on, DynamicRes off, VSync 0, MaxFPS 0, `sg.*Quality=3`, Substrate on.
- **Shipping measurement driver and quiet result (2026-12-15 18:13):** `Saved/TampaBay/out/shipping_perf.ps1` launches the Shipping exe at 1920x1080, waits for pose markers, saves clean screenshots, samples dedicated/whole GPU counters and per-process GPU Engine use, and writes each run into its own dated subfolder under the output folder (`<OutDir>/<yyyyMMdd-HHmmss>`); it does not delete the output folder. Earlier evidence keeps its old folders (`Saved/TampaBay/out/shipping_quiet/` for the primary quiet run; `Saved/TampaBay/out/shipping/` keeps the earlier loaded run plus new dated subfolders). `python Saved/TampaBay/out/analyze_shipping.py <run_dir>` accepts a run folder and writes `shipping_analysis.json` and `SHIP_*_small.jpg` previews into that folder; with no argument it still rebuilds `Saved/TampaBay/out/shipping_perf_measurements.json` with previews `Saved/TampaBay/out/SHIP_*_small.jpg`. The old Development package can be rechecked with `Saved/TampaBay/out/packaged_perf.ps1 -Exe <LoadCheck-Development exe> -OutDir <dir>` (`Saved/TampaBay/out/dev_recheck_quiet/` is the quiet recheck; `Saved/TampaBay/out/dev_recheck_pair/` keeps the loaded recheck). In the quiet Shipping run (18:13:02-18:13:54, Stremio video playback stopped), the four ground poses measured 3.68-4.27 ms mean frame (234.0-271.7 fps), p95 4.03-4.70 ms, p99 4.84-5.36 ms, max 16.41-18.05 ms; 3 of 2360 frames (0.13%) were over 16.67 ms. Game process dedicated VRAM was 1407.4-1438.7 MiB (1.40 GiB peak), whole GPU 7029-7061 MiB used / 957-989 MiB free of 8192 MiB with other apps open, GPU 87-99% util, 1950-1965 MHz, 64-73 C, 252.3-262.6 W (270 W limit). The quiet Development recheck immediately after measured 4.22-5.07 ms mean frame (GPU 3.96-4.79 ms), so Shipping is 12.7-15.7% faster; dedicated VRAM was 1407.4-1438.7 MiB vs 1441.1-1449.6 MiB in the Windows process counter (Development CSV local GPU memory ~1.82 GB). Normal Shipping boot without `-VVPerfCapture` stayed alive and responsive 12 s with a 1920x1080 client (`Saved/TampaBay/out/shipping_normal_boot_check.json`); desktop idle snapshot is `Saved/TampaBay/out/desktop_gpu_snapshot.json`.
- **Gotcha: shared GPU contention (2026-12-15 17:40-18:03):** Stremio (`stremio-shell-ng`, PID 22848) playing video on the same 8 GB GPU broke timing for both builds. Loaded Shipping runs measured 18.52-19.20 ms mean frame (52.1-54.0 fps, p95 23.41-23.97 ms), dedicated 1341.6-1341.9 MiB, while Stremio took 49-52% 3D + 35-38% video decode and the game got 35.7-38.1% 3D; a loaded four-pose Development recheck measured 41.70-42.71 ms while Stremio took 5-6% 3D + 49-61% decode. Whole-GPU used across loaded runs was 7261-7334 MiB of 8192 (free 684-757 MiB), and game dedicated VRAM fell to 1220-1385 MiB vs 1441-1449 MiB in the quiet run. The GPU was not thermal/power throttled (1935-1980 MHz, 59-84 C, 115-263 W vs 270 W limit). In the quiet state Stremio was open but idle and held 3207.5 MiB dedicated (Editor 1371.6, DWM 940.0, Discord 908.0); desktop idle was 5743 MiB used / 2275 MiB free. Check per-process `\GPU Engine(*)\Utilization Percentage` and `\GPU Process Memory(*)\Dedicated Usage` before blaming a build; do not close user apps, and rerun only after background video playback stops. Loaded runs are stored in `Saved/TampaBay/out/shipping/` and `Saved/TampaBay/out/dev_recheck_pair/`; report details and limitations are in `Saved/TampaBay/out/shipping_perf_measurements.json`.
- **Airport PIE sessions (2026-12-15).** A Live Coding patch crashed in BeginPlay while pruning old player data. Release the pawn entries in RetailSessions and PaperWheels during EndPlay so the next session never has to destroy stale containers.
- **Tampa HISM indices (2026-12-15).** The edge trim left some live building indices in a different order from Saved/TampaBay/out/instances. Match the live transform before writing. Use the airport datum only for VVA geometry. Downtown terrain is at the original sea-level datum. Simplify Overture lines after projecting geographic coordinates to metres.

## South Florida extension (2026-12-16)

- Region: lat 25.10-27.69, lon -82.90 to -79.90. 225 cells (15 x 15, 20 km each). Terrain and static mesh assets are under `/Game/ViceVersa/SouthFL/`. `L_ViceVersa` stays the main map and keeps the Tampa Bay content.
- **Merged into L_ViceVersa (2026-12-16):** all 225 cells are now actors in the persistent `L_ViceVersa` level, so the editor and the game show all of Florida in one map. `Content/ViceVersa/Maps/L_ViceVersa.umap` is 694,508,951 bytes (695 MB), 7,143 actors (5,290 `SF_*` actors, 2,777,475 SouthFL instances; 4,901,480 instances in total with the Tampa Bay content), 0 bad layers, one level only. Editor load from disk takes about 14 s. The old chunk maps under `/Game/ViceVersa/Maps/SouthFL/SF_XX_YY` stay on disk as a backup only: nothing loads or cooks them now. Merge tooling: `tools/southfl/merge_lib.py` (adds one chunk map to the open world, duplicates its actors into `L_ViceVersa`, removes the sublevel) and `tools/southfl/merge_runner.py` (drives the local MCP endpoint in batches and saves); `Saved/SouthFL/out/mcp_run.py` and `mcp_tool.py` call the local MCP endpoint with a long timeout. Do not capture the editor viewport from very high altitude (160 km straight down): it deadlocked the editor game thread on 2026-12-16; 40-60 km captures return in about 0.15 s.
- Data: `tools/southfl/build_data.py` reads Overture release 2026-11-18.0 and writes `Saved/SouthFL/out/` (manifest, chunks, meshes, instances, QA map). `Saved/SouthFL/refs/` holds the Google/USGS/MIA reference images (not packaged). The Florida Keys beyond Miami are removed by a mainland-connected flood fill, not a rectangle.
- Chunk build: `tools/southfl/editor_apply.py` runs in the editor for small batches; `tools/southfl/cmdlet_apply.py` runs the same code in `UnrealEditor-Cmd.exe -run=pythonscript` for bulk builds. Do not call `LevelEditorSubsystem.new_level` from a Slate post-tick callback: it crashed the editor on 2026-12-16. The commandlet uses `EditorLoadingAndSavingUtils.new_blank_map(False)` / `load_map` / `save_map`.
- Do not put `.json` files in `Content/`. The editor auto-imports new JSON files as DataTables and opens a modal "DataTable Options" dialog that blocks MCP. Keep JSON in `Saved/SouthFL/out/`; only `ATTRIBUTION.md` stays in `Content/ViceVersa/SouthFL/Data/`.
- Streaming (retired 2026-12-16): the 3 x 3 ring loader (`UpdateChunks`/`LoadChunk`/`UnloadChunk`, the `LoadedChunks` map, the chunk-hold members and the level-streaming includes) was removed from `AViceVersaDayNightCycle` on 2026-12-16; `Tick` only calls `UpdateSkyFollow`. PIE after the merge: 7,163 actors in the PIE world (7,143 + 20 PIE extras), 5,290 `SF_*` actors, no duplicates, no chunk load log lines, frame timing at Tampa 10.13 ms game thread / 4.85 ms GPU (98.7 FPS, game-thread bound in PIE) and at MIA 10.05 ms game thread (FPS not read). The sky, stars, clouds, rain, bolts, flares and sun rays attach to the cycle root and follow the player; `PlaceSun` uses relative location.
- Sky follow (fixed 2026-12-16): two sky spheres exist in `L_ViceVersa` with `M_PaperSky`. `VV_Sky` (19.75 km, tag `ViceVersaStep1`) is hidden; the visible sky is `TB_Sky` (75 km radius, scale 150000, tags `TampaBay`/`TB_Sky`/`ViceVersaSky`). PIE and packaged worlds rename level actors (the sky dome became `StaticMeshActor_0`), so the old `GetFName() == "VV_Sky"` check never matched. `UpdateSkyFollow` matches only `ActorHasTag("ViceVersaSky")` (name fallback removed), and only `TB_Sky` carries that tag. Attaching only `VV_Sky` changed nothing because it is hidden: far SouthFL poses (beyond 75 km from origin) saw `TB_Sky` from outside as a small sky dome on a black void. With `TB_Sky` attached, PIE at Okeechobee (night sky, stars), Miami Beach (day sky, clouds) and a 220 m view over Miami showed the full sky. The day-night root has scale 145; `KeepWorldTransform` keeps the sky world scale 150000. **Editor view (2026-12-16):** `TB_Sky` is saved at (0, 0, -30,000,000) cm in `L_ViceVersa`, far below the map, so it no longer hides the merged world from above in the editor (at the origin it showed as a tan ball over Tampa from outside 75 km). `UpdateSkyFollow` sets the sky dome's relative location to zero after attaching, so in PIE and the packaged game it sits on the player again (PIE: sky at (586, -2885, 0) at Tampa and (-1144790, 32626440, 0) at MIA, scale 150000). In the editor the view beyond the 500 km ocean plane is black. `AViceVersaDayNightCycle::OnConstruction` (editor world only, `#if WITH_EDITOR`) sets `bHiddenEd = true` on the `ViceVersaSky` actor: the editor applies it on map load (`is_hidden_ed()` and `is_temporarily_hidden_in_editor()` become true after reload), so the parked dome is not drawn in editor views and the yellow "skydome does not cover that part of the screen" warning is gone. PIE and the game ignore `bHiddenEd` (PIE at the start showed the sunset sky with clouds after the flag was saved). `tools/southfl/seamless_level.py` sets the tags and the ocean plane and is safe to rerun. The perf capture hook also pins the pawn to each pose while `-VVPerfCapture` is active (otherwise a pose placed over water, e.g. Everglades, falls).
- Seamless world: South Florida is one continuous 300 km x 300 km grid (15 x 15 cells of 20 km), all in `L_ViceVersa`; the ground cells share exact borders. `VV_OceanFar` in `L_ViceVersa` is a 500 km x 500 km `MI_FL_ocean` cube top at z=-110 centered on the grid (around world (-4865173, 20394580)), below every South Florida water layer (shoal -30, banks -48, straits -68, deep -100), below the Tampa Bay lagoon/reef layer tops (-96 and -106), and covering the older `KL_Ocean` block (top -120, same `MI_FL_ocean` material, so no visible change); NoCollision, no shadow. It keeps sea visible to the sky horizon beyond the grid. PIE: 60 m above Miami Beach showed layered water to the horizon under the full sky; 220 m above downtown Miami looking inland showed city to the horizon with no visible ring edge. The perf capture never goes above 10.9 m, so heights above 220 m are untested.
- Perf poses: `everglades` sits in open marsh east of the Shark Valley tower at (-4871595, 29460716, 90) and `mia` sits in the terminal courtyard at (-1144790, 32626440, 90) facing yaw 45; `keybiscayne` is at (-1187110, 34148380, 90), clear of the lighthouse. The old spots were inside the tower, the MIA travel desk and the lighthouse.
- SouthFL Shipping perf (17 poses, 1920x1080, 600 frames each, all at exact requested coordinates, errors [], exit 0): quiet-GPU run 3 (`Saved/SouthFL/out/shipping/20261216-054549/`, package 05:44, 3,179 packages, 0 errors): 0 of 10,200 frames over 16.67 ms, mean 4.97-7.37 ms (135.8-201.3 FPS), p99 max 9.66 ms, max 10.72 ms; dedicated VRAM 2,259-2,276 MiB through everglades, 2,710 MiB at ftlauderdale, 3,156-3,159 MiB at mia/miami/miamibeach/keybiscayne. Final-build run 4 (`Saved/SouthFL/out/shipping/20261216-060015/`, package log `package-20261216-055850.log`, compiles `ViceVersaDayNightCycle.cpp`, 3,179 packages, 0 errors, ucas 1,053,009,984 bytes, all 17 previews show full sky): ran while Chrome held about 30% of the GPU (3D engine), so mean 7.99-11.81 ms (84.7-125.1 FPS), p99 max 15.88 ms, 26 of 10,200 frames over 16.67 ms, max 28.21 ms; dedicated VRAM 2,256-2,281 MiB through everglades, 2,710-2,721 MiB at ftlauderdale/miami/miamibeach/keybiscayne, 2,294 MiB at mia. The ~440 MiB mia jump from run 3 did not recur in run 4, so it was not the ocean plane or the new MIA view; treat it as background GPU memory from other apps.
- Terrain collision: Unreal complex collision is one-sided, so ground triangles must be wound up (`write_mesh` in `build_data.py` now does this; `write_collision_mesh` bridge quads were already up). All BlockAll SouthFL terrain meshes use `CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE`; `make_mesh` in `editor_apply.py` sets it and `enable_collision` for new assets. The 1,298 existing BlockAll assets were repaired in place on 2026-12-16 with `tools/southfl/fix_collision_live.py` (rebuild ground mesh from JSON with reversed triangle order, set the trace flag; progress in `Saved/SouthFL/out/collision_fix_done.txt`). Water meshes stay `NoCollision`.
- Travel: `SF_Travel_TPA` sits 300 cm behind `VVA_MainBoard`; `SF_Travel_MIA` sits on the solid ground east of the airport lake at world (-1059147.1, 32708967.8, 50). Both use `VV_Staff` + `VV_Travel`; TPA choices are MIA, EastBoard, WestBoard; MIA choices are TPA x3.
- Perf poses in `ViceVersaPerfCapture.cpp`: tampa, seam, sarasota, fortmyers, naples, alligator, okeechobee, everglades, ftlauderdale, mia, miami, miamibeach, keybiscayne.
- `Config/DefaultGame.ini` had `/Game/ViceVersa/Maps/SouthFL` in `DirectoriesToAlwaysCook`; it was removed on 2026-12-16 with user approval (the chunk maps are backup only, so the file matches HEAD again). That setting only adds `.uasset` files: a Shipping cook with just `-map=L_ViceVersa` cooked 1,081 packages and none of the 225 chunk maps. While the chunks were streamed, `tools/package.ps1` appended `-MapsToCook=SF_00_00+...+SF_14_14` (3,179 packages). After the merge (2026-12-16) `tools/package.ps1` no longer passes `-MapsToCook`: the cook needs only `-map=L_ViceVersa`, because all South Florida actors are in that map and the chunk maps are backup only. The default map is unchanged.
- SouthFL Shipping package (2026-12-16 05:02 UTC): `Saved/Packaged/LoadCheck` (1.7 GB, `Vice_Versa-Windows.ucas` 1,052,997,696 bytes, `package-20261216-050244.log`, BUILD SUCCESSFUL, 0 cook errors). The previous Tampa-only Shipping archive is kept at `Saved/Packaged/LoadCheck-20261215-Shipping`.
- Merged-map Shipping package (2026-12-16): first build 12:01 UTC (UAT output in `Saved/SouthFL/out/package_southfl_console.log`); final rebuild 12:40 UTC after the dead-code removal, log `Saved/Logs/package-20261216-074024.log`: BUILD SUCCESSFUL, 0 errors, compiled `ViceVersaDayNightCycle.cpp`, cooked 2,954 packages (down from 3,179 with the 225 chunk maps), `Vice_Versa-Windows.ucas` 1,052,033,968 bytes, exe `Vice_Versa-Win64-Shipping.exe` 169,433,088 bytes in `Saved/Packaged/LoadCheck`. Launch check of the rebuilt exe (`-VVPerfCapture`, 30 frames per pose) reached the airport pose marker. The perf run `20261216-072551` was measured on the 12:01 exe; the only source changes after it are the editor-only `OnConstruction` hide and the removal of unused chunk-loader code, so the Shipping code path is the same.
- Merged-map Shipping perf: `Saved/SouthFL/out/shipping/20261216-072551/` (editor CLOSED, quiet GPU; 17 poses, 600 frames each, all at the exact requested coordinates, errors [], exit 0): 0 of 10,200 frames over 16.67 ms; mean 5.21-7.87 ms (127.1-191.9 FPS; airport 7.87 ms, city1 5.36 ms, tampa 6.48 ms, everglades 6.66 ms, okeechobee 5.21 ms, mia 5.97 ms, miamibeach 5.43 ms); p99 max 11.31 ms; max 11.66 ms; dedicated VRAM 4,429-4,432 MB (constant, the whole state is loaded), total used 4,834-4,845 MiB, free 3,173-3,184 MiB. All 17 previews (`previews/SF_<pose>.jpg`) show the sky. The same exe run while the editor had the merged map open (`Saved/SouthFL/out/shipping/20261216-070255/`) measured 41.7-68.6 ms (14.6-24.0 FPS), 590 of 600 frames over 16.67 ms per pose, p99 up to 132 ms, GPU 100% util at 87-100 W, clock 1965 MHz (no throttle): the editor held ~3.7 GB dedicated with the merged map, so editor plus game (~4.43 GB) exceed the 8 GB card. The spill itself was not measured directly: it is inferred because the game's dedicated VRAM was capped at 3,034 MB with the editor on a small map (editor ~2 GB, 2.3 GB free) and the game was still slow (87 W), while with the editor closed the same exe took 4,431 MB dedicated and ran fast (227-239 W). The streamed build needed 2,260-3,160 MB dedicated, so the merged map costs about 1.3-2.2 GB more VRAM: close the editor before measuring, and expect tighter VRAM on 8 GB cards when the editor is open.
- SouthFL perf capture: `Saved/SouthFL/out/shipping_perf_southfl.ps1` drives the Shipping exe through all 17 poses (same logic as the Tampa driver: per-pose clean screenshot, 3 GPU samples, `shipping_run.json`); `Saved/SouthFL/out/analyze_southfl.py [run_dir]` writes `shipping_analysis.json` and 960 px previews in `previews/SF_<pose>.jpg`.
- Editor restart: the editor crashed during the async chunk build; the user approved a restart with `tools/editor-restart-guard.ps1 -UserApproved` on 2026-12-16. A second restart on 2026-12-16 (12:55 UTC, PID 20928) recovered the editor after the 160 km editor capture deadlocked it; the map was already saved. The editor was then quit cleanly (`unreal.SystemLibrary.quit_editor()`) for the quiet Shipping capture and reopened on `L_ViceVersa` at 12:30 UTC (PID 26432), then restarted once more at 12:39 UTC (PID 26180) for the header change that removed the dead chunk-loader members. Run the guard from Git Bash with `MSYS_NO_PATHCONV=1`, or `-Map /Game/...` becomes a Windows path and the launcher refuses it. The guard launcher clears `Saved/Logs` (15 files on 2026-12-16 19:53 local) before it starts the editor, so copy a log you want to keep; the slim rebuild UAT output is kept in `Saved/SouthFL/out/package_slim_console.log`.
- **Terrain mesh slimming (2026-12-16, VRAM fix):** the 1,767 SouthFL terrain meshes were flat 100 m quads (36,000,000 verts, 18,000,000 tris; one material and one z per mesh; UV = world cm x 0.0001). `tools/southfl/slim_meshes.py` merges same-material, same-z quads into greedy rectangles (identical surface, material and UVs, up winding) and writes `Saved/SouthFL/out/meshes_slim/` (`summary.json`: 3,595,076 verts, 1,797,538 tris, 10x fewer; the 116 `_collision` meshes are skipped and are not used in the map). `tools/southfl/rebuild_slim_cmdlet.py` rebuilds each `/Game/ViceVersa/SouthFL/<name>` asset in place from the slim JSON with `UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script=... -unattended -nopause -nosplash -stdout -abslog=...` (1,767 meshes in 132 s, 0 fails; `Saved/SouthFL/out/mesh_slim_done.txt` resumes a rerun; `SF_SLIM_DIR=meshes` restores the originals from `Saved/SouthFL/out/meshes/` with its own done list `mesh_slim_done_meshes.txt`). **Run it only with the editor closed:** the open editor keeps the `.uasset` files open, so the save retries `LogFileManager: Warning: MoveFile was unable to move ... (Error Code 32)` every 0.5 s for ever (stopped 2026-12-16 21:52 UTC). The map was not edited: it references the same asset names. `Content/ViceVersa/SouthFL` shrank from 285 MB to 84 MB.
- **Slim-mesh VRAM and speed (2026-12-17 00:47-01:25 UTC, Shipping rebuilt):** 2,954 packages cooked, 0 errors, 5 warnings (`Saved/SouthFL/out/package_slim_console.log`), `Vice_Versa-Windows.ucas` 773,092,272 bytes (was 1,052,033,968), exe unchanged at 169,433,088 bytes. The analyzer drops the first 10 frames of each pose, so a pose scores 590 frames and a run 10,030. Dedicated VRAM: quiet Shipping game 3,828-3,835 MB (was 4,429-4,432 MB); editor with `L_ViceVersa` loaded 3,529 MB just after load (PID 10348, 00:55 UTC; was 4,058-4,157 MB for PID 18508 at 21:44-21:52 UTC before the rebuild), 3,757-3,839 MB while it had rendered recently, 4,183 MB at 20:12:21 local right after it came back to the front. Quiet run `Saved/SouthFL/out/shipping/20261216-194921/` (editor closed): 0 of 10,030 frames over 16.67 ms, mean 5.83-8.27 ms (120.9-171.4 FPS), p99 max 10.58 ms, max 11.15 ms, total used 4,931-5,067 MiB. Editor-open runs (editor PID 10348, same rebuilt exe): `20261216-200103/` was fast: mean 7.18-11.76 ms (85.0-139.2 FPS), 76 of 10,030 frames over 16.67 ms (airport 37 at startup, seam 35, okeechobee 2, miami 2), game dedicated 3,529-3,691 MB, total used 7,486-7,792 MiB, free 226-532 MiB. `20261216-195516/` (first launch right after the editor loaded the fresh meshes): airport 39.35 ms with all 590 scored frames over 16.67 ms (first raw frames 64-131 ms), city1 13.39 ms with 151, then 6.95-9.26 ms. `20261216-201220/` was slow in every pose: 45.33-76.17 ms (13.1-22.1 FPS), 10,029 of 10,030 frames over 16.67 ms, while the editor held 3,757-3,839 MB (`Saved/SouthFL/out/open_run3_gpu_samples.txt`, 5 s samples of `Saved/SouthFL/out/gpu_split.ps1`: game held at 3,106-3,358 MB, total used 7,719-7,828 MiB, free 190-299 MiB, Chrome at 18% 3D + 7% video decode). So with the editor open the result varies by run: fast when the game got 3,529-3,691 MB, slow when the game was held at 3,106-3,358 MB while the editor kept 3,757+ MB (the editor was not sampled during the fast run; its level right after load and before the second run was 3,529 MB). Total demand with the editor open is still within about 0.2-0.4 GB of the 8 GB card. The 2,777,475 instances placed by the `BP_KL_Layer` ISM components were not touched and are the next block to look at. Before slimming the editor-open run `20261216-070255/` measured 41.7-68.6 ms with all 590 scored frames slow in every pose (10,030 of 10,030). The editor stayed responsive during the open runs (`gameThreadStallSeconds` 0.06-0.23 s).
- **Gotcha: the editor freezes when another GPU-heavy app runs (2026-12-16 21:17-22:08 UTC):** a Path of Exile 2 session (7.4-7.8 GB RAM, 68-95% GPU, 7.5 GB VRAM used) starved the Vulkan editor: game thread stall rose to about 580 s, MCP accepted TCP but never answered, and the old editor did not recover after the game exited. `Saved/SouthFL/out/wins.ps1`, `thread_probe.ps1`, `msg_probe.ps1`, `shot_window.ps1` and `gpu_split.ps1` are the probes written then. After the user closed both, the guard restart gave a responsive editor (PID 10348, 00:53 UTC). Do not restart the editor while a game holds the GPU: check `nvidia-smi` and the process list first.

## Florida state extension (2026-12-17)

- **Whole state grid:** local x -520000..260000, y -412200..347800 = 39 x 38 chunks of 20 km (100 m cells, same lattice, style and materials as SouthFL), lat 24.26-31.12, lon -87.82 to -79.89. State chunks skip the SouthFL grid (state ix 24..38, iy 4..18) and the hand-built Tampa Bay / airport rectangle (local x -36000..37000, y -32200..20000), so the airport map is never rebuilt. `AViceVersaChunkStreamer` streams the state chunks at runtime; the hand map, the airport and the SouthFL grid stay merged in `L_ViceVersa`.
- **Data build:** `tools/florida/build_state_data.py` (Overture 2026-11-18.0, same pipeline as `tools/southfl/build_data.py`) writes `Saved/FloridaState/out/` in 710 s: 1,261 chunks, 8,656,112 instances (1,884,202 buildings, 748,771 road segments, 2,038,489 trees, 15,645 palms, 179,181 fields, 50 landmark instances), 5,465 terrain/water meshes (100,785,590 tris), 9,537 ISM layers, 133 labels, `qa_map.png`, `qa_metrics.json`; JSON 7.2 GB. Only `Content/ViceVersa/FloridaState/Data/ATTRIBUTION.md` sits in Content (no JSON under Content).
- **Keys:** the SouthFL build had removed the Keys, so its water-only chunks SF_11_00..SF_14_01 (state ix 35..38, iy 4..5) were rebuilt as normal state chunks FL_35_04..FL_38_05 (`tools/florida/rename_patch_chunks.py` renamed the patch output). The 61 old merged SF_11_00..SF_14_01 actors were destroyed in `L_ViceVersa` (`Saved/FloridaState/out/remove_old_sf_keys_actors.py`); the old SF_1x_0x maps and meshes stay on disk, unused.
- **Chunk maps:** `/Game/ViceVersa/Maps/FloridaState/FL_XX_YY` (1,261 maps, 1.25 GB) and `/Game/ViceVersa/FloridaState/SM_FL_*` (1.4 GB), built by `tools/florida/build_chunk_maps.py` -> `UnrealEditor-Cmd -run=pythonscript -script=tools/florida/cmdlet_apply_state.py` (based on `tools/florida/editor_apply_state.py`), batches of 120 with the editor open, resume from `Saved/FloridaState/out/editor_apply_summary.json`. **Commandlet gotcha:** the first build into new maps (spawning `BP_KL_Layer` actors in the commandlet) saved the actors but lost every ISM instance (1,261 maps of 10-160 KB; FL_31_23 had 0 of 281,296 instances in PIE). A second commandlet pass over the existing maps (`ensure_actor` reuses the loaded actors, the same fix as SouthFL) persists the instances: 3.5 min, `FL_31_23.umap` 38.5 MB, 36/36 layers with instances. Pass 1 evidence: `build_chunk_maps_firstpass.log`, `editor_apply_summary_firstpass.json`.
- **Streaming actor:** `Source/Vice_Versa/ViceVersaChunkStreamer.h/.cpp` (`AViceVersaChunkStreamer`, native class; new files need the guard restart). In `L_ViceVersa` as `FloridaChunkStreamer` (folder `FloridaState/Streaming`, tags `FloridaState`, `FL_Streamer`; placed by `Saved/FloridaState/out/place_streamer.py`): `ChunkFolder=/Game/ViceVersa/Maps/FloridaState/`, `ChunkNames` = the 1,261 names, `GridOrigin=(-520000,-412200)`, `ChunkSize=20000`, `LoadRadius=1` (3 x 3), `UnloadRadius=2`, `LoadInterval=0.25`. World->local: `u=(X/100-2401.38)/0.70710678`, `v=(Y/100+2670.8)/0.70710678`, `x=(u+v)/2`, `y=(u-v)/2`. Loads with `ULevelStreamingDynamic::LoadLevelInstance(World, ChunkFolder+Name, Zero, Zero, bOk, Name)`; unloads with `SetShouldBeLoaded(false)`, `SetShouldBeVisible(false)`, `SetIsRequestingUnloadAndRemoval(true)`. Log prefix `FloridaChunks:` in `Saved/Logs/Vice_Versa.log` (PIE). Chunk names are 8 chars (`FL_25_21`): the first unload parser required `Len() >= 9` and never unloaded (fixed by Live Coding 2026-12-17 03:04 UTC).
- **PIE check (2026-12-17 03:05-03:25 UTC, editor PID 10120):** spawn at Tampa loads the 5 partial chunks around the airport map (FL_25_21, FL_26_21, FL_27_19..21; 222 actors); Orlando chunk FL_31_23 loads a 3 x 3 ring (9 chunks, 466 actors, 36 ISM layers, 281,296 instances) with streets, buildings, sidewalks and lanes (`Saved/FloridaState/out/pie_orlando_small.jpg`, `pie_orlando_air_small.jpg`); teleport to Key Largo unloads the 9 Orlando chunks and loads FL_35_03..FL_37_05 including the rebuilt Keys chunks (`pie_keylargo_small.jpg`, `pie_keylargo_air_small.jpg`). The PIE picture is the `Vice_Versa Preview [NetMode: Standalone 0]` window: capture it with `Saved/FloridaState/out/shot_pie.ps1` (the main editor window only shows the editor camera). Scripts: `pie_teleport_fl.py` reads `pie_target.json` (world cm, yaw, pitch), `pie_streamer_state.py` prints loaded chunk count, `check_pie_chunks.py` sums ISM instances.
- **VV_OceanFar:** moved to the state centre local (-130000, -32200) = world cm (-11229134, -7182584, -111) and scaled 500 km -> 1,200 km (1200000, 1200000, 0.02) so the ocean plane covers the whole state (it was black void north of about lat 28.5).
- **Shipping cook with streamed chunks:** `DirectoriesToAlwaysCook` does not cook `.umap` maps (adding `/Game/ViceVersa/Maps/FloridaState` there cooked 2,920 packages, ucas 772,255,328 bytes, no FL maps; reverted, `Config/DefaultGame.ini` matches HEAD again). `tools/package.ps1` now reads `Saved/FloridaState/out/manifest.json` and passes `-MapsToCook=FL_00_00+...` (short names, 12.6 KB; full paths would exceed the Windows command line limit; the cook resolves them). Package 2026-12-17 03:23 UTC (`Saved/FloridaState/out/package_state_console2.log`, `Saved/Logs/package-20261216-222325.log`): BUILD SUCCESSFUL, 0 errors, 5 warnings, 9,646 packages cooked (was 2,920), `Vice_Versa-Windows.ucas` 2,692,504,880 bytes, exe 169,442,816 bytes. The first pack after the C++ add (`package_state_console.log`) compiled `ViceVersaChunkStreamer.cpp`.
- **Shipping check 2026-12-17 03:28 UTC (editor open, PID 10120):** `Saved/SouthFL/out/shipping/20261216-222811/` reached poses airport, city1, city2, city3, tampa (gpu 3,231-3,546 MB, total 7,595-7,838 MiB used, 180-423 MiB free) before I stopped it to free the GPU; `airport_clean.png` shows the airport intact (`Saved/FloridaState/out/ship_airport_clean_small.jpg`), `city1-3_clean.png` the hand-map streets (`ship_city1_clean_small.jpg`). No complete perf run on the state package: with the editor open the game is squeezed (87 s per pose instead of ~10 s), so run the perf driver with the editor closed for numbers.
- **State Shipping perf capture with the editor CLOSED (2026-12-17 03:46-03:54 UTC):** the perf hook `Source/Vice_Versa/ViceVersaPerfCapture.cpp` now has an 18th pose `orlando` at world cm (12651983.0, 3393612.0, 120.0), pitch 0, yaw 45, inside streamed chunk FL_31_23 (5th pose, after city3); `Saved/SouthFL/out/shipping_perf_southfl.ps1` default `-PoseNames` has 19 names (the 19th pose `overview`, added 2026-12-17, is 800 km straight down over the state grid centre). Package 2026-12-17 03:42 UTC (`Saved/FloridaState/out/package_state_console3.log`, log kept in `Saved/FloridaState/out/logs_before_reopen/package-20261216-224245.log` because the guard launcher clears `Saved/Logs`): compiled `ViceVersaPerfCapture.cpp`, linked the Shipping exe, 9,646 packages, 0 errors, 5 warnings. `tools/package.ps1` now prints a loud `Write-Warning` when `Saved/FloridaState/out/manifest.json` is missing (cooks without the state chunks). To get the editor-closed numbers the editor was saved (`save_dirty_packages`, nothing dirty), quit cleanly with `unreal.SystemLibrary.quit_editor()` (`Saved/FloridaState/out/quit_editor.py`), and reopened with the guard `-SkipBuild -Map /Game/ViceVersa/Maps/L_ViceVersa`. Quiet GPU: 469 MiB used at start. Run 1 `Saved/SouthFL/out/shipping/20261216-224620/` (18 poses, 600 frames each, 10,620 frames, 0 over 16.67 ms, errors [], exit 0): mean 5.29-7.62 ms (131.2-189.1 FPS); **orlando mean 6.03 ms (165.9 FPS), p95 6.31, p99 6.43, max 6.63 ms, 0 slow frames**; dedicated VRAM 4,134.7 (airport) - 4,135.4 (city1-3), 4,193.6 at orlando, 4,139.4-4,139.7 at tampa/seam, 3,829.7-3,848.8 in the SouthFL grid poses; total used 4,301-4,671 MiB, free 3,347-3,717 MiB; GPU 1950 MHz, 226-258 W, 99%. `orlando_clean.png` shows the streamed chunk rendered in Shipping (road with lanes, sidewalks, buildings: `Saved/FloridaState/out/ship_orlando_small.jpg`). Run 2 `Saved/SouthFL/out/shipping/20261216-225045/` (same 18 poses, 0 slow frames, orlando 6.09 ms mean, max 7.12) was sampled every second by `Saved/FloridaState/out/gpu_sampler.ps1` -> `Saved/FloridaState/out/gpu_ring_samples.csv`: dedicated VRAM baseline 3,833.4-3,851.7 MB in the SouthFL grid, 4,207.7-4,210.3 MB with the hand-area partial chunks near Tampa, **4,268.5 MB steady at orlando (the 3 x 3 ring of 9 full state chunks costs 0.36-0.44 GB over the grid baseline across the two runs: 364 MB in run 1, 435 MB in run 2)**, 4,260.4 MB at tampa right after the teleport (hand-area ring, 5 partial chunks), then step drops at the next teleports: 3,899.8 (sarasota, 03:52:26), 3,851.6 (fortmyers), 3,837.5 (okeechobee), 3,833.5 (miami, 03:53:58) as the async level removal frees memory. Transients in the samples (never in scored frames): 5,376.3 MB and 71% GPU util at game startup (03:50:56), 4,399.2 MB and 68% util at the Orlando arrival, 4,635.9 MB at the Tampa arrival (teleport load/swap only). Run 2 reads 73-75 MB higher than run 1 at the airport/city/orlando poses, 121 MB higher at tampa/seam, 51 MB at sarasota and 4-6 MB at the remaining grid poses (same poses, same exe). In the editor the state chunks stream fine too; the editor was reopened on L_ViceVersa after the run (PID 8576, 03:55 UTC, 7,083 actors, health OK).
- **Border-crossing Shipping check (2026-12-17 04:10-04:36 UTC):** `ViceVersaPerfCapture.cpp` has a second mode, `-VVPerfCross=<dir>` (pose mode `-VVPerfCapture=` unchanged). It teleports once to local (120030.0, 55478.2) m = world cm (12650441.8, 4297421.5, 120.0), yaw 225, on the wide road at local y = 55478.2 in FL_32_23, 30 m east of the x = 120000 m border; waits 2.5 + 4 + 1 s; then walks west at 600 cm/s (Unreal's default character speed), 10 cm per frame through a per-frame `SetActorLocation` from the wall clock (MOVE_None, no teleport): 90 m in 15 s, crossing at walk t = 5.00 s, 60 m into FL_31_23. At the crossing the ring adds the dense column FL_30_23 (86,850 inst, 12.1 MB), FL_30_22 (44,933, 6.3 MB), FL_30_24 (50,841, 7.2 MB) = 182,624 instances, one per 0.25 s; FL_33_* stays until distance 3. Writes `crossing_raw.txt` (`[meta]` with `chunks=FL_32_23>FL_31_23`, `start_local`, `crossing_frame`, `crossing_walk_s`; then `idx,frame_ms,dist_cm` per frame), markers `cross_1_ready.txt`, `cross_2_ready.txt` (`ready_unix_ms` at the border), `cross_3_ready.txt` (3 s after), `done.txt`. Driver `Saved/FloridaState/out/shipping_cross.ps1` launches the exe with `-VVPerfCross=<runDir>` (runs in `Saved/FloridaState/out/crossing/<stamp>/`), samples the game's dedicated GPU memory + nvidia-smi about every 1.15 s (Get-Counter needs ~1 s per read; each sample is stamped after its reads) and saves `cross_before.png`, `cross_at_border.png` (~0.3 s after the marker), `cross_after.png`. `python Saved/FloridaState/out/analyze_cross.py <run_dir>` writes `cross_analysis.json` and `cross_plot.png` (chunk pair from meta `chunks`, or derived from `start_local` + `dir` for older files) and prints per-second frame stats and GPU windows (baseline -4..-1.2 s, crossing -0.5..+1 s, steady +1.5..+6 s). Results (Shipping, editor closed, quiet GPU, 1920x1080): east run (FL_31_23 -> FL_32_23, new column FL_33_* only 30,962 inst / 4.6 MB) `20261216-231242`: 2,750 frames, mean 5.46 ms, max 7.82 ms, 0 frames over 16.67 ms. Dense west runs: `20261216-231858` (2,619 frames, mean 5.73 ms, max 25.55 ms), `20261216-232418` (2,623, 5.72 ms, 26.26 ms), `20261216-233517` (2,649, 5.67 ms, 25.65 ms). All three dense runs show the same three frames after the crossing: 25.5-26.3 ms at +0.07 s, 14.6-15.7 ms at +0.31 s, 15.5-16.4 ms at +0.56 s; baseline 5.6 ms; 1 frame over 16.67 ms per run; in run 4 no other frame over 8 ms (runs 2-3 also had 8.5-9.9 ms stretches before the border that did not repeat in run 4). Dedicated VRAM (run 4): flat 3,999.8 MB before, 4,029.2 MB at +0.25 s, 4,032.0 MB at +1.56 s, steady 4,021.9 MB: the new column adds ~22 MB (peak +29 MB). GPU 98-99% (85% in the +0.25 s window), total 4,500-4,532 MiB used, 3,486-3,518 MiB free. Decision: worst frame 26 ms = one dropped frame at 60 FPS, no freeze, so `AViceVersaChunkStreamer` was not changed; a bigger ring or preloading would only move the same per-chunk add cost (judgement, not measured). Package for run 4: `Saved/Logs/package-20261216-233218.log`, 9,646 packages cooked, BUILD SUCCESSFUL, exe 169,451,520 bytes. Editor: PID 8576 wedged at 03:59 UTC (776 s stall) and was killed by the guard launcher, which then aborted before launching (`taskkill /F /IM UnrealEditor.exe /T` error on the dead child); the crossing runs used that quiet window; guard `-SkipBuild -Map /Game/ViceVersa/Maps/L_ViceVersa` reopened the editor (PID 14052, 04:25 UTC; closed cleanly with `quit_editor.py` for the run 4 package; reopened PID 13764, 04:36 UTC, L_ViceVersa, 7,083 actors, MCP OK, stall 0.05 s).

- **State overview layer (2026-12-17 04:49-05:30 UTC):** the editor viewport and high-altitude views showed only South Florida because state chunks stream only in the game world (`AViceVersaChunkStreamer::Tick` returns unless `World->IsGameWorld()`). Fix: `FloridaStateOverview` (StaticMeshActor, folder `FloridaState/Overview`, tags `FloridaState`, `FL_Overview`) in `L_ViceVersa`: `/Engine/BasicShapes/Plane` at world cm (-11229134, -7182584, -60), yaw 45, scale (780000, 760000, 1) = 780 km x 760 km, material `M_FL_StateOverview` (unlit, masked, two-sided; `T_Overview` -> `T_FL_StateOverview`, RGB x 2 to emissive, A to opacity mask; the x 2 multiply is tuned for the editor viewport: forest renders (19,87,39) vs texture (55,116,78), x 1 was too dark (9,43,19), x 4 was too bright and clipped light colours (39,173,78)), cast_shadow False, NoCollision, no indirect/distance-field lighting. Texture `/Game/ViceVersa/FloridaState/Overview/T_FL_StateOverview` (3900 x 3800, 200 m/px, sRGB, TC_DEFAULT) built by `tools/florida/build_overview_map.py` from all 1,261 chunk ground meshes (same palette as the QA map): alpha 255 on land, 0 on water and on the SouthFL grid and hand-built Tampa rect (cut-out, detailed content shows through). z=-60 sits between the ocean plane (z=-111) and terrain (z=-6); streamed chunks still load on top and unload back to the overview. **Scale gotcha:** `/Engine/BasicShapes` Plane and Cube are 1 m, so 780 km needs scale 780000 (the first 7800 gave a 7.8 km plane that looked invisible; a 100 m test cube was invisible too). PIE at 800 km over the state center (world (-11229134, -7182584, 80000000), pitch -89) shows the whole state (panhandle, peninsula, Lake Okeechobee, Keys) with the SouthFL cut-out (`Saved/FloridaState/out/overview/pie_overview_800.jpg`); PIE at Orlando ground level shows no bleed (`pie_orlando_ground.jpg`). An editor window PrintWindow capture (`Saved/FloridaState/out/shot_editor.ps1`, fresh editor PID 19656 after the x 2 tune, at the user's high camera) shows the whole state (`Saved/FloridaState/out/overview/editor_window.jpg`); the editor viewport does not redraw while the editor window is in the background, so a material edit needs a fresh window render (restart) before the capture changes. **Editor gotchas:** `vibeue.safe_load_level('/Game/ViceVersa/Maps/L_ViceVersa')` in the open editor wedged the game thread (stall 340 s, log stopped after `Creating Chaos Debug Draw Scene`); PIE teardown wedged once (stall 70+ s after `Destroying online subsystem`); both recovered with the guard restart. `ViewportService.capture_with_view` at 60 km over the state hung the editor once (PID 16824, right after the viewport restore); the 800 km call never ran because PIE teardown hung (PID 17120). Verify high views in PIE with `shot_pie.ps1` instead. The 7800 x 7600 texture failed to build (`Failed to allocate Device Memory` 256-512 MB on the 8 GB card with the editor open); 3900 x 3800 builds fine. **Shipping:** package 2026-12-17 05:33-05:36 UTC (`Saved/Logs/package-20261217-003339.log`, `Saved/FloridaState/out/package_overview2_console.log`): BUILD SUCCESSFUL, 0 errors, 9,648 packages cooked (9,658 total), exe 169,453,056 bytes (built with the 19th `overview` pose in `ViceVersaPerfCapture.cpp`), `Vice_Versa-Windows.ucas` 2,693,881,232 bytes. Shipping perf run `Saved/SouthFL/out/shipping/20261217-003632/` (19 poses, errors [], exit 0): the overview pose shows the whole state in the packaged game (`Saved/FloridaState/out/overview/ship_overview_clean.jpg`), dedicated GPU 3,870.8-3,877.8 MB, total used 4,343-4,350 MiB, free 3,668-3,675 MiB.
- **Upright state on the top edge of the map + one-colour overview (2026-12-17 06:10-06:45 UTC):** the state was rotated 45 degrees and stuck out of the ocean square, and the overview layer used the QA palette (forest 55,116,78) with sRGB + x2 while the detailed SouthFL/Tampa content uses the unlit paper MIs (forest Color 0.388,0.557,0.282 = 99,142,72), so the north was dark saturated green and the south olive. Fix: (1) rigid move of all state content: new = R(-45 deg) * old + D, D = (8153877.871, -4466762.713), new_yaw = old_yaw - 45; state grid metres -> world cm X = x*100 + 8134827, Y = -y*100 - 4825420 (north = -Y). `Saved/FloridaState/out/transform_world.py` moved 6,568 root actors in L_ViceVersa (5,233 SF_*, 619 VVA_*, 330 KL_*, 226 FL_*, 136 TB_*, 24 VV_ world content: VV_Outlet/Ped/Car/Power/Traffic/Ground/PlayerStart/LookTest/LookCamera/BeachHouse); skipped 516: VV_Rain 239, VV_Star 190, VV_Cloud 46, VV_Bolt 12, VV_Flare 6, VV_SunRay children 12, VVA_TramGlass children 4, VV_Sky, TB_Sky, VV_DayNightCycle, VV_PostProcess, VV_OceanFar, FloridaChunkStreamer, FloridaStateOverview. `FloridaStateOverview` now at (-4865173, -1605420, -60), yaw 0, scale (780000, 760000, 1). `VV_OceanFar` now at (-4865173, 20394580, -111), scale (1200000, 1200000, 0.02): 1,200 km square, x centred on the state, north edge Y = -39605420 = the state's flat north border (state top flush on the map's top edge, 440 km of sea below). (2) 1,261 chunk maps moved by `tools/florida/cmdlet_move_chunks.py` (UnrealEditor-Cmd -run=pythonscript, 104 s, 0 errors, resume list `Saved/FloridaState/out/chunks_moved.json`): every root actor loc = R*old + D, yaw - 45. (3) `ViceVersaChunkStreamer.cpp`: world->local is now LX = X/100 - 81348.27, LY = -48254.20 - Y/100 (constants ChunkWorldOriginX 81348.27, ChunkWorldOriginY -48254.20); editor rebuilt by the guard (PID 4064). (4) `ViceVersaPerfCapture.cpp`: all 19 poses transformed (yaw - 45; `overview` at (-4865173, -1605420, 80000000), pitch -89, yaw 270 = north up); cross mode start (20137827, -10373240, 120), dir (-1, 0, 0), yaw 180. (5) Overview restyle: `tools/florida/build_overview_map.py` palette = the ground MI `Color` values (GROUND_MI: forest 99,142,72, grass 138,184,97, marsh 88,153,112, fern 75,128,80, upland 145,185,103, meadow 161,201,100, straw 220,206,120, city 204,198,180, sand 236,203,139, sand2 249,223,160); `T_FL_StateOverview` re-imported with sRGB off; `M_FL_StateOverview` rebuilt (`Saved/FloridaState/out/overview_restyle.py`): Tex RGB x paper fibre (GrainStrength 0.014, GrainScale 5.0, MottleStrength 0.004, MottleScale 0.06, same as M_VV_PaperFibre) x MPC Tint (masked RGB) -> emissive, Tex A -> opacity mask (22 exprs, unlit/masked/two-sided). Why: M_VV_PaperFibre is unlit Color x (1+grain+mottle) x Tint and M_VV_NeutralTone replaces the tonemapper, so the screen shows byte = 255 x Color x Tint (measured: old overview forest texture 55,116,78 sRGB x2 rendered 19,89,39 = 255 x linear(tex) x 2); the overview now shades exactly like the detail and darkens with the day/night Tint. (6) Checks: PIE 800 km at the state centre, day 12 (`Saved/FloridaState/out/overview/pie_new_overview_day.jpg`): state upright, one palette, north border on the frame top; PIE 2,500 km over the ocean centre (`pie_new_map2500.jpg`): the 1,200 km ocean square with the state flush on its top edge, centred; PIE Orlando pose loads FL_31_23 ring (9 chunks, `FloridaChunks:` log) and renders the road; editor camera set by `Saved/FloridaState/out/editor_view_new.py` (map centre, z 1,350 km, pitch -89, yaw 270); editor PrintWindow `Saved/FloridaState/out/overview/editor_new_layout.jpg`. Shipping rebuilt (`Saved/FloridaState/out/logs_before_reopen/package-20261217-013226.log`: BUILD SUCCESSFUL, 9,648 packages, ucas 2,694,841,744 bytes, exe 169,452,544 bytes) and run `Saved/SouthFL/out/shipping/20261217-013553/` (19 poses, errors [], exit 0): 18 ground poses 5.28-7.69 ms mean, 0 frames over 16.67 ms; overview 22.88 ms (22.43 ms before, same full-screen plane); `overview_clean.png` = `Saved/FloridaState/out/overview/ship_upright_overview.jpg` shows the upright state in one palette; orlando/tampa ground shots unchanged.
- **Upright layout follow-up — world-space data outside actor transforms (2026-12-17 06:50-07:05 UTC):** an audit found that the actor move left world coordinates baked into tags, properties and LevelSequences at the old layout. Fixed with the same mapping (new = R(-45 deg) * old + D, yaw - 45): `Saved/FloridaState/out/fix_dynamic_data.py` (level saved) transformed `VV_Jet` tag[5] portal/landing on 7 hull actors (VVA_CommercialApron, VVA_PlaneE70/C39/F85/A14/E68/C34), `VV_Steps` tag[6..8] end position on 16 step belts (VVA_StepBelt*), `VV_Curtain` tags[3..104] panel centre + yaw on VVA_LinenCurtains (102 panels), and the transform-track keys of `LS_VVA_AirportLife` (140 bindings, 7,672 location keys) and `LS_VVA_SkyConnect` (2 bindings, 908 location keys): loc x/y keys + defaults, yaw keys + default - 45. `Saved/FloridaState/out/fix_route_props2.py` converted the `Route` arrays of VV_Ped_Path_1, VV_Ped_Walk_1..3 and VV_Traffic_1..2 from state-local metres (they never matched the old world-cm actor locations) to the new world cm. `ViceVersaPlayerCharacter.cpp` FPaperJet::Read: track rows (state-local metres) now `FVector(8134827 + X*100, -4825420 - Y*100, 1001 + 100*z)` and `FRotator(pitch, yaw - 45, roll)`. Editor rebuilt by the guard (PID 2140); PIE log: `VV terminal: 16 escalators, 711 curtain pairs`, `VV airport: 7 scheduled flights, 12 machines`. Shipping rebuilt (`Saved/FloridaState/out/logs_before_reopen/package-20261217-015654.log`: BUILD SUCCESSFUL, 9,648 packages, exe 169,448,448 bytes, ucas 2,694,839,696 bytes) and perf run `Saved/SouthFL/out/shipping/20261217-020008/` (19 poses, errors [], exit 0): 18 ground poses 5.26-7.94 ms mean, 0 frames over 16.67 ms; overview 22.64 ms; `overview_clean.png` = `Saved/FloridaState/out/overview/ship_upright2_overview.jpg`. Notes: the overview is painted with ground-only MI colours, so the detail region (trees, roads, buildings mixed in) reads ~10 % darker across the cut-out boundary; `transform_world.py` now refuses to run when the overview is already at the new location; if chunk maps are rebuilt with `build_chunk_maps.py` (old layout), delete `Saved/FloridaState/out/chunks_moved.json` before re-running `cmdlet_move_chunks.py`.
- **Chunk streamer time-slicing + prefetch (2026-12-17 07:22-07:55 UTC):** `Source/Vice_Versa/ViceVersaChunkStreamer.cpp` (body only, header unchanged, Content unchanged) now sets runtime CVars in `BeginPlay`: `s.LevelStreamingComponentsRegistrationGranularity=1`, `s.LevelStreamingActorsUpdateTimeLimit=2.5`, `s.LevelStreamingRouteActorInitializationGranularity=1`, `s.LevelStreamingRouteActorEndPlayForRemoveFromWorldGranularity=1`, `s.LevelStreamingComponentsUnregistrationGranularity=1`, `s.UnregisterComponentsTimeLimit=1.0`, `s.LevelStreamingAddPrimitiveGranularity=16`, `s.AsyncLoadingTimeLimit=2.5`, `r.PSOPrecache.KeepInMemoryUntilUsed=1`; it prefetches the next column/row/corner when the player is within 300 m of a chunk edge (`ChunkPrefetchCm = 30000`, 0.25 s per chunk, `bShouldBlockOnLoad/Unload=false`). `ViceVersaPerfCapture.cpp` `VVPerfCvarsText` logs the new CVars. Live Coding succeeded (07:22:18, 07:22:40, 07:36:24 UTC). Baseline warm crossing `Saved/FloridaState/out/crossing/20261217-021300`: 26.18 ms at +0.078 s and 16.96 ms at +0.568 s. With the 300 m build, crossing run `20261217-022526` (editor open, fast GPU state): 2,336 frames, 6.42 ms mean, max 10.76 ms, 0 frames over 16.67 ms, VRAM flat 3,571.8 MB, before/at/after screenshots cohesive. A 150 m prefetch build (`package-20261217-023642.log`) was tried to avoid airport prefetch at 269 m from the FL_25_20 east edge (airport 15.2 ms, 69 frames over 16.67 ms in `20261217-022631`, 300 m build); its four crossing runs `023438`, `023911`, `024125`, `024227` were all in the slow GPU state (10.3-43.7 ms mean, border max 19.99 ms at +0.25 s, dense column FL_30_22/23/24 landed at -2.09 s before the border), so the setting was reverted to 300 m (Shipping log `package-20261217-025614.log`). Gotcha: the same machine varied from 6.4 ms (300 m build, power ~200 W) to 43.7 ms (150 m builds, 100% util at 90-100 W, clock 1995 MHz in both) with the editor open (editor ~3.7 GB + DWM ~1.8 GB + game ~3.5-4.3 GB on the 8 GB card); `Saved/FloridaState/out/gpu_sampler.py <sec>` logs clock/power/temp/util/foreground; clean pose numbers need the editor closed. Final 300 m exe (`package-20261217-025614.log`, exe 02:56:29) crossing runs `025855` and `030044` ran in the slow GPU state (74-102 W while loading, steady 8.2-9.7 ms, border overlapped the prefetch tail, max 35.78 and 82.53 ms) while the editor held 3,716 MB and DWM 1,962 MB; the identical 300 m code has the clean run `022526`, and no clean run of the final exe was possible with the editor open. `20261217-022631` 19-pose run (300 m build, editor open): ground poses 7.30-9.23 ms mean, 0-2 frames over 16.67 ms each, airport 15.2 ms, overview 30.11 ms; editor-closed `20261217-020008` (before the change): 5.26-7.94 ms, 0 slow frames.

## World Partition + GeoReferencing (2026-12-17, Phases 1-2)

- **Map is World Partition now (in place):** `L_ViceVersa.umap` is 13,990 B; all non-persistent actors live in `Content/__ExternalActors__/ViceVersa/Maps/L_ViceVersa/**` (one package per actor, 7,086 packages) and `__ExternalObjects__` (72 with WorldDataLayers etc.). Generated: `Content/ViceVersa/Maps/L_ViceVersa.ini`, `L_ViceVersa_HLODLayer_Merged/_Instanced.uasset`, `WorldDataLayers`, `WorldPartitionMiniMap0`. Never edit the old monolithic map assumptions; `get_all_level_actors()` in the editor only returns persistent actors + actors already loaded/pinned.
- **Runtime partition:** `WorldPartitionRuntimeHashSet_0` (outer `/Game/ViceVersa/Maps/L_ViceVersa.L_ViceVersa:PersistentLevel.WorldSettings.WorldPartition_0`, found with `unreal.load_object(None, path)`), `RuntimePartitions[0].MainLayer` = `RuntimePartitionLHGrid`, CellSize 25,600 cm, LoadingRange 76,800 cm. Python `get_editor_property` needs the exact UPROPERTY name (`RuntimePartitions`, `MainLayer`, `CellSize`, `LoadingRange`); snake_case fails for these. Runtime streaming regenerates on PIE start (`GenerateStreaming ... 68.5 ms`).
- **Persistent (non-spatial) actors:** VV_Sky, TB_Sky, VV_DayNightCycle + 12 VV_SunRay_*, VV_OceanFar, VV_PostProcess, VV_PlayerStart, VVA_DailyLife, VVA_SkyConnectPlayback, FloridaChunkStreamer (ChunkNames empty = disabled), FloridaStateOverview (editor-only guide), GeoReferencingSystem, WorldDataLayers, WorldPartitionMiniMap0.
- **GeoReferencing:** actor `GeoReferencingSystem` at (0,0,0), FlatPlanet, EPSG:32617, EPSG:4326, origin 27.975469, -82.533248, alt 0, bOriginLocationInProjectedCRS=false. Plugin 1L->19R = 3,352.86 m; TPA actors now at x -84,119..78,015, y -96,315..131,686, z 0..2,580 cm; runway 1L/19R actor loc (-84,118.55, -33,726.23, 1,007.1), yaw -177.5489 (endpoints vs plugin 0.24/0.32 m).
- **Blueprint/Python gotchas:**
  - `WorldPartitionBlueprintLibrary.get_actor_descs()` -> `d.label` is FName (use `str(d.label)`), `d.guid`, `d.actor_package`, `d.is_spatially_loaded`. Load external actors for editing: `WorldPartitionBlueprintLibrary.load_actors([d.guid, ...])`; they stay loaded/pinned in that editor session.
  - After `set_actor_location_and_rotation` on an external actor call `actor.modify()` first; the function does not dirty the package, so `save_current_level()` would skip it. `set_editor_property` does dirty the package. Verify with `find Content/__ExternalActors__/... -newermt ...`.
  - `get_actor_transform().rotation` is a Quat in Python; use `actor.get_actor_rotation()` for roll/pitch/yaw.
  - `EditorActorSubsystem.spawn_actor_from_class(GeoReferencingSystem, ...)` creates an external actor package with `is_spatially_loaded=False` -> always loaded, appears in the initial actor list.
  - `load_asset('/Game/ViceVersa/Airport/M_VVA_PaperGlass')`: `used_with_instanced_static_meshes` set True and saved in Phase 1 (PIE warned about missing usage flag).
- **Scripts:** `Saved/FloridaState/out/phase1_preconvert.py`, `phase2_apply.py` (first pass, had the wrong Y sign — do not reuse), `phase2_fix.py`, `phase2_fix2.py`, `phase2_fix3.py` (final corrected move), `phase2_verify.py`, `wp_probe*.py`, `pie_start.py`, `pie_end.py`, `pie_state2.py`, `shot_win.ps1` (PrintWindow capture of the editor/PIE viewport window, `-TargetPid <editor pid> -Out <jpg> -MaxW 1400`), `list_windows.ps1`. Logs: `wp_convert_report.log`, `wp_convert.log`. Backup: `Saved/Phase1Backup/20261217-032159/`.
- **Old layout formula (village builds still use it):** world X = x*100 + 8134827, Y = -y*100 - 4825420; state local -> lat = 27.9754694 + (y + 505)/110818.6, lon = -82.5332475 + (x - 144)/98382.5. `ViceVersaChunkStreamer.cpp` comments and `ViceVersaPerfCapture.cpp` poses still use it.
- **Guide image:** FloridaStateOverview at (-13,076,848.7, 2,301,710.8, -60), yaw 1.3306, scale 781,467.9 x 761,457.4; non-spatial, editor-only; corners deviate up to 12.4 km from the UTM-projected grid corners (single flat plane).
- **PIE observation:** WP loads cells within 768 m of the player only (village spawn 698 actors; TPA at the 1L threshold 35 VVA actors; apron at (25,000, -20,000) 550 VVA actors). Far cells (beyond the loading range) do not render.

## Phase 2 audit fixes (2026-12-17, editor PID 15212)

- `FPaperJet::Read` (ViceVersaPlayerCharacter.cpp): `VV_Jet` tag[5] fields 0-5 (portal, landing) are engine cm already; do not convert them. Fields 6+ are flight-track rows in state-grid metres, placed with `TpaGridToEngine` (GeoReferencing `GeographicToEngine`, yaw + true-east yaw from `GetENUVectorsAtEngineLocation`; old-layout fallback with one warning). `TpaOldWorldToEngine` was removed.
- Gameplay discovery at `BeginPlay` uses one-time `TActorIterator` scans (FTerminalOrder::Bind, FPaperAirTravel::Bind). With WP, any actor those scans need must be non-spatial: 347 `VVA_*` actors with tags VV_Outlet, VV_Staff, VV_ClaimBag, VV_Tray, VV_Tickets, VV_Bank, VV_Computer, VV_Curtain, VV_CabinPart, VV_Travel, VV_Jet, VV_Steps, VV_Baggage are pinned (`Saved/FloridaState/out/phase2_pin.py`); 349 VVA actors are non-spatial in total (incl. the 2 LS actors). 372 non-spatial of 7,087 descs.
- PIE spawn log after the fix: `VV terminal: 16 escalators, 711 curtain pairs`, `VV airport: 7 scheduled flights, 12 machines`. Curtain "pairs" = panel count from the VV_Curtain tags (46 panels when the actor is the plane cover, 7-N(5) panels per tag otherwise).
- `phase2_pin.py` wrote `pin_list.txt` relative to the editor working directory (not the project root); the list is the tag rule above, not a file.
