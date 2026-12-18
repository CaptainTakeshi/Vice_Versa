"""VibeUE smoke test for the open L_PaperFlorida level. Poll get_scenario separately."""
import unreal as u
import json

assert u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world().get_name() == 'L_PaperFlorida'
assert not u.PythonTools.get_dirty_packages()
steps = [
    dict(action='start_pie'),
    dict(action='wait_for_pie',timeout_seconds=30),
    dict(action='wait',seconds=3),
    dict(action='python',code="""import unreal as u
pf_world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
pf_player = u.GameplayStatics.get_player_character(pf_world,0)
pf_from = pf_player.get_actor_location()
assert abs(pf_from.x - 23796315) < 150 and abs(pf_from.y - 24378121) < 150 and 50 < pf_from.z < 160
assert isinstance(pf_player,u.ViceVersaPlayerCharacter)
assert len(u.GameplayStatics.get_all_actors_of_class(pf_world,u.StaticMeshActor)) < 200
assert len(u.GameplayStatics.get_all_actors_of_class(pf_world,u.ViceVersaCar)) >= 1
assert len(u.GameplayStatics.get_all_actors_of_class(pf_world,u.ViceVersaPedestrian)) >= 5
u.InputService.inject_key('W','hold',1.15)"""),
    dict(action='wait',seconds=1.75),
    dict(action='python_assert_number', expression='(pf_player.get_actor_location()-pf_from).length()',operator='gt',expected=150),
    dict(action='python_assert_number', expression='pf_player.get_actor_location().z',operator='gt',expected=55),
    dict(action='capture_game',name='OceanDriveWalk'),
    dict(action='python',code='import unreal\ndel pf_world,pf_player,pf_from')
]
print(u.WorkflowService.run_scenario(json.dumps(dict(name='Ocean Drive walking and WP streaming',steps=steps,teardown=dict(stop_pie=True)))))
