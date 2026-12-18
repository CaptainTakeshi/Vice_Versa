"""Fit the original border.py treeline cards to the streamed Florida terrain.

Standard library only. drape(read('edge'), elevation_path) returns corrected
tiles keyed by the original edge.json index. Use editor.py's data_mesh with
update=True on those existing Treeline meshes. No actors, barriers or input
files are changed here. Always pass the original flat geometry.
"""
from functools import lru_cache
from pathlib import Path
from struct import Struct

ELEVATION = Path('Content/ViceVersa/Geography/Elevation.pft')
HEADER = Struct('<4sIII')
ENTRY = Struct('<iiQII')
HEIGHTS = Struct('<289h')
CENTERS = ((739606,303471), (23177524,24448295), (6957735,37940962),
           (11381830,-6176078), (8776498,-25993728), (-16429709,-27671776),
           (-44689015,-28548559))


def weight(x, y):
    """DistrictWeight in ViceVersaGeography.cpp, evaluated at each DEM node."""
    distance = max(abs(x-23796315)-62500, abs(y-24378121)-115000)
    for cx,cy in CENTERS:
        distance = min(distance, max(abs(x-cx),abs(y-cy))-80000)
    t = min(1., max(0., distance/40000.))
    return t*t*(3.-2.*t)


def layer(stream, key, record):
    magic,size,count,step = HEADER.unpack(stream.read(HEADER.size))
    assert (magic,size,step)==(key,512,32) and 0<count<=1_000_000
    directory = stream.read(count*ENTRY.size)
    assert len(directory)==count*ENTRY.size

    @lru_cache(maxsize=64)
    def tile(x, y):
        lo,hi = 0,count
        while lo<hi:
            mid = (lo+hi)//2
            i,j,pos,length,n = ENTRY.unpack_from(directory,mid*ENTRY.size)
            if (i,j)==(x,y):
                assert length==record.size and n==(289 if key==b'PFE1' else 256)
                stream.seek(pos)
                return record.unpack(stream.read(length))
            if (i,j)<(x,y):
                lo = mid+1
            else:
                hi = mid
        return None

    return tile


def ground(stream, cover_stream, border_stream):
    dem = layer(stream,b'PFE1',HEIGHTS)
    cover = layer(cover_stream,b'PFC1',Struct('<256B'))
    border = layer(border_stream,b'PFE1',HEIGHTS)

    @lru_cache(maxsize=8192)
    def node(x, y):
        tx,u = divmod(x,16)
        ty,v = divmod(y,16)
        overrides = border(tx,ty)
        if overrides and overrides[v*17+u]!=-32768:
            return max(0.,overrides[v*17+u]-120.)*weight(x*3200,y*3200)
        values = dem(tx,ty)
        h = values[v*17+u] if values else -32768
        if h<=120:
            return 0.
        # All four touching cell centers must be inside the FWC mask.
        # In particular, class 80 is a valid mapped cell.
        for j in (y-1,y):
            for i in (x-1,x):
                cells = cover(i//16,j//16)
                if not cells or cells[(j%16)*16+i%16]==0:
                    return 0.
        return (h-120.)*weight(x*3200,y*3200)

    def height(x, y):
        # FGround::Z uses two planar triangles, with a NW-SE diagonal.
        u,a = divmod(x,3200)
        v,b = divmod(y,3200)
        i,j = int(u),int(v)
        a,b = a/3200.,b/3200.
        return (node(i,j)*(1.-max(a,b)) + node(i+1,j+1)*min(a,b)
                + ((a-b)*node(i+1,j) if a>b else (b-a)*node(i,j+1)))

    return height


def groups(tile):
    """Yield contiguous ranges and local anchor XY for each card or closure."""
    tris,colors,verts = tile['tris'],tile['colors'],tile['verts']
    assert len(tris)==len(colors)
    face = start = 0
    while face<len(tris):
        if colors[face]=='5C514C':
            # Four support posts precede the first centered horizontal board.
            assert colors[face:face+10]==['5C514C']*8+['FFF4DA']*2
            anchor = start+16
            assert tris[face+8][0]==anchor and verts[anchor][2]==44
            face += 10
            while face<len(tris) and colors[face]!='5C514C':
                face += 1
            end = tris[face][0] if face<len(tris) else len(verts)
            assert (end-start)%4==0
        else:
            # border.picture emits a triangle fan with distinct vertex IDs.
            anchor = start
            assert tris[face][0]==start and verts[start][2] in (-45,0)
            while face<len(tris) and tris[face][0]==start:
                face += 1
            end = tris[face-1][2]+1
            assert end-start in (3,5,6)
        a,b = verts[anchor:anchor+2]
        yield start,end,(a[0]+b[0])*.5,(a[1]+b[1])*.5
        start = end
    assert start==len(verts)


def base_height(height, a, b):
    """Lowest terrain along a card's lower edge, including interior triangle seams."""
    x,y = a
    u,v = b
    low = min(height(x,y),height(u,v))
    # Piecewise-linear ground can turn only at grid lines or NW-SE diagonals.
    for start,end in ((x,u),(y,v),(x-y,u-v)):
        for k in range(min(start,end)//3200+1, (max(start,end)-1)//3200+1):
            t = (k*3200-start)/(end-start)
            low = min(low,height(x+t*(u-x),y+t*(v-y)))
    return low-8.


def drape(data, elevation_path=ELEVATION):
    result = {}
    path = Path(elevation_path)
    with (path.open('rb') as stream, path.with_name('Cover.pft').open('rb') as cover,
          path.with_name('Border.pft').open('rb') as border):
        height = ground(stream,cover,border)
        for i,t in enumerate(data):
            if t['kind']!='treeline':
                continue
            verts = []
            for first,last,x,y in groups(t):
                lift = height(t['x']+x,t['y']+y)
                verts.extend([a,b,z+lift] for a,b,z in t['verts'][first:last])
                # Each sign starts with four post quads. Only extend their feet,
                # or a card's bottom pair, never the board, lettering or canopy.
                for offset in ((0,4,8,12) if last-first>6 else (0,)):
                    j = first+offset
                    a,b = [(t['x']+u,t['y']+v) for u,v,_ in verts[j:j+2]]
                    base = min(verts[j][2],base_height(height,a,b))
                    verts[j][2] = verts[j+1][2] = base
            result[i] = dict(t,verts=verts)
    return result


if __name__=='__main__':
    import json
    source = json.loads(Path('Saved/PaperFL/edge.json').read_bytes())
    fixed = drape(source)
    signs = cards = lifted = 0
    for i,t in fixed.items():
        before = source[i]['verts']
        after = t['verts']
        assert len(before)==len(after)
        for first,last,_,_ in groups(source[i]):
            if last-first>6:
                signs += 1
            else:
                cards += 1
            dz = after[first+2][2]-before[first+2][2]
            lifted += dz>0
            for j in range(first,last):
                assert before[j][:2]==after[j][:2]
                offset = j-first
                if offset<(16 if last-first>6 else 2) and offset%4<2:
                    assert after[j][2]<=before[j][2]+dz+1e-6
                else:
                    assert abs(after[j][2]-before[j][2]-dz)<1e-6
    print(len(fixed),'treeline tiles,',signs,'closures,',cards,'cards,',lifted,'raised groups')
