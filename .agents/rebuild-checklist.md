# Rebuild checklist - after you change plugin code

Tested on 2026-12-11, before and after the 19:03 restart, with Unreal Engine 5.8.4 and project Vice_Versa.

## Steps

1. **Save all assets.** Use File > Save All. A rebuild needs the editor shut, and closing loses unsaved work.

2. **Close the editor.** Use File > Exit. The plugin DLL file is locked while the editor runs, so the link step fails if you skip this.

3. **Clear non-ASCII characters from the plugin source before you build.** The source is plain ASCII by design. After you paste code from a document or a web page, run this check from the project folder:

   ```
   powershell -NoProfile -ExecutionPolicy Bypass -File .agents\check-ascii.ps1
   ```

   It prints a line for each file that has stray characters, then a total. A total of 0 exits with code 0. If it lists files, replace the characters (em dash with `-`, arrow with `->`, degree with ` deg`) and run it again. The compiler never complains about these characters, so this check is the only guard.

4. **Rebuild.** Open a Command Prompt and paste this one line:

   ```
   "C:\Users\Administrator\Epic Games\UE_5.8\Engine\Build\BatchFiles\Build.bat" Vice_VersaEditor Win64 Development -Project="C:\Users\Administrator\Documents\Unreal Projects\Vice_Versa\Vice_Versa.uproject" -WaitMutex
   ```

   Wait for `Result: Succeeded`. Measured on 2026-12-11: 6.6 seconds for one file and 13.0 seconds for four files. One file took 5.5 seconds on 2026-12-11. If it says `Failed`, read the first error above that line and fix it. Do not start the editor on a failed build.

5. **Start the editor again.** Double-click `Vice_Versa.uproject`. The project sets no default map, so the editor opens the engine template map as an untitled copy (`/Temp/Untitled_1` on 2026-12-11). Open `/Game/Untitled` before you read or edit the level.

6. **Check the plugin loaded.** Open `Saved\Logs\Vice_Versa.log` and look for these three lines:

   ```
   LogPluginManager: Mounting Project plugin VibeUE
   LogModuleManager: InternalLoadLibrary: 'VibeUE'
   LogTemp: Display: VibeUE Module has started
   ```

7. **The grant is automatic; do not check it.** `Content/Python/init_unreal.py` re-creates it about 3 seconds after every editor start. An agent must never ask the user for `KismetAI.Authority.List`; the MCP endpoint does not expose it. Do the write. If it returns `AUTHORITY_REQUIRED`, run `KismetAI.Authority.Grant mcp edit,create,delete /Game auto-mcp` once through Python and retry. A human can inspect it at the console (`~`).
8. **Test Play In Editor when you need it.** Start it through `vibeue.exec_tool('EditorToolset.EditorAppToolset', 'StartPIE')`. The bare tool name does resolve: a bare `IsPIERunning` call worked at 20:07 local on 2026-12-11. Pass bSimulate false, playMode PlayMode_InViewPort, and warmupSeconds 2. Stop with `EditorToolset.EditorAppToolset.StopPIE`.

## Things to remember

- `/Game/Blueprints` holds only `BP_GameMode` and `BP_Player`. Every test asset made on 2026-12-11 was
  deleted. Do not leave a test asset in that folder; make it in a scratch folder and delete it after
  the test.
- A grant id changes at every re-grant. Revoke by label, never by an old id: `KismetAI.Authority.Revoke agent-blueprints`. The command also takes `all`.
- The editor log starts fresh at each launch. If the editor misbehaves, read the top 30 lines; they name any plugin that failed to load.
- The lines `Failed to load aqProf.dll` and `VtuneApi.dll` at the top of the log are normal. They are optional profiler plugins.
- The MCP log level is `Log` (`Config/DefaultEngine.ini`, `[Core.Log]`), so `Running tool: ...` lines appear. The `Unknown session id ... client should reinitialize` errors also appear once per restart: two lines in the 19:03 log on 2026-12-11, and four to seven in earlier logs. That is expected, not a fault. Set the value to `Fatal` to hide the category, and lose the tool lines with it.
- The VibeUE plugin is modified, not stock. See `ue-project-context.md` section 11, item 9. The original source tree is at `Saved/VibeUE-Source-backup-20261211`, and the edited files have `.bak-20261211` copies next to them, plus `Module.cpp.bak-20261212-import` for the import path patch.
- The three agent files are generated. To refresh them, run `VibeUE.GenerateAgentConfig All` in the editor console. Copy is the default; `import` is the only other argument. The skill count comes from `Plugins/VibeUE/Content/samples/AGENTS.md.sample`, which
  says `39 skill packs, 90 skills in all`, set at 20:03 local on 2026-12-11. Project bullets that sit outside the
  `BEGIN VibeUE` and `END VibeUE` markers
  survive the run; anything added inside them is lost. A run no longer leaves mixed line endings: the run at 20:04 local on 2026-12-11 left all three files with 368 CRLF breaks and no lone LF. Still check that all three match each other.
- Never wait inside the same Python call while a key is held. A sleep there stops the game from ticking, so the pawn cannot move and the test looks like a failure. Hold the key and wait from outside the game.