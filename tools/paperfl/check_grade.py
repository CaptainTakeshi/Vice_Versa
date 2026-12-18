"""Queue a VibeUE uphill driving test on the saved L_PaperFlorida map.

Run inside Unreal Editor. Poll WorkflowService.get_scenario separately.
The car is transient, and teardown stops only the test's PIE session.
"""
import json
import unreal as u

editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
assert editor.get_editor_world().get_name() == 'L_PaperFlorida'
assert not editor.get_game_world(), 'Stop the current PIE session before this test'
assert not u.PythonTools.get_dirty_packages()

# Streets.pft has a 640 cm carriageway between (-35342381,-34472091) and
# (-35368826,-34498914). Start near its midpoint with 188 m straight ahead.
place = """import unreal as u
import json
pf_grade_world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
pf_grade_player = u.GameplayStatics.get_player_character(pf_grade_world, 0)
assert isinstance(pf_grade_player, u.ViceVersaPlayerCharacter)
pf_grade_yaw = -134.59
pf_grade_player.set_actor_location_and_rotation(
    u.Vector(-35355041, -34484932, 9522), u.Rotator(yaw=pf_grade_yaw), False, True)
u.GameplayStatics.get_player_controller(pf_grade_world, 0).set_control_rotation(
    u.Rotator(pitch=-5, yaw=pf_grade_yaw))
"""

drive = """import unreal as u
def pf_grade_start_car():
    x, y = -35355603, -34485502
    hit = u.SystemLibrary.line_trace_single(
        pf_grade_world, u.Vector(x,y,9750), u.Vector(x,y,9000),
        u.TraceTypeQuery.ECC_VISIBILITY, True, [pf_grade_player], u.DrawDebugTrace.NONE, True)
    assert hit, 'Britton Hill road collision has not streamed in'
    pavement = hit.to_tuple()[5].z
    assert abs(pavement - 9406.3) < 2, ('Unexpected asphalt height', pavement)
    start = u.Vector(x, y, pavement + 60)
    result = json.loads(u.PIEActorService.spawn_actor(
        'server', '/Script/Vice_Versa.ViceVersaCar', u.Transform(location=start)))
    assert result['success'], result
    cars = u.GameplayStatics.get_all_actors_of_class(pf_grade_world, u.ViceVersaCar)
    car = next(a for a in cars if a.get_path_name() == result['actor_path'])
    car.set_actor_rotation(u.Rotator(yaw=pf_grade_yaw), False)
    car.set_editor_property('route_speed', 900.0)
    car.set_route([start, u.Vector(-35362623, -34492623, 10025)], 1)
    return car, start, result['handle']
pf_grade_car, pf_grade_from, pf_grade_handle = pf_grade_start_car()
"""

measure = """import unreal as u
pf_grade_delta = pf_grade_car.get_actor_location() - pf_grade_from
pf_grade_cm = -0.70203 * pf_grade_delta.x - 0.71215 * pf_grade_delta.y
pf_grade_side = abs(0.71215 * pf_grade_delta.x - 0.70203 * pf_grade_delta.y)
pf_grade_percent = 100.0 * pf_grade_delta.z / max(1.0, pf_grade_cm)
print('Britton Hill progress cm', pf_grade_cm, 'rise cm', pf_grade_delta.z,
      'grade percent', pf_grade_percent, 'lateral cm', pf_grade_side)
"""

steps = [
    dict(action='start_pie'),
    dict(action='wait_for_pie', timeout_seconds=30),
    dict(action='python', code=place),
    dict(action='wait', seconds=3),
    dict(action='python', code=drive),
    dict(action='wait', seconds=4),
    dict(action='python', code=measure),
    dict(action='python_assert_number', expression='pf_grade_cm', operator='gt', expected=1800),
    dict(action='python_assert_number', expression='pf_grade_side', operator='lt', expected=140),
    dict(action='python_assert_number', expression='pf_grade_percent', operator='gt', expected=3.5),
    dict(action='python_assert_number', expression='pf_grade_percent', operator='lt', expected=8),
    dict(action='capture_game', name='BrittonHillUphill'),
    dict(action='python', code="""import unreal as u
assert json.loads(u.PIEActorService.destroy_actor(pf_grade_handle))['success']
del pf_grade_car, pf_grade_player, pf_grade_world, pf_grade_start_car
""")
]
print(u.WorkflowService.run_scenario(json.dumps(dict(
    name='Britton Hill streamed uphill drive', steps=steps, teardown=dict(stop_pie=True)))))
