---
title: Kismet grant is automatic
inclusion: always
---

<!-- BEGIN EDITOR-RESTART-RULE (added 2026-12-12) - this block stays at the top of every agent rule file -->
# Rule 1: keep the Unreal editor open

The editor is the user's workspace. Do not close, kill or relaunch it to make a change appear.

- A `.cpp` function body change: use Live Coding (Ctrl+Alt+F11 in the editor). No restart.
- A Blueprint, material, widget, level, data, Python or Content change: no build and no restart. Edit it in the live editor and verify there.
- A header change, a `Build.cs` / `Target.cs` / `.uproject` change, a new source file or module, or plugin code is the only case that may need a restart. Ask the user in the chat and wait for a yes.
- After a yes, the only allowed path is the guard:
  `powershell -ExecutionPolicy Bypass -File tools\editor-restart-guard.ps1 -Reason "<what changed and why>" -UserApproved`
  The guard refuses without `-UserApproved`, and it logs every request in `Saved/AgentLogs/editor-restarts.log`.
- Never run `Plugins/VibeUE/BuildAndLaunchGame.ps1` directly, and never stop the `UnrealEditor` process.
- If Live Coding says it cannot patch the change, stop and tell the user. Do not restart on your own.
- If the Unreal connection shows 0 tools, reconnect it in the chat, or open a new chat. Do not restart the editor for this. The editor is fine; the chat holds an old session id.

The longer version of this rule is in `AGENTS.md` under `Restarts: use Live Coding first`, and in trap 19 of `.agents/ue-project-context.md`.
<!-- END EDITOR-RESTART-RULE -->

# Kismet grant (this project)

- The editor gives MCP agents `edit` and `create` on `/Game` at every start. The script is `Content/Python/init_unreal.py`, label `auto-mcp`. Do not ask the user for a grant.
- If a Kismet write returns `AUTHORITY_REQUIRED`, run `KismetAI.Authority.Grant mcp edit,create,delete /Game auto-mcp` in the editor console (or through `execute_python_code` with `unreal.SystemLibrary.execute_console_command`), then retry once.
- Delete, rename and move are allowed too: the grant includes the `delete` right.
- Read `.agents/ue-project-context.md` section 9 before Blueprint work.

## Restarts (this project)

- Live Coding is on and works. A `.cpp` function body change needs Ctrl+Alt+F11 only. Do not close the editor.
- A Blueprint, material, widget, level, data or Python change needs no build and no restart.
- Restart the editor only for a header change that adds, removes or reorders a `UCLASS`, `UPROPERTY`, `UFUNCTION` or `UENUM` member, a class layout or base-class change, a `Build.cs` / `Target.cs` / `.uproject` / new file change, VibeUE plugin code, or a Live Coding patch that fails. Say the reason in one line first.
- Save dirty assets before any restart: `unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)`.
- Never run `Plugins/VibeUE/BuildAndLaunchGame.ps1` for game code in `Source/Vice_Versa`. It stops the editor and is for a VibeUE plugin rebuild.
- Full rule: `AGENTS.md` section `Restarts: use Live Coding first`, and trap 17 in `.agents/ue-project-context.md`.

## Blender and Krita (this project)

- Unreal first. Use Krita only for a hand-made image (painted texture, decal, UI sprite, colour chart). Use Blender only for a shape the editor cannot make well (complex model, UV unwrap, rig with skin weights, normal-map bake, 3D file from another program).
- Say one line why before you start either program.
- Run both with no window: Blender `"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe" --background --python <script.py>` (5.3.1); Krita `"C:\Program Files (x86)\Steam\steamapps\common\Krita\krita\bin\krita.exe" <in.kra> --export --export-filename <out.png>` (5.3.5; close any open Krita first, or the file goes to that window and --export writes nothing).
- Export to `Saved/ArtExport/`, then import into `/Game/ViceVersa/...`. Keep the `.blend` or `.kra` source under `Content/ViceVersa/Source/`.
- Ask before you overwrite a source file, and never install anything without a yes.
- Full rule: `AGENTS.md` section `Blender and Krita: use them only when Unreal cannot`, and trap 18 in `.agents/ue-project-context.md`.
