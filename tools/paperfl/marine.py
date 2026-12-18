"""Cut-paper sky and South Beach reef. Run offline with python tools/paperfl/marine.py.

Centimetres, +X east, +Y south. Place clouds at the player and reef/fish at sea
level at 25°46.134'N, 80°07.694'W. The county lists 20 ft depth and 9 ft relief.
https://www.miamidade.gov/resources/environment/documents/artificial-reef-catalog.pdf#page=6
https://miamidade.gov/global/environment/reefs/mooring-buoy-locations.page
https://divespots.com/jose-cuervo/
The six stools, dive flag roof, tetrahedrons and habitat types follow descriptions.
Dimensions other than depth and relief, orientation, seabed slopes, individual
organisms and their arrangement are illustrative, not a survey or navigation aid.
"""
import json
from math import cos, radians, sin, tau
from pathlib import Path
from random import Random


class Paper:
    """Each face carries one sRGB swatch. The importer uses clockwise triangles."""

    def __init__(self, kind, z=0):
        self.data = dict(kind=kind, x=0, y=0, z=z, verts=[], tris=[], colors=[])
        self.indices = {}

    def face(self, color, *points):
        ids = []
        for point in points:
            key = tuple(round(q, 3) for q in point)
            if key not in self.indices:
                self.indices[key] = len(self.indices)
                self.data['verts'].append(key)
            ids.append(self.indices[key])
        for i in range(2, len(ids)):
            self.data['tris'].append((ids[0], ids[i], ids[i-1]))
            self.data['colors'].append(color)

    def skirt(self, low, high, *colors):
        for j in range(len(low)):
            self.face(colors[j % len(colors)], low[j-1], low[j], high[j], high[j-1])

    def slab(self, x, y, bottom, w, length, h, side, top):
        def corners(z):
            return [(x + u*w/2, y + v*length/2, z)
                    for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        a, b = corners(bottom), corners(bottom+h)
        self.skirt(a, b, side)
        self.face(top, *b)
        self.face(side, *reversed(a))


def ring(x, y, z, radius, n=9):
    return [(x + radius*cos(tau*i/n), y + radius*sin(tau*i/n), z) for i in range(n)]


def sky():
    paper = Paper('clouds')
    rand = Random(468)

    def card(bearing, elevation):
        a, b = radians(bearing), radians(elevation)
        def point(u, v, depth):
            r = depth*cos(b) - v*sin(b)
            return (r*cos(a)-u*sin(a), r*sin(a)+u*cos(a), depth*sin(b)+v*cos(b))
        return point

    # An off-centre, slightly imperfect double cut keeps the sun legible over blue.
    project = card(-18, 14)
    for radius, depth, lift, color in [(16900, 215000, -420, 'FFBA43'),
                                       (15900, 214800, 0, 'FFE763')]:
        rim = []
        for i in range(42):
            r = radius * rand.uniform(.988, 1.012)
            rim.append(project(r*cos(tau*i/42), r*sin(tau*i/42)+lift, depth))
        paper.face(color, *rim)

    # Heights are angles from the horizon. Widths are centimetres at ~2 km.
    # Use a single cut silhouette per layer so overlapping puffs never flicker.
    for az, elev, width in [
        (-42, 9, 60500), (-30, 24, 45500), (3, 8, 51500), (26, 17, 80600),
        (48, 6, 35500), (72, 22, 71900), (93, 13, 56400), (115, 7, 46700),
        (135, 19, 68200), (168, 10, 71800), (187, 23, 38300), (209, 15, 57600),
        (233, 8, 49600), (249, 17, 57900), (278, 9, 61200), (304, 19, 49400),
        (34, 38, 65600), (149, 43, 83500), (261, 36, 73500), (330, 67, 81400)
    ]:
        project = card(az, elev)
        depth = rand.uniform(181000, 206000)
        lobes = [(-.38, .12, .085), (-.21, .172, rand.uniform(.14, .22)),
                 (rand.uniform(-.09, .09), .22, rand.uniform(.21, .29)),
                 (.22, .165, rand.uniform(.12, .18)), (.4, .1, .073)]
        outline = []
        for i in range(34):
            u = i/33 - .5
            v = max(h*max(0, 1-((u-x)/r)**2)**.5 for x, r, h in lobes)
            outline.append((width*u, width*(.012+v+rand.uniform(-.004, .004)),
                            width*(.078*u*u-.023+rand.uniform(-.003, .003))))
        for color, dx, dy, d in [('C3E8F3', .010, -.018, depth+160), ('FFFEF4', 0, 0, depth)]:
            prev = None
            for u, top, bottom in outline:
                p = project(u+width*dx, bottom+width*dy, d)
                q = project(u+width*dx, top+width*dy, d)
                if prev:
                    paper.face(color, prev[0], p, q, prev[1])
                prev = p, q
    return paper.data


def concrete(paper):
    # The counter faces shore. The relief includes its roof.
    paper.slab(0, 0, 0, 58, 412, 95, '527F81', '8EAC9F')
    paper.slab(0, 0, 95, 86, 438, 15, '426770', 'B6CBB0')
    for y in (-177, -106, -35, 35, 106, 177):
        paper.skirt(ring(-88, y, 0, 16), ring(-88, y, 66, 10), '4F7779', '5A8885')
        seat = ring(-88, y, 77, 22)
        paper.skirt(ring(-88, y, 66, 22), seat, '466D72')
        paper.face('BCD0B4', *seat)
    for y in (-183, 183):
        paper.slab(0, y, 110, 19, 19, 150, '618E87', '749888')
    paper.slab(0, 0, 260, 205, 478, 14.32, '763A43', 'C8504D')
    paper.face('FFF5CE', (-102, 162, 275), (102, -235, 275),
               (102, -162, 275), (-102, 235, 275))
    # A loose arc of open tetrahedrons, with their characteristic triangular windows.
    for index in range(9):
        a = radians((index - 4) * 21)
        x, y = 502*cos(a), 502*sin(a)
        base = [(x+119*cos(a+tau*j/3), y+119*sin(a+tau*j/3), 0) for j in range(3)]
        tip = (x, y, 175 + index%3*34)
        for j in range(3):
            side = [base[j-1], base[j], tip]
            inset = [tuple(.54*p[k] + .46*sum(q[k] for q in side)/3
                           for k in range(3)) for p in side]
            paper.skirt(side, inset, ['76A097', '6F948D', '537F81'][j])
            paper.skirt(inset, [(x+.89*(u-x), y+.89*(v-y), h) for u,v,h in inset],
                        '3F686E')


def reef():
    paper = Paper('reef', -609.6)
    rand = Random(257689)
    # A flared local shelf joins the game's deeper procedural floor.
    edge = ring(0, 0, 0, 1080, 26)
    paper.face('C5C899', *edge)
    for r, z, shade in [(1300,-64,'ABB989'), (1890,-438,'7CA293'),
                        (2800,-1320,'447F83'), (3500,-5500,'226073')]:
        outer = ring(0, 0, z, r, 26)
        paper.skirt(outer, edge, shade)
        edge = outer
    concrete(paper)

    def coral(x, y, r):
        # Lobed stony corals. Dark lower scallops overlap the sunlit caps.
        shades = rand.choice([('B96648', 'F5955C', 'FFBF7C'),
                              ('A68749', 'D3B351', 'F2DA71'),
                              ('B35560', 'E97B75', 'FFA88A')])
        for dx, dy, rel in [(0, 0, .73), (-.4, -.52, .47), (.38, .59, .43)]:
            a, b, s = x+r*dx, y+r*dy, r*rel
            base = ring(a,b,0,s,8)
            mid = ring(a,b,s*.76,s*.92,8)
            crown = ring(a,b,s*1.2,s*.55,8)
            paper.skirt(base, mid, shades[0])
            paper.skirt(mid, crown, shades[1])
            paper.face(shades[2], *crown)

    def sponge(x, y, r):
        for dx, dy, height in [(0, 0, 1.0), (0, -.28, .74), (.24, .17, .57)]:
            a, b, h = x+r*dx, y+r*dy, r*height
            rim = ring(a,b,h,h*.165,8)
            lip = ring(a,b,h,h*.106,8)
            paper.skirt(ring(x+r*dx*.76,y+r*dy*.76,0,h*.115,8), rim, 'A1464E', 'D85D50')
            paper.skirt(rim, lip, 'FFA878')
            paper.face('692E4C', *lip)

    def fan(x, y, r):
        theta = rand.uniform(-1.15, 1.15)
        def tip(u, v):
            return x + r*u*sin(theta), y + r*u*cos(theta), v*r
        def branch(u, v, width, a, b, end, color):
            paper.face(color, tip(u-width,v), tip(u+width,v), tip(a+end,b), tip(a-end,b))
        for i in range(-4,5):
            u = i*.106
            h = 1 - u*u * 1.93 + rand.uniform(-.075, .075)
            branch(0, .14, .036, u, h, .014, '935689')
            for j in (-1,1):
                branch(u*.68, h*.68+.047, .018, u+j*.095, h*.93, .01, 'D385C3')
        branch(0,0,.068,0,.56,.024,'80446C')

    for i in range(31):
        a = i*tau/31
        r = rand.uniform(682, 966)
        x, y = r*cos(a), r*sin(a)
        coral(x,y,rand.uniform(29, 78))
        if i%2:
            fan(x+30,y+57,rand.uniform(83, 139))
        if i%3:
            sponge(x-18,y-57,rand.uniform(48, 82))
    for x, y in [(63, 235), (-33, -251), (252, 70), (211,-256), (47, 410), (-249,-299)]:
        fan(x,y,110)
        coral(x-19,y,52)
        sponge(x-50,y-45,58)
    for i in range(180):
        a, r = rand.random()*tau, rand.uniform(370, 1050)
        x, y = r*cos(a), r*sin(a)
        for j in range(-2, 3):
            h = rand.uniform(11, 37)
            paper.face(rand.choice(('407D66','7DA550','A1C359')),
                       (x-1,y-2,0), (x+2,y+2,0), (x+rand.uniform(-9,9),y+j*8,h))
    return paper.data


def school():
    # Haemulon sciurus, a local species commonly about 14 in long.
    # https://www.floridamuseum.ufl.edu/discover-fish/species-profiles/bluestriped-grunt/
    paper = Paper('fish', -230)
    rand = Random(7654)
    for j in range(22):
        x = rand.uniform(-92, 92)
        y = ((j % 6)-2.5)*61 + rand.uniform(-12, 12)
        z = ((j // 6)-1.5)*35 + rand.uniform(-8, 8) + y*.1
        scale = rand.uniform(.76, 1.12)
        a = rand.uniform(-.35, .35)
        def cut(color, depth, *outline):
            paper.face(color, *((x+scale*(u*sin(a)+depth*cos(a)),
                                 y+scale*(u*cos(a)-depth*sin(a)), z+scale*v)
                                for u,v in outline))
        cut('195573', 0, (-10,0), (-18,6), (-16,0))
        cut('195573', 0, (-10,0), (-16,0), (-18,-6))
        cut('E79B2F', 0, (-9,3), (-5,8), (5,6), (8,3))
        cut('F9C43C', 0, (-10,-2), (0,-6), (9,-5), (18,-1), (15,2),
            (7,5), (0,6), (-10,2))
        for side in (-1, 1):
            for stripe in (-2.1, 0, 2.1):
                cut('378CBD', .19*side, (-9,stripe*.55), (8,stripe),
                    (8,stripe+.84), (-9,stripe*.55+.56))
            cut('FFF8BE', .34*side, (4,0), (-3,-1), (-5,-4), (0,-3))
            for size, color, offset in [(1.93, 'FFFBE4', .24), (1.17, '14334A', .43)]:
                cut(color, side*offset, *((11.1+size*cos(tau*i/9), .86+size*sin(tau*i/9))
                                          for i in range(9)))
    return paper.data


if __name__ == '__main__':
    meshes = [sky(), reef(), school()]
    _, reef_mesh, fish_mesh = meshes
    assert reef_mesh['z'] + max(p[2] for p in reef_mesh['verts']) < (
        fish_mesh['z'] + min(p[2] for p in fish_mesh['verts']))
    for mesh in meshes:
        vertices = mesh['verts']
        assert len(mesh['tris']) == len(mesh['colors'])
        for i, j, k in mesh['tris']:
            a, b, c = vertices[i], vertices[j], vertices[k]
            u = [b[p]-a[p] for p in range(3)]
            v = [c[p]-a[p] for p in range(3)]
            assert any(abs(u[p]*v[p-1]-u[p-1]*v[p]) > .0001 for p in range(3))
        print(mesh['kind'], len(vertices), 'vertices', len(mesh['tris']), 'triangles')
    out = Path(__file__).resolve().parents[2] / 'Saved/PaperFL/marine.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(meshes, separators=(',', ':')), encoding='utf-8')
