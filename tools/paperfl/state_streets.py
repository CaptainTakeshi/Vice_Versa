"""Florida transport for Paper Florida. Run from the project root after coast.py and cover.py.

© OpenStreetMap contributors, Overture Maps Foundation, ODbL. Release 2026-12-16.0.
https://www.openstreetmap.org/copyright and https://docs.overturemaps.org/attribution/
https://docs.overturemaps.org/guides/transportation/segments-and-connectors/
The urban filter uses the project's ESA WorldCover 2021 overlay and Census state boundary.
Width defaults use the local district conventions when the source has no width rule.

PFS1 uses little-endian structs. <4sIII magic, tile metres, tile count, reserved.
Per tile <iiQII indices east/south, file offset, byte and line counts.
Per line <HHBB full cm width, vertex count, kind, flags then <ii local cm pairs.
Kinds 0 roadway, 1 walk/path, 2 crossing, 3 cycle, 4 highway. Flags 1 bridge, 2 tunnel,
4 inferred sidewalk underlay, 128 level present (bits 3–6 hold signed level + 5).
Levels describe stacking order, not measured height.
"""
import bisect
import json
import math
import struct
from collections import Counter, defaultdict
from pathlib import Path

import duckdb
import numpy as np
import shapely as shp

from cities import CENTERS, RADIUS, S3
from streets import BBOX, ORIGIN, projected

ROOT = Path('Saved/PaperFL')
CACHE = ROOT / 'state/streets'
SOURCE = CACHE / 'fl_roads.parquet'
DEST = Path('Content/ViceVersa/Geography/Streets.pft')
GRID = 51200
HEADER, INDEX, LINE = map(struct.Struct, ('<4sIII', '<iiQII', '<HHBB'))
WIDTH = dict(motorway=1000, trunk=1000, primary=900, secondary=800, tertiary=760,
             residential=640, living_street=500, service=400, track=320, path=180,
             footway=208, cycleway=230, pedestrian=360, steps=180, bridleway=240)
WALK = ('footway','path','pedestrian','steps','bridleway')
URBAN = ('residential','living_street','primary','secondary','tertiary')
INACTIVE = {'is_indoor','is_abandoned','is_under_construction','is_disused'}


def sources():
    CACHE.mkdir(parents=True, exist_ok=True)
    db = duckdb.connect()
    db.execute("LOAD spatial; SET threads=5; SET memory_limit='3GB'; SET preserve_insertion_order=false")
    if not SOURCE.exists():
        db.execute("LOAD httpfs; SET s3_region='us-west-2'")
        temp = CACHE / 'download.parquet'
        db.execute(f"""COPY (SELECT hash(id) AS key_id,class,subclass,subclass_rules,
            road_flags,width_rules,level_rules,ST_AsWKB(ST_Transform(geometry,
            'EPSG:4326','EPSG:32617',always_xy:=true)) AS shape
            FROM read_parquet('{S3}/theme=transportation/type=segment/*.parquet')
            WHERE subtype='road' AND bbox.xmin<-79.95 AND bbox.xmax>-87.68
              AND bbox.ymin<31.02 AND bbox.ymax>24.36)
            TO '{temp}' (FORMAT parquet,COMPRESSION zstd,ROW_GROUP_SIZE 32000)""")
        temp.replace(SOURCE)
    db.execute(f"CREATE VIEW roads AS SELECT * FROM '{SOURCE}'")
    return db


def area(db):
    features = json.loads((ROOT / 'fwc/states.geojson').read_bytes())['features']
    state = next(shp.from_geojson(json.dumps(f['geometry'])) for f in features
                 if f['properties']['STUSAB']=='FL')
    origin, *cities = projected(db,[ORIGIN,*CENTERS.values()])
    south = shp.Polygon(projected(db, shp.box(*BBOX).exterior.coords))
    districts = [south]+[shp.box(x-RADIUS,y-RADIUS,x+RADIUS,y+RADIUS) for x,y in cities]
    region = state.difference(shp.union_all(districts))
    assert region.is_valid and all(not region.contains(d.centroid) for d in districts)
    shp.prepare(region)
    return np.asarray(origin), region


def walk_filters(db, origin):
    urban = []
    for t in json.loads((ROOT/'cover.json').read_bytes()):
        idx = np.asarray(t['tris'])[np.asarray(t['colors'])=='BDB7A2']
        if len(idx):
            xy = origin + (np.asarray(t['verts'])[:,:2] + [t['x'], t['y']])*[.01,-.01]
            urban.extend(shp.polygons(xy[idx]))
    assert urban
    paths = db.execute("""SELECT shape FROM roads WHERE class IN ('footway','path','pedestrian')
                           AND subclass IS DISTINCT FROM 'crosswalk'""").fetchall()
    return shp.STRtree(urban), shp.STRtree(shp.from_wkb([bytes(row[0]) for row in paths]))


def spans(points, rules):
    """Scope subclass, width, flags and level to their Overture linear reference ranges."""
    cuts = {0.,1.}
    for options in rules:
        for opt in options or ():
            if opt['between']:
                cuts.update(opt['between'])
    if len(cuts)==2:
        yield points, .5
        return
    lens = [0.]
    for a,b in zip(points,points[1:]):
        lens.append(lens[-1]+math.dist(a,b))
    if not lens[-1]:
        return
    cuts = sorted(cuts)
    start, previous = 0, points[0]
    for lo,hi in zip(cuts,cuts[1:]):
        d = hi*lens[-1]
        end = bisect.bisect_right(lens,d)-1
        if end == len(lens)-1:
            stop = points[end]
        else:
            a,b = points[end:end+2]
            f = (d-lens[end])/(lens[end+1]-lens[end])
            stop = (a[0]+f*(b[0]-a[0]),a[1]+f*(b[1]-a[1]))
        piece = [previous] + points[start+1:end+1]
        if piece[-1] != stop:
            piece.append(stop)
        if len(piece)>=2:
            yield piece,(lo+hi)/2
        start,previous = end,stop


def rule(options, pos, default):
    for opt in options or ():
        r = opt['between']
        if not r or r[0] <= pos < r[1]:
            return opt['value']
    return default


def style(cls, sub, rules, pos):
    subclasses, markers, widths, levels = rules
    sub = rule(subclasses,pos,sub)
    flags = 0
    for opt in markers or ():
        r = opt['between']
        if r and not r[0] <= pos < r[1]:
            continue
        values = opt['values']
        if not INACTIVE.isdisjoint(values):
            return
        flags |= ('is_bridge' in values) | (('is_tunnel' in values)<<1)
        if 'is_link' in values:
            sub = 'link'
    level = rule(levels,pos,None)
    if level is not None:
        assert -5<=level<=10,level
        flags |= 128 | ((level+5)<<3)
    width = rule(widths,pos,None)
    default = 400 if sub=='link' else 180 if sub=='crosswalk' else WIDTH.get(cls,600)
    cm = round(100*width) if width else default
    if sub in ('crosswalk','cycle_crossing'):
        kind = 2
    elif cls in WALK:
        kind = 1
    elif cls=='cycleway':
        kind = 3
    elif cls in ('trunk','motorway') or sub=='link':
        kind = 4
    else:
        kind = 0
    return cm,kind,flags,sub,width is not None


def split(points):
    """Split integer-cm lines at exact tile boundaries with matching rounded endpoints."""
    tile = None
    line = []
    for (x,y),(u,v) in zip(points,points[1:]):
        if x==u and y==v:
            continue
        i,j = x//GRID,y//GRID
        if i==u//GRID and j==v//GRID:
            cuts = [(x,y),(u,v)]
        else:
            hit = []
            for p,q in ((x,u),(y,v)):
                for z in range((min(p,q)//GRID+1)*GRID,max(p,q),GRID):
                    hit.append((z-p)/(q-p))
            cuts = [(x,y)] + [(round(x+h*(u-x)),round(y+h*(v-y))) for h in sorted(hit)] + [(u,v)]
        for a,b in zip(cuts,cuts[1:]):
            if a==b:
                continue
            key = ((a[0]+b[0])//(GRID*2),(a[1]+b[1])//(GRID*2))
            if tile != key or len(line)>=65535:
                if line:
                    yield tile,line
                tile = key
                line = [a[0]-key[0]*GRID,a[1]-key[1]*GRID]
            line.extend((b[0]-key[0]*GRID,b[1]-key[1]*GRID))
    if line:
        yield tile,line


def export(db, origin, region, urban, walks, limit=None):
    buffers = defaultdict(bytearray)
    records, stats = Counter(), Counter()
    query = """SELECT class,subclass,CASE WHEN subclass_rules[1].between IS NOT NULL
               THEN subclass_rules END,road_flags,width_rules,level_rules,shape FROM roads ORDER BY key_id"""
    db.execute(query + (f' LIMIT {limit}' if limit else ''))
    total = 0
    while rows := db.fetchmany(50000):
        lines = shp.from_wkb([bytes(r[-1]) for r in rows])
        contained = shp.covers(region,lines)
        keep = contained.copy()
        keep[~contained] = shp.intersects(region,lines[~contained])
        wants = np.array([r[0] in URBAN and r[1]!='link' for r in rows]) & keep
        centers = shp.line_interpolate_point(lines[wants],.5,normalized=True)
        inferred = np.zeros(len(centers),bool)
        inferred[urban.query(centers,predicate='intersects')[0]] = True
        inferred[walks.query(centers,predicate='dwithin',distance=12)[0]] = False
        wants[wants] = inferred
        coords = shp.get_coordinates(lines)
        ends = np.cumsum(shp.get_num_coordinates(lines))
        cm = np.rint((coords-origin)*[100,-100]).astype(np.int32)
        start = 0
        for n,end in enumerate(ends):
            first,start = start,end
            if not keep[n]:
                continue
            cls,sub,*rules,_ = rows[n]
            if contained[n]:
                xy = cm[first:end].tolist()
            else:
                xy = coords[first:end].tolist()
            used = False
            for pts,pos in spans(xy,rules):
                mode = style(cls,sub,rules,pos)
                if mode is None:
                    stats['inactive_ranges'] += 1
                    continue
                width,kind,flags,detail,known = mode
                if not contained[n]:
                    clipped = shp.get_parts(region.intersection(shp.LineString(pts)))
                    pieces = [np.rint((shp.get_coordinates(q)-origin)*[100,-100]).astype(int).tolist()
                              for q in clipped if q.geom_type=='LineString']
                else:
                    if isinstance(pts[0],tuple) or isinstance(pts[-1],tuple):
                        pts[0],pts[-1] = [[round(x),round(y)] for x,y in (pts[0],pts[-1])]
                    pieces = [pts]
                estimate = wants[n] and kind==0 and not (flags&3)
                emitted = False
                for points in pieces:
                    for tile,flat in split(points):
                        count = len(flat)//2
                        data = buffers[tile]
                        coords_bin = struct.pack(f'<{len(flat)}i',*flat)
                        data.extend(LINE.pack(width,count,kind,flags))
                        data.extend(coords_bin)
                        records[tile] += 1
                        if estimate:
                            data.extend(LINE.pack(width+330,count,1,flags|4))
                            data.extend(coords_bin)
                            records[tile] += 1
                        emitted = used = True
                if emitted:
                    stats['inferred_sidewalk_underlays'] += int(estimate)
                    stats['source_width_ranges'] += int(known)
                    stats['bridge_ranges'] += int(bool(flags&1))
                    stats['tunnel_ranges'] += int(bool(flags&2))
                    stats['level_ranges'] += int(bool(flags&128))
                    category = 'sidewalk' if detail=='sidewalk' else ('road','path','crossing','cycle','highway')[kind]
                    stats[category+'_ranges'] += 1
            stats['source_segments'] += int(used)
        total += len(rows)
        if total % 250000 == 0:
            print('Read',total,'tiles',len(buffers),flush=True)
    stats.update(dict(bbox_segments=total,tiles=len(buffers),records=sum(records.values())))
    return buffers, records, stats


def write(filename, buffers, records):
    keys = sorted(buffers)
    off = HEADER.size+INDEX.size*len(keys)
    with filename.open('wb') as f:
        f.write(HEADER.pack(b'PFS1',GRID//100,len(keys),0))
        for tile in keys:
            size = len(buffers[tile])
            f.write(INDEX.pack(*tile,off,size,records[tile]))
            off += size
        for tile in keys:
            f.write(buffers[tile])
    assert filename.stat().st_size==off


def check(filename):
    with filename.open('rb') as f:
        magic,size,count,res = HEADER.unpack(f.read(HEADER.size))
        assert (magic,size,res)==(b'PFS1',GRID//100,0)
        entries = list(INDEX.iter_unpack(f.read(count*INDEX.size)))
        assert entries and len({e[:2] for e in entries})==count
        for x,y,off,nbytes,n in entries:
            assert f.tell()==off and n>0
            block = f.read(nbytes)
            p = 0
            for _ in range(n):
                width,m,kind,flags = LINE.unpack_from(block,p)
                assert 0<width<=65535 and m>=2 and kind<=4
                assert flags&4==0 or kind==1
                pts = struct.unpack_from(f'<{m*2}i',block,p+LINE.size)
                assert min(pts)>=0 and max(pts)<=GRID,(x,y,pts[:4])
                p += LINE.size+8*m
            assert p==nbytes
        assert not f.read(1)


def main():
    db = sources()
    origin,region = area(db)
    urban,walks = walk_filters(db,origin)
    print('Ready',origin,len(urban.geometries),len(walks.geometries),flush=True)
    buffers,records,stats = export(db,origin,region,urban,walks)
    db.close()
    assert stats['source_segments']>2_000_000 and stats['sidewalk_ranges']>100_000
    work = CACHE/'streets.tmp'
    write(work,buffers,records)
    check(work)
    DEST.parent.mkdir(parents=True,exist_ok=True)
    work.replace(DEST)
    (CACHE/'stats.json').write_text(json.dumps(stats,indent=2))
    print(stats,DEST.stat().st_size)


if __name__=='__main__':
    main()
