"""Run after editor.py in the loaded L_PaperFlorida editor world."""
import collections

wp = u.WorldPartitionBlueprintLibrary
desc = {str(d.label): d for d in wp.get_actor_descs()}
counts = collections.Counter()
errors = []
for file in ('coast', 'routes', 'detail', 'streets/scene', 'marine', 'edge', 'furniture', 'cities', 'cover', 'backdrop'):
    for i, tile in enumerate(read(file)):
        k = tile['kind']
        label = 'PF_' + k.title() + '_' + str(i).zfill(4)
        expected = len(tile['tris'])
        if label not in actors:
            errors.append((label,'unloaded or absent'))
            continue
        c = actors[label].static_mesh_component
        m = c.static_mesh
        counts[k] += m.get_num_triangles(0)
        if m.get_num_triangles(0) != expected:
            errors.append((label,expected,m.get_num_triangles(0)))
        if desc[label].is_spatially_loaded != (k not in ('clouds','backdrop')):
            errors.append((label,'streaming'))
        if not m.get_material(0):
            errors.append((label,'material'))
        if k in ('town','roads','buildings','land','routes','border','reef','buffer'):
            if str(c.get_collision_profile_name()) != 'BlockAll' or m.get_editor_property('body_setup').get_editor_property('collision_trace_flag') != u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE:
                errors.append((label,'collision'))
print('TRIANGLES',sum(counts.values()),counts,'ERRORS',len(errors),errors[:8])
assert not errors, errors[:3]
assert str(actors['PF_Ocean'].static_mesh_component.get_collision_profile_name()) == 'NoCollision'
assert 'VV_SwimmableOcean' in [str(tag) for tag in actors['PF_Ocean'].tags]
for material_name in ['Stock','Sea','School','Cutout','Cover']:
    diag = u.MaterialNodeService.get_material_diagnostics(BASE+'M_PF_'+material_name)
    assert diag.is_compiled_ok and not diag.compile_errors, material_name


def trace(start, end):
    return u.SystemLibrary.line_trace_single(W,start,end,u.TraceTypeQuery.ECC_VISIBILITY,True,[],u.DrawDebugTrace.NONE,True)


points = {key: value['walk_cm'] for key,value in read('city_stats').items()}
points['Ocean Drive'] = (X,Y)
for label,(x,y) in points.items():
    hit = trace(V(x,y,300),V(x,y,-250))
    assert hit, label
    z = hit.to_tuple()[5].z
    print('SURFACE',label,round(z,3))
    assert 0 <= z < 5, (label,z)
line = read('border')[0]
a,b = max(zip(line,line[1:]),key=lambda pair:math.dist(*pair))
p = V((a[0]+b[0])/2,(a[1]+b[1])/2,100)
n = V(b[1]-a[1],a[0]-b[0],0)*(350/math.dist(a,b))
assert trace(p+n,p-n) and trace(p-n,p+n), p
print('BLOCKED',p,'BOTH WAYS')
print('VERIFIED',len(desc), 'actors',sum(d.is_spatially_loaded for d in desc.values()), 'spatial')
