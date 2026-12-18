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