"""Editor-only views for the partitioned Florida map. Nothing runs in gameplay."""
import time
import unreal as u

MAP = '/Game/ViceVersa/Maps/L_PaperFlorida.L_PaperFlorida'
X, Y = 23796314.67, 24378120.73
# Projected city centers in engine cm, from tools/paperfl/cities.py.
CENTERS = {
    'Tampa': (739606, 303471),
    'Miami': (23177524, 24448295),
    'Key West': (6957735, 37940962),
    'Orlando': (11381830, -6176078),
    'Jacksonville': (8776498, -25993728),
    'Tallahassee': (-16429709, -27671776),
    'Pensacola': (-44689015, -28548559),
}
VIEWS = {'Ocean Drive': (X + 19200, Y + 14100, 9300, -22, -131)}
for city, (x, y) in CENTERS.items():
    VIEWS[city] = (x + 24000, y + 32000, 40500, -45, -127)
VIEWS.update({
    'Orlando East Jefferson': (11590250, -6215751, 6350, -29, -42),
    'Naples': (7133715, 20391395, 10200, -36, -20),
    'Gainesville': (2260584, -18552143, 13500, -31, 24),
    'Britton Hill': (-35382313, -34481020, 16300, -19, -110),
    'State overview': (-12000000, 1000000, 95000000, -90, -90),
})
_handle = None
_installed = False
_preview_path = None
_preview_next = 0.


def _preview(_delta):
    """Follow the editor camera even with realtime disabled. Never retain a map object."""
    global _preview_next, _preview_path
    now = time.monotonic()
    if now < _preview_next:
        return
    _preview_next = now + 1.
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    if not editor or editor.get_game_world() or not hasattr(u, 'ViceVersaGeography'):
        return
    world = editor.get_editor_world()
    if not world or world.get_path_name() != MAP:
        return
    camera = editor.get_level_viewport_camera_info()
    if not camera or camera[0].z > 500000:
        return
    actor = u.find_object(None, _preview_path) if _preview_path else None
    if not actor:
        actor = u.GameplayStatics.get_actor_of_class(world, u.ViceVersaGeography)
        if not actor:
            return
        _preview_path = actor.get_path_name()
    actor.preview_at(camera[0])
    _preview_next = now + .04


def restore(place=None):
    """Load the map's spatial actors for editing and recover unusable saved views."""
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    if not editor or editor.get_game_world():
        return False
    world = editor.get_editor_world()
    if not world or world.get_path_name() != MAP:
        return False
    camera = editor.get_level_viewport_camera_info()
    if not camera:
        return False
    wp = u.WorldPartitionBlueprintLibrary
    descs = wp.get_actor_descs()
    if not descs or not any(str(d.label) == 'PF_OceanDrive' for d in descs):
        return False
    spatial = [d for d in descs if d.is_spatially_loaded and str(d.label).startswith('PF_')]
    if not spatial:
        return False
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    loaded = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
    # The legacy day/night actor saved the old parked-dome hide flag.
    sky = loaded.get('PF_Sky')
    if sky and sky.is_temporarily_hidden_in_editor():
        sky.set_is_temporarily_hidden_in_editor(False)
    missing = [d.guid for d in spatial if str(d.label) not in loaded]
    if missing:
        wp.load_actors(missing)
        u.log(f'[Paper Florida] Loaded {len(missing)} map actors for editing')
    p = camera[0]
    if place is None and (abs(p.x) + abs(p.y) < 1000 or
                          not (-55000000 < p.x < 33000000 and -45000000 < p.y < 45000000
                               and -100000 < p.z < 2000000)):
        place = 'Ocean Drive'
    if place:
        x, y, z, pitch, yaw = VIEWS[place]
        editor.set_level_viewport_camera_info(u.Vector(x, y, z), u.Rotator(pitch=pitch, yaw=yaw))
        u.log(f'[Paper Florida] Editor view moved to {place}')
    return True


def focus(place):
    if not restore(place):
        u.log_warning('[Paper Florida] Open L_PaperFlorida outside Play mode to use this view.')


def _tick(_delta):
    global _handle, _next
    now = time.monotonic()
    if _handle is None or now < _next:
        return
    # WP synchronous loading can pump another Slate tick before we return.
    _next = float('inf')
    try:
        if not restore() and now < _deadline:
            _next = now + 0.5
            return
    except Exception as exc:
        u.log_warning(f'[Paper Florida] Could not restore the editor view. {exc}')
    u.unregister_slate_post_tick_callback(_handle)
    _handle = None


def _schedule(filename='', as_template=False):
    global _handle, _next, _deadline
    if as_template or (filename and 'L_PaperFlorida' not in filename):
        return
    _next = time.monotonic() + 0.5
    _deadline = _next + 10
    if _handle is None:
        _handle = u.register_slate_post_tick_callback(_tick)


def install():
    global _installed
    if _installed or not u.is_editor():
        return
    u.get_editor_subsystem(u.LevelEditorSubsystem).on_map_opened.add_callable_unique(_schedule)
    u.register_slate_post_tick_callback(_preview)
    _schedule()
    menus = u.ToolMenus.get()
    tools = menus.extend_menu('LevelEditor.MainMenu.Tools')
    views = tools.add_sub_menu('PaperFlorida', 'PaperFlorida', 'PaperFloridaViews',
                               'Paper Florida', 'Move the editor camera in L_PaperFlorida')
    views.add_section('Places', 'Editor views')
    for place in VIEWS:
        entry = u.ToolMenuEntry(name='PFView' + place.replace(' ', ''), type=u.MultiBlockType.MENU_ENTRY)
        entry.set_label(place)
        entry.set_string_command(u.ToolMenuStringCommandType.PYTHON, '',
                                 f'import paper_florida_view as pf; pf.focus({place!r})')
        views.add_menu_entry('Places', entry)
    menus.refresh_all_widgets()
    _installed = True
