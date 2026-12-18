"""Run inside the editor on L_PaperFlorida with VibeUE execute_python_code.
Create-only importer. Existing actors/meshes are preserved on a resumed import.
Load this file once per call, then use environment(), load_tiles(...) or local_detail().
"""
import unreal as u
from pathlib import Path
import math, json, functools
root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
import runpy
fit_pavement = runpy.run_path(str(root/'tools/paperfl/pavement.py'))['transform']
dst = root / 'Saved' / 'PaperFL'
E = u.get_editor_subsystem(u.UnrealEditorSubsystem)
L = u.get_editor_subsystem(u.LevelEditorSubsystem)
A = u.get_editor_subsystem(u.EditorActorSubsystem)
D = u.EditorAssetLibrary
W = E.get_editor_world()
assert not E.get_game_world() and W.get_path_name() == '/Game/ViceVersa/Maps/L_PaperFlorida.L_PaperFlorida'
BASE = '/Game/ViceVersa/PaperFlorida/'
V = u.Vector
R = u.Rotator
M = u.MaterialEditingLibrary
actors = {a.get_actor_label(): a for a in A.get_all_level_actors()}
present = {str(d.label) for d in u.WorldPartitionBlueprintLibrary.get_actor_descs()} | actors.keys()
geo = next(a for a in actors.values() if isinstance(a, u.GeoReferencingSystem))


def where(lat, lon):
    p = u.GeographicCoordinates()
    p.latitude, p.longitude = lat, lon
    v = geo.geographic_to_engine(p)
    return v.x, v.y


X, Y = where(25.7803806, -80.1306469)
RX, RY = where(25.7689, -80.128233333)
assert abs(X - 23796315) < 2 and abs(Y - 24378121) < 2


def read(name):
    return json.loads((dst / (name + '.json')).read_text(encoding='utf-8'))


def save():
    assert L.save_current_level()
    print('SAVED:', W.get_path_name(), len(u.WorldPartitionBlueprintLibrary.get_actor_descs()), 'descriptors')


def actor(label, cls, pos, folder, spatial=True, tags=(), rotation=None):
    assert label not in present, label
    a = A.spawn_actor_from_class(cls, V(*pos), rotation or R())
    assert a
    print('CREATED:', label)
    a.set_actor_label(label)
    a.set_folder_path('Florida/' + folder)
    a.set_editor_properties(dict(is_spatially_loaded=spatial, tags=list(tags) + [label]))
    present.add(label)
    actors[label] = a
    return a


def asset(path):
    a = D.load_asset(path)
    assert a, path
    return a


def material(name, lit=False, sea=False, wave=False, overview=False):
    path = BASE + name
    if D.does_asset_exist(path):
        return asset(path)
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, BASE.rstrip('/'), u.Material, u.MaterialFactoryNew())
    print('CREATED:', path)
    mat.set_editor_property('two_sided', True)
    if not lit:
        mat.set_editor_property('shading_model', u.MaterialShadingModel.MSM_UNLIT)

    def node(kind, x, y, **props):
        n = M.create_material_expression(mat, getattr(u, 'MaterialExpression' + kind), x, y)
        assert n
        if props:
            n.set_editor_properties(props)
        return n

    def wire(a, b, pin, out=''):
        assert M.connect_material_expressions(a, out, b, pin), (a, b, pin)

    def output(a, pin):
        assert M.connect_material_property(a, '', getattr(u.MaterialProperty, 'MP_' + pin))

    if sea:
        color = node('Constant3Vector', -1000, 0, constant=u.LinearColor(0.027, 0.47, 0.63, 1))
        uv = node('TextureCoordinate', -1540, 250, u_tiling=125000.0, v_tiling=280000.0)
        drift = node('Panner', -1340, 250, speed_x=0.025, speed_y=0.085)
        wire(uv, drift, 'Coordinate')
    else:
        color = node('VertexColor', -1000, 0)
    grain = node('TextureSample', -1060, 240, texture=asset('/Game/ViceVersa/UI/Textures/T_PaperGrain'))
    if sea:
        wire(drift, grain, 'UVs')
    grain_scale = node('Multiply', -810, 260, const_b=0.22 if not sea else 0.4)
    wire(grain, grain_scale, 'A', 'R')
    grain_bias = node('Add', -620, 260, const_b=0.92 if not sea else 0.85)
    wire(grain_scale, grain_bias, 'A')
    tint = node('Multiply', -430, 0)
    wire(color, tint, 'A')
    wire(grain_bias, tint, 'B')
    if lit:
        output(tint, 'BASE_COLOR')
        output(node('Constant', -185, 120, r=1.0), 'ROUGHNESS')
        output(node('Constant', -185, 205, r=0.0), 'SPECULAR')
        ambient = node('Multiply', -200, 310, const_b=0.55)
        wire(tint, ambient, 'A')
        output(ambient, 'EMISSIVE_COLOR')
    else:
        output(tint, 'EMISSIVE_COLOR')
    if overview:
        # At 950 km the depth buffer cannot separate layers 1.5 cm apart.
        # Lift only the visual land cover by 4 ppm of camera altitude.
        eye = node('CameraPositionWS', -840, 600)
        lift = node('Constant3Vector', -820, 820, constant=u.LinearColor(0,0,0.000004,1))
        shift = node('Multiply', -420, 630)
        wire(eye, shift, 'A')
        wire(lift, shift, 'B')
        output(shift, 'WORLD_POSITION_OFFSET')
    if wave:
        time = node('Time', -980, 570)
        sine = node('Sine', -720, 570, period=6.)
        wire(time, sine, str(M.get_material_expression_input_names(sine)[0]))
        delta = node('Constant3Vector', -700, 770, constant=u.LinearColor(25, 154, 17, 1))
        offset = node('Multiply', -400, 590)
        wire(sine, offset, 'A')
        wire(delta, offset, 'B')
        output(offset, 'WORLD_POSITION_OFFSET')
    errors = M.recompile_material(mat)
    assert not errors, errors
    assert D.save_loaded_asset(mat, False)
    print('COMPILED:', path, M.get_num_material_expressions(mat))
    return mat


def mesh_actor(label, mesh, pos, folder, collides=False, shadow=False, spatial=True,
               tags=(), scale=None, mat=None, moving=False, rotation=None):
    if label in present:
        return
    a = actor(label, u.StaticMeshActor, pos, folder, spatial, tags, rotation)
    c = a.static_mesh_component
    if moving:
        c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(mesh)
    if mat:
        c.set_material(0, mat)
    if scale:
        a.set_actor_scale3d(V(*scale))
    c.set_collision_profile_name('BlockAll' if collides else 'NoCollision')
    c.set_editor_property('cast_shadow', shadow)
    return a


def environment():
    material('M_PF_Stock', lit=True)
    material('M_PF_Cutout')
    material('M_PF_Cover',lit=True,overview=True)
    ocean = material('M_PF_Sea', sea=True)
    if 'PF_Exposure' not in present:
        pp = actor('PF_Exposure', u.PostProcessVolume, (X,Y,0), 'Sky', False)
        pp.set_editor_property('unbound', True)
        s = pp.get_editor_property('settings')
        for k,v in dict(auto_exposure_min_brightness=0.,auto_exposure_max_brightness=0.,
                        auto_exposure_bias=0.,bloom_intensity=0.,motion_blur_amount=0.,
                        vignette_intensity=0.).items():
            s.set_editor_property('override_' + k, True)
            s.set_editor_property(k, v)
        pp.set_editor_property('settings', s)
    if 'PF_Sun' not in present:
        sun = actor('PF_Sun', u.DirectionalLight, (X,Y,12000), 'Sky', False, rotation=R(pitch=-49,yaw=152))
        sun.light_component.set_mobility(u.ComponentMobility.MOVABLE)
        sun.light_component.set_intensity(2.05)
    if 'PF_Day' not in present:
        day = actor('PF_Day', u.ViceVersaDayNightCycle, (X,Y,0), 'Sky', False)
        day.set_editor_properties(dict(time_of_day=10.5,cycle_seconds=2400.0))
    mesh_actor('PF_Sky',asset('/Engine/BasicShapes/Sphere'),(X,Y,0),'Sky',spatial=False,
               tags=['ViceVersaClouds'],scale=(3200000,)*3,mat=asset('/Game/ViceVersa/Materials/Sky/M_PaperSky'),moving=True)
    mesh_actor('PF_Ocean',asset('/Engine/BasicShapes/Plane'),(-13000000,0,-120),'Sea',spatial=False,
               tags=['VV_SwimmableOcean'],scale=(2800000,2800000,1),mat=ocean)
    if 'PF_OceanDrive' not in present:
        actor('PF_OceanDrive',u.PlayerStart,(X,Y,126),'Start',False,rotation=R(yaw=-79))
    save()

@functools.lru_cache(None)
def rgb(s):
    c = [int(s[i:i+2],16)/255.0 for i in (0,2,4)]
    return tuple(t/12.92 if t <= .04045 else ((t+.055)/1.055)**2.4 for t in c) + (1.,)


def data_mesh(name, tile, mat, solid, update=False):
    tile = fit_pavement(tile)
    path = BASE + 'Meshes/SM_PF_' + name
    obj = asset(path) if D.does_asset_exist(path) else None
    verts = tile['verts']
    tris = tile['tris']
    if obj and not update and obj.get_num_triangles(0) == len(tris):
        return obj
    buf = u.GeometryScriptSimpleMeshBuffers()
    if 'colors' in tile:
        # Triangles sharing a position can belong to different pieces of paper.
        assert len(tris) == len(tile['colors'])
        colors, points, faces = [], [], []
        lookup = {}
        edges = {}
        for tri, shade in zip(tris,tile['colors']):
            sides = [(min(a,b),max(a,b),shade) for a,b in zip(tri,tri[1:]+tri[:1])]
            split = any(edges.get(s,0) == 2 for s in sides)
            if not split:
                for side in sides:
                    edges[side] = edges.get(side,0)+1
            face = []
            for i in tri:
                key = (i,shade,len(faces)) if split else (i,shade)
                if key not in lookup:
                    lookup[key] = len(points)
                    points.append(tuple(verts[i]))
                    colors.append(rgb(shade))
                face.append(lookup[key])
            faces.append(tuple(face))
    else:
        points = [(p[0],p[1],0.) for p in verts]
        faces = [tuple(t) for t in tris]
        colors = [rgb('94BD69' if tile['kind']=='land' else '75985E')]*len(points)
    assert faces and len(points) > 2
    uv = [((x+0.31*z)/460., (y+0.8*z)/460.) for x,y,z in points]
    buf.set_editor_properties(dict(vertices=points, triangles=faces, uv0=uv, vertex_colors=colors))
    dm = u.DynamicMesh()
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm,buf)
    assert dm.get_triangle_count() == len(tris), name
    if obj:
        edit = u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=True,enable_recompute_tangents=False)
        _, status = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm,obj,edit,u.GeometryScriptMeshWriteLOD())
        assert status == u.GeometryScriptOutcomePins.SUCCESS
        print('MODIFIED:',path,len(tris))
        assert obj.get_num_triangles(0) == len(tris)
        assert D.save_loaded_asset(obj,False)
        return obj
    opt = u.GeometryScriptCreateNewStaticMeshAssetOptions()
    opt.set_editor_properties(dict(enable_nanite=False,enable_recompute_normals=True,
        enable_recompute_tangents=False,enable_collision=solid,collision_mode=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE))
    obj, status = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm,path,opt)
    assert obj and status == u.GeometryScriptOutcomePins.SUCCESS, (path,status)
    print('CREATED:',path,len(faces))
    if solid:
        body = obj.get_editor_property('body_setup')
        body.modify()
        body.set_editor_property('collision_trace_flag',u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    obj.set_material(0,mat)
    assert D.save_loaded_asset(obj,False)
    return obj


def load_tiles(file, start=0, stop=None):
    tiles = read(file)
    stock, flat = asset(BASE+'M_PF_Stock'), asset(BASE+'M_PF_Cutout')
    for i,tile in enumerate(tiles[start:stop],start):
        k = tile['kind']
        name = k.title() + '_' + str(i).zfill(4)
        label = 'PF_' + name
        if label in present:
            continue
        x,y,z = tile['x'], tile['y'], tile.get('z',0)
        moving = k == 'clouds'
        tags = []
        if k in ('reef','fish'):
            x += RX
            y += RY
            z -= 120
        if moving:
            x += X
            y += Y
            tags = ['ViceVersaClouds']
        solid = k in ('land','buffer','roads','buildings','reef','border','routes','town')
        mat = flat if k in ('clouds','foam','fish','reef','water') else stock
        if k == 'cover':
            mat = asset(BASE+'M_PF_Cover')
        if k == 'fish':
            mat = material('M_PF_School',wave=True)
        mesh = data_mesh(name,tile,mat,solid)
        a = mesh_actor(label,mesh,(x,y,z),k,solid,k in ('buildings','palms','town'),not moving and k != 'backdrop',tags,moving=moving)
        if k == 'border':
            a.static_mesh_component.set_hidden_in_game(True)
            a.static_mesh_component.set_visibility(False)
    save()
    print('IMPORTED:',file,start,stop,'of',len(tiles))


def local_detail():
    d = read('streets/walks')
    x,y,yaw = d['car']
    if 'PF_Cruiser' not in present:
        actor('PF_Cruiser',u.ViceVersaCar,(x,y,68),'Ocean Drive',rotation=R(yaw=yaw))
    for i,route in enumerate(d['routes']):
        label = 'PF_Walker_' + str(i)
        if label in present:
            continue
        pts = [V(x,y,14) for x,y in route]
        p = actor(label,u.ViceVersaPedestrian,(pts[0].x,pts[0].y,14),'Ocean Drive')
        p.set_editor_properties(dict(walk_speed=96.+i*5,stop_time=.7+i*.3,loop_route=True,route=pts+pts[-2:0:-1]))
        print('MODIFIED:',label,len(p.get_editor_property('route')))
    save()
