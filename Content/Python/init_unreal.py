# Vice_Versa: re-create the MCP editing grant at every editor start.
# Kismet keeps grants in memory only, so each restart drops them and agents stop.
# This runs the same console command a user would type.
import time
import unreal

LABEL = 'auto-mcp'
SCOPE = '/Game'
OPS = 'edit,create,delete'
AT = [3.0, 12.0, 30.0]
started = time.time()
done = False


def grant_now():
    try:
        unreal.SystemLibrary.execute_console_command(None, 'KismetAI.Authority.Revoke ' + LABEL)
        unreal.SystemLibrary.execute_console_command(None, 'KismetAI.Authority.Grant mcp ' + OPS + ' ' + SCOPE + ' ' + LABEL)
        unreal.log('[auto-grant] MCP grant refreshed: ' + OPS + ' on ' + SCOPE)
    except Exception as exc:
        unreal.log_warning('[auto-grant] failed: ' + str(exc))


def on_tick(_delta):
    global done
    if done:
        return
    elapsed = time.time() - started
    while AT and elapsed >= AT[0]:
        AT.pop(0)
        grant_now()
    if not AT:
        done = True


if unreal.is_editor():
    unreal.register_slate_post_tick_callback(on_tick)
    unreal.log('[auto-grant] scheduled')
    if '-run=' not in unreal.SystemLibrary.get_command_line().lower():
        import paper_florida_view
        paper_florida_view.install()
