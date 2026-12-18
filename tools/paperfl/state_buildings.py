"""Export Overture building footprints for runtime streaming in L_PaperFlorida.

Run from project root after coast.py. © OpenStreetMap contributors, Overture
Maps Foundation. ODbL building theme and upstream attributions:
https://docs.overturemaps.org/attribution/
https://www.openstreetmap.org/copyright
"""
from collections import Counter, defaultdict
import json
from pathlib import Path
from struct import Struct

import numpy as np
import shapely as shp

from cities import CENTERS, RADIUS, S3
from coast import ORIGIN, ROOT, projection
from streets import BBOX

CACHE = ROOT / 'state/buildings'
OUTPUT = Path('Content/ViceVersa/Geography/Buildings.pft')
TILE = 512
CM = TILE*100
HEADER = Struct('<4sIII')
ENTRY = Struct('<iiQII')
RECORD = Struct('<HH')


def cache(db):
    CACHE.mkdir(parents=True, exist_ok=True)
    archive = CACHE / 'overture_20261216.parquet'
    db.execute(f"""SET threads=5; SET memory_limit='3GiB'; SET preserve_insertion_order=false;
                   SET temp_directory='{CACHE}/duck'; SET max_temp_directory_size='512MiB'""")
    if not archive.exists():
        db.execute("LOAD httpfs; SET s3_region='us-west-2'")
        db.execute(f"""COPY (SELECT height::FLOAT AS h, num_floors, subtype, class,
                     ST_AsWKB(ST_Transform(geometry,'EPSG:4326','EPSG:32617',always_xy:=true)) AS shape
                     FROM read_parquet('{S3}/theme=buildings/type=building/*.parquet')
                     WHERE bbox.xmin < -80.015 AND bbox.xmax > -87.650
                     AND bbox.ymin < 31.003 AND bbox.ymax > 24.350
                     AND (bbox.xmax > -84.8 OR bbox.ymax > 29.53)
                     AND (bbox.xmin < -81.0 OR bbox.ymin < 30.0)
                     AND (bbox.xmin < -80.6 OR bbox.ymin < 29.1))
                     TO '{archive}' (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 65000)""")
    return archive


def masks(origin, xy):
    # Work in engine centimetres, using the same coastline as collision.
    pieces = []
    for t in json.loads((ROOT/'coast.json').read_bytes()):
        if t['kind']=='land':
            pts = np.asarray(t['verts'])[t['tris']] + [t['x'],t['y']]
            pieces.append(shp.coverage_union_all(shp.polygons(pts)))
    ground = shp.union_all(pieces)
    districts = []
    for center in CENTERS.values():
        x,y = (xy(*center)-origin)*[100,-100]
        r = RADIUS*100
        districts.append(shp.box(x-r,y-r,x+r,y+r))
    ocean_drive = [xy(x,y) for x,y in shp.box(*BBOX).exterior.coords]
    districts.append(shp.Polygon((np.asarray(ocean_drive)-origin)*[100,-100]))
    reserved = shp.union_all(districts)
    assert ground.is_valid and reserved.is_valid and ground.contains(shp.Point(0,0))
    assert reserved.contains(shp.Point(23796315,24378121))
    shp.prepare(ground)
    shp.prepare(reserved)
    return ground, reserved


def encode(rows, origin, ground, reserved, payload, counts, stats):
    raw, heights, floors, kinds = zip(*rows)
    polygons, src = shp.get_parts(shp.from_wkb(raw), return_index=True)
    ctr = (shp.get_coordinates(shp.centroid(polygons))-origin)*[100,-100]
    assert len(ctr)==len(polygons)
    land = shp.contains_xy(ground,*ctr.T)
    excluded = shp.contains_xy(reserved,*ctr.T)
    keep = land & ~excluded
    stats['source_rows'] += len(rows)
    stats['source_parts'] += len(polygons)
    stats['outside_dry_land'] += int((~land).sum())
    stats['reserved_districts'] += int((land & excluded).sum())
    if not keep.any():
        return
    ctr, src, polygons = ctr[keep], src[keep], polygons[keep]
    tiles = np.floor(ctr/CM).astype(np.int32)
    order = np.lexsort((ctr[:,1],ctr[:,0],tiles[:,1],tiles[:,0]))
    tiles, src, polygons = tiles[order], src[order], polygons[order]
    # PFB1 stores one exterior per record, with the roof spanning any courtyard.
    rings = shp.get_exterior_ring(polygons)
    p, owners = shp.get_coordinates(rings,return_index=True)
    p = np.rint((p-origin)*[100,-100]).astype(np.int32)
    snapped = shp.linearrings(p, indices=owners)
    usable = shp.is_simple(snapped) & shp.is_ring(snapped)
    stats['invalid_after_snapping'] += int((~usable).sum())
    if not usable.any():
        return
    rings, src, tiles, polygons = snapped[usable], src[usable], tiles[usable], polygons[usable]
    stats['courtyard_footprints'] += int((shp.get_num_interior_rings(polygons)>0).sum())
    ccw = shp.is_ccw(rings)
    rings[ccw] = shp.reverse(rings[ccw])
    points, owners = shp.get_coordinates(shp.remove_repeated_points(rings,0),return_index=True)
    # Remove closing point, whose index is implied by the wire format.
    closing = owners != np.roll(owners,-1)
    closing[-1] = True
    owners, points = owners[~closing], points[~closing]
    coords = points.astype(np.int32)-tiles[owners]*CM
    size = np.bincount(owners)
    assert len(size)==len(tiles) and size.min()>=3 and size.max()<=65535
    stats['max_vertices'] = max(stats['max_vertices'],int(size.max()))
    stats['vertices'] += len(coords)
    # Same fallback policy as cities.py. Estimate only when no usable source height exists.
    h = np.asarray(heights,dtype=float)[src]
    f = np.asarray(floors,dtype=float)[src]
    kind = np.asarray(kinds,dtype=np.int8)[src]
    measured = (h>=.5) & np.isfinite(h)
    use_floors = ~measured & (f>0)
    stats['source_height'] += int(measured.sum())
    stats['floor_estimate'] += int(use_floors.sum())
    stats['type_estimate'] += int((~measured & ~use_floors).sum())
    default_dm = np.where((kind==1) | (shp.area(polygons)<85),35,np.where(kind==2,105,67))
    dm = np.rint(np.where(measured,h*10,np.where(use_floors,f*33.5,default_dm))).astype(np.int32)
    assert dm.min()>0 and dm.max()<=65535
    # Pack each variable-length record without a Python loop over every footprint.
    words = np.empty(len(size)+2*len(owners),dtype='<u4')
    offsets = np.cumsum(1+size*2)
    starts = offsets-(1+size*2)
    words[starts] = dm | (size<<16)
    idx = np.arange(len(points))*2 + owners + 1
    words[idx] = coords[:,0]
    words[idx+1] = coords[:,1]
    changes = np.flatnonzero(np.any(tiles[1:]!=tiles[:-1],axis=1))+1
    group = np.r_[0,changes,len(tiles)]
    for i,j in zip(group,group[1:]):
        key = tuple(tiles[i].tolist())
        payload[key].extend(words[starts[i]:offsets[j-1]].tobytes())
        counts[key] += int(j-i)


def build():
    db, xy = projection()
    archive = cache(db)
    origin = xy(*ORIGIN)
    ground, reserved = masks(origin,xy)
    stats, counts = Counter(), Counter()
    payload = defaultdict(bytearray)
    result = db.execute(f"""SELECT shape, h, num_floors,
        CASE WHEN class IN ('shed','roof','garage') THEN 1
        WHEN coalesce(class,subtype) IN ('apartments','hotel','office') THEN 2 ELSE 0 END
        FROM '{archive}'""")
    while rows := result.fetchmany(65536):
        encode(rows,origin,ground,reserved,payload,counts,stats)
        if stats['source_rows']%524288 == 0:
            print('Processed', stats['source_rows'],'kept',counts.total(),flush=True)
    db.close()
    assert counts.total()==stats['source_height']+stats['floor_estimate']+stats['type_estimate']
    assert stats['source_parts']==counts.total()+stats['outside_dry_land']+stats['reserved_districts']+stats['invalid_after_snapping']
    stats.update({'tiles':len(payload),'records':counts.total(),'max_records_per_tile':max(counts.values())})
    offset = HEADER.size+len(payload)*ENTRY.size
    entries = []
    for tile in sorted(payload):
        n = len(payload[tile])
        entries.append(ENTRY.pack(*tile,offset,n,counts[tile]))
        offset += n
    assert offset==HEADER.size+ENTRY.size*len(payload)+4*counts.total()+8*stats['vertices']
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    with OUTPUT.open('xb') as stream:
        stream.write(HEADER.pack(b'PFB1',TILE,len(payload),0))
        stream.writelines(entries)
        for tile in sorted(payload):
            stream.write(payload[tile])
    assert OUTPUT.stat().st_size == offset
    stats['bytes'] = offset
    (CACHE/'stats.json').write_text(json.dumps(stats,indent=2))
    print(stats,flush=True)


def verify():
    """Check directory continuity, record extents and clockwise XY orientation."""
    # Saved/ is local. A checkout with the LFS payload can validate itself.
    report = CACHE/'stats.json'
    meta = json.loads(report.read_text()) if report.is_file() else None
    with OUTPUT.open('rb') as stream:
        magic, size, tiles, reserved = HEADER.unpack(stream.read(HEADER.size))
        assert (magic,size,reserved)==(b'PFB1',TILE,0), 'Expected Buildings.pft data. Check Git LFS.'
        assert 0 < tiles <= (OUTPUT.stat().st_size-HEADER.size)//ENTRY.size
        directory = list(ENTRY.iter_unpack(stream.read(tiles*ENTRY.size)))
        assert len(directory)==tiles
        assert [(i,j) for i,j,*_ in directory] == sorted({(i,j) for i,j,*_ in directory})
        records = sum(e[-1] for e in directory)
        if meta is not None:
            assert (tiles, records) == (meta['tiles'], meta['records'])
        max_vertices = meta['max_vertices'] if meta is not None else 65535
        vertices = 0
        for start in range(0,len(directory),2048):
            group = directory[start:start+2048]
            begin = stream.tell()
            data = stream.read(sum(e[3] for e in group))
            pos, heads = 0, []
            for _,_,offset,size,count in group:
                assert offset == begin+pos and count>0
                for _ in range(count):
                    h,n = RECORD.unpack_from(data,pos)
                    assert 0 < h and 3 <= n <= max_vertices
                    heads.append(pos//4)
                    pos += 4+n*8
                assert begin+pos == offset+size
            assert pos == len(data)
            pts = np.delete(np.frombuffer(data,'<i4'),heads).reshape(-1,2).astype(np.int64)
            first = (np.asarray(heads)-np.arange(len(heads)))//2
            following = np.roll(pts,-1,axis=0)
            following[np.roll(first,-1)-1] = pts[first]
            assert not np.all(following==pts,axis=1).any()
            cross = pts[:,0]*following[:,1] - pts[:,1]*following[:,0]
            assert (np.add.reduceat(cross,first)<0).all()
            vertices += len(pts)
        assert not stream.read(1)
        if meta is not None:
            assert vertices==meta['vertices']
    print('Verified',records,'building exteriors in',tiles,'tiles')


if __name__=='__main__':
    if not OUTPUT.exists():
        build()
    verify()
