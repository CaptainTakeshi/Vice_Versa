"""Queue a walking check across Bermont Road's 512 m seam. Poll get_scenario separately."""
import json
import unreal as u

editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
assert editor.get_editor_world().get_name() == 'L_PaperFlorida'
assert not editor.get_game_world(), 'A PIE session is already running'
assert not u.PythonTools.get_dirty_packages()

place = """import unreal as u
pf_sw = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
pf_sp = u.GameplayStatics.get_player_character(pf_sw, 0)
pf_sg, = u.GameplayStatics.get_all_actors_of_class(pf_sw, u.ViceVersaGeography)
pf_sp.set_actor_location_and_rotation(
    u.Vector(7783200,11479671,1276.12), u.Rotator(yaw=-179.22554), False, True)
u.GameplayStatics.get_player_controller(pf_sw,0).set_control_rotation(
    u.Rotator(pitch=-6, yaw=-179.22554))

def pf_seam_tiles():
    full, distant = set(), set()
    for mesh in pf_sg.get_components_by_class(u.ProceduralMeshComponent):
        loc = mesh.get_world_location()
        key = (round(loc.x/51200), round(loc.y/51200))
        tier = distant if mesh.component_has_tag('PF_Distant') else full
        tier.add(key)
    return full, distant

def pf_seam_snapshot(center):
    p = pf_sp.get_actor_location()
    full, distant = pf_seam_tiles()
    assert (p.x//51200,p.y//51200) == (center,224), p
    # One exiting column stays at full detail until the player moves farther.
    expected = {(x,y) for x in range(center-2,155) for y in range(222,227)}
    horizon = {(x,y) for x in range(center-5,center+6) for y in range(219,230)}
    assert full == expected, ('Unexpected full tiles', full ^ expected)
    assert distant == horizon - full, ('Unexpected distant tiles', distant ^ (horizon-full))
    hit = u.SystemLibrary.line_trace_single(
        pf_sw, u.Vector(p.x,p.y,1350), u.Vector(p.x,p.y,1050),
        u.TraceTypeQuery.ECC_VISIBILITY, True, [pf_sp], u.DrawDebugTrace.NONE, True)
    assert hit, 'Road collision missing'
    z = hit.to_tuple()[5].z
    assert abs(z-1156) < 2.5 and 85 < p.z-z < 95, (p,z)
    print('Bermont',p,'ground',z,'full',len(full),'distant',len(distant))
    return p, full, distant
"""

steps = [
    dict(action='start_pie'),
    dict(action='wait_for_pie', timeout_seconds=30),
    dict(action='python', code=place),
    dict(action='wait', seconds=3),
    dict(action='wait_until', expression='len(pf_seam_tiles()[1]) == 96', timeout_seconds=20),
    dict(action='python', code="""import unreal as u
pf_s0, pf_sf0, pf_sd0 = pf_seam_snapshot(152)
u.InputService.inject_key('W','hold',3.25)"""),
    dict(action='wait', seconds=6.25),
    dict(action='wait_until', expression='len(pf_seam_tiles()[1]) == 91', timeout_seconds=15),
    dict(action='python', code="""import unreal as u
pf_s1, pf_sf1, pf_sd1 = pf_seam_snapshot(151)
assert pf_sf1 - pf_sf0 == {(149,y) for y in range(222,227)}
assert (149,224) in pf_sd0 and (149,224) in pf_sf1"""),
    dict(action='python_assert_number', expression='pf_s0.x-pf_s1.x', operator='gt', expected=900),
    dict(action='python_assert_number', expression='pf_s1.x', operator='lt', expected=7782400),
    dict(action='python_assert_number', expression='len(pf_sf1)', operator='eq', expected=30),
    dict(action='python_assert_number', expression='len(pf_sd1)', operator='eq', expected=91),
    dict(action='capture_game', name='BermontWestSeam'),
    dict(action='python', code='import unreal\ndel pf_sw,pf_sp,pf_sg,pf_seam_tiles,pf_seam_snapshot')
]
print(u.WorkflowService.run_scenario(json.dumps(dict(
    name='Bermont Road walking seam and distant tiles', steps=steps, teardown=dict(stop_pie=True)))))
