"""Sample USGS 3DEP 1 arc second bare-earth DEM on the Paper Florida grid.

Run from project root after coast.py. Elevations are orthometric metres
(NAVD88 in CONUS), converted to signed cm, without a tidal datum conversion.
https://www.usgs.gov/faqs/what-projection-horizontal-datum-vertical-datum-and-resolution-a-usgs-digital-elevation-model
"""
import json
import struct
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError

import numpy as np
from PIL import Image
import shapely as shp

from coast import ROOT, ORIGIN, TILE, load_land, projection

CACHE = ROOT / 'state' / 'elevation'
OUTPUT = Path('Content/ViceVersa/Geography/Elevation.pft')
SOURCE = 'https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1/TIFF/current'
STEP = 32
SIZE = 512
EDGE = SIZE // STEP
VOID = -32768
INDEX = np.dtype([('x','<i4'),('y','<i4'),('pos','<u8'),('size','<u4'),('count','<u4')])


def source_name(north, west):
    return f'n{north:02}w{west:03}'


def sources(db):
    tree = shp.STRtree(load_land())
    for north in range(25, 33):
        for west in range(80, 89):
            square = shp.box(-west, north-1, 1-west, north).segmentize(.125)
            wkb = db.execute("""
                SELECT ST_AsWKB(ST_Transform(ST_GeomFromWKB(?), 'EPSG:4326', 'EPSG:32617'))
            """, [square.wkb]).fetchone()[0]
            projected = shp.from_wkb(wkb)
            if tree.query(projected.buffer(20), predicate='intersects').size:
                yield source_name(north, west)


def metadata(im):
    scale, origin = im.tag_v2[33550], im.tag_v2[33922]
    assert im.mode == 'F' and abs(scale[0]*3600 - 1) < .001
    assert abs(scale[1]*3600 - 1) < .001 and origin[:2] == (0., 0.)
    entries = np.array(im.tag_v2[34735][4:]).reshape(-1, 4)
    tags = {key: value for key, _, _, value in entries}
    assert tags[2048] == 4269 and tags[1025] == 1, tags
    return origin[3], origin[4], scale[0], scale[1], float(im.tag_v2[42113])


def fetch(name):
    target = CACHE / f'{name}.tif'
    if target.exists():
        with Image.open(target) as im:
            metadata(im)
        return
    try:
        with urlopen(f'{SOURCE}/{name}/USGS_1_{name}.tif', timeout=120) as stream:
            data = stream.read()
            assert len(data) == int(stream.headers.get('Content-Length', len(data)))
            assert data.startswith((b'II', b'MM'))
            temp = target.with_suffix('.partial')
            temp.write_bytes(data)
            with Image.open(temp) as im:
                metadata(im)
                im.load()
            temp.replace(target)
            print(name, len(data), stream.headers.get('Last-Modified'), flush=True)
    except (HTTPError, OSError, AssertionError) as exc:
        print('Source issue', name, repr(exc), flush=True)


def download():
    CACHE.mkdir(parents=True, exist_ok=True)
    db, _ = projection()
    names = list(sources(db))
    db.close()
    print(len(names), names, flush=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(fetch, names))
    missing = [name for name in names if not (CACHE/f'{name}.tif').exists()]
    assert not missing, missing
    return names


def coast_mask(tile):
    """Even-odd scan conversion using only shoreline and tile boundaries."""
    w = TILE // STEP
    coords = np.array(tile['verts'], dtype=np.int64) + TILE*50
    tri = np.asarray(tile['tris'])
    edges = np.stack((tri, np.roll(tri, -1, axis=1)), -1).reshape(-1, 2)
    edges.sort(axis=1)
    unique, counts = np.unique(edges, axis=0, return_counts=True)
    lines = coords[unique[counts % 2 == 1]]
    lines[lines[:,0,1] > lines[:,1,1]] = lines[lines[:,0,1] > lines[:,1,1], ::-1]
    step = STEP * 100
    starts, stops = ((lines[:,:,1]+step-1)//step).T
    count = stops - starts
    index = np.repeat(np.arange(len(count)), count)
    y = starts[index] + np.arange(len(index)) - (count.cumsum()-count)[index]
    (x0,y0),(x1,y1) = lines[index].transpose(1,2,0)
    # Ceiling division assigns coincident endpoints to exactly one side.
    denominator = step*(y1-y0)
    x = (x0*(y1-y0)+(x1-x0)*(y*step-y0)+denominator-1)//denominator
    events = np.zeros((w,w+1), np.uint8)
    np.bitwise_xor.at(events, (y,x), 1)
    parity = events.cumsum(axis=1,dtype=np.uint8) & 1
    assert not parity[:,-1].any()
    return parity[:,:w].astype(bool)


@lru_cache(maxsize=7)
def source(name):
    with Image.open(CACHE/f'{name}.tif') as im:
        return np.array(im), metadata(im)


def sample(name, lon, lat):
    raster, (left,top,dx,dy,nodata) = source(name)
    # GeoTIFF tie points describe the top-left corner of the first pixel.
    u,v = (lon-left)/dx-.5, (top-lat)/dy-.5
    x,y = np.floor(u).astype(np.int32), np.floor(v).astype(np.int32)
    assert x.min() >= 0 and y.min() >= 0
    assert x.max()+1 < raster.shape[1] and y.max()+1 < raster.shape[0]
    u -= x
    v -= y
    num = np.zeros(len(x))
    den = np.zeros(len(x))
    for j,wj in enumerate([1-v,v]):
        for i,wi in enumerate([1-u,u]):
            h = raster[y+j,x+i]
            weight = wi*wj*(h!=nodata)
            num += h*weight
            den += weight
    good = den>0
    z = np.rint(100*num[good]/den[good])
    assert np.all((z>VOID)&(z<32768)), (name,z.min(),z.max())
    cm = np.full(len(x),VOID,dtype='<i2')
    cm[good] = z
    return cm


def elevations(db, origin, west, north, mask):
    result = np.full(mask.shape,VOID,dtype='<i2')
    if not mask.any():
        return result
    # Transform only dry-land grid points using the project PROJ installation.
    row,col = mask.nonzero()
    db.register('samples', {'east': origin[0]+west+STEP*col,
                            'north': origin[1]-north-STEP*row})
    coords = db.execute("""
        SELECT ST_X(p) lon, ST_Y(p) lat FROM (
            SELECT ST_Transform(ST_Point(east,north),'EPSG:32617','EPSG:4269') p
            FROM samples)
    """).fetchnumpy()
    db.unregister('samples')
    lon, lat = coords['lon'], coords['lat']
    keys = ((np.floor(lat)+1)*100-np.floor(lon)).astype(np.int32)
    for key in np.unique(keys):
        keep = keys==key
        result[row[keep],col[keep]] = sample(source_name(*divmod(key,100)),lon[keep],lat[keep])
    return result


def write_grid(grid, corner):
    # All shared edges come from the same grid samples. Tiles containing only
    # water are omitted rather than writing artificial zero-elevation land.
    blocks = np.lib.stride_tricks.sliding_window_view(grid, (EDGE+1,EDGE+1))[::EDGE,::EDGE]
    used = np.empty(blocks.shape[:2],dtype=bool)
    for j, row in enumerate(blocks):
        used[j] = (row != VOID).any(axis=(1,2))
    x,y = used.T.nonzero()
    n = len(x)
    count = (EDGE+1)**2
    directory = np.empty(n,dtype=INDEX)
    directory['x'] = x+corner[0]
    directory['y'] = y+corner[1]
    directory['pos'] = 16+24*n+np.arange(n)*count*2
    directory['size'] = count*2
    directory['count'] = count
    tmp = CACHE/'Elevation.pft.partial'
    with tmp.open('wb') as out:
        out.write(struct.pack('<4sIII',b'PFE1',SIZE,n,STEP))
        directory.tofile(out)
        for i in range(0,n,16384):
            blocks[y[i:i+16384],x[i:i+16384]].tofile(out)
    assert tmp.stat().st_size == 16+n*(24+count*2)
    verify(tmp)
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    tmp.replace(OUTPUT)
    return n


def verify(path):
    with path.open('rb') as f:
        magic,size,n,step = struct.unpack('<4sIII',f.read(16))
        assert (magic,size,step) == (b'PFE1', SIZE, STEP)
        directory = np.fromfile(f,INDEX,n)
    count = (EDGE+1)**2
    assert np.all(directory['count']==count)
    assert np.all(directory['size']==2*count)
    assert np.all(directory['pos']==16+24*n+np.arange(n)*count*2)
    samples = np.memmap(path,'<i2','r',offset=16+24*n,shape=(n,EDGE+1,EDGE+1))
    x,y = directory['x'],directory['y']
    index = np.full((np.ptp(y)+3,np.ptp(x)+3),-1,dtype=np.int32)
    j,i = y-y.min()+1,x-x.min()+1
    index[j,i] = np.arange(n)
    assert np.count_nonzero(index>=0)==n
    for neighbour,a,b in [(index[j,i+1],samples[:,:,-1],samples[:,:,0]),
                          (index[j+1,i],samples[:,-1,:],samples[:,0,:])]:
        keep = neighbour>=0
        assert np.array_equal(a[keep],b[neighbour[keep]])
    db,xy = projection()
    origin = xy(*ORIGIN)
    for lon,lat,wet in [(*ORIGIN,False),(-80.1306469,25.7803806,False),
                       (-81.802,24.556,False),(-81.378,28.538,False),
                       (-86.281,30.988,False),(-80.12823,25.7689,True),
                       (-80.803,26.979,True),(-85.,26.,True)]:
        gx,gy = np.rint((xy(lon,lat)-origin)*[1,-1]/STEP).astype(int)
        k = index[gy//EDGE-y.min()+1,gx//EDGE-x.min()+1]
        z = samples[k,gy%EDGE,gx%EDGE] if k>=0 else VOID
        assert (z==VOID)==wet, (lon,lat,z)
        print('Probe',lon,lat,'water' if wet else f'{z} cm')
    db.close()
    print('Verified directory and all side samples',n,'tiles')


def build():
    names = download()
    db,xy = projection()
    db.execute('SET threads=3; SET preserve_insertion_order=true')
    origin = xy(*ORIGIN)
    db.fetchall()  # Drain the scalar projection before DuckDB 2 registers arrays.
    dry = [t for t in json.loads((ROOT/'coast.json').read_bytes()) if t['kind']=='land']
    starts = np.array([(t['x']//100-TILE//2, t['y']//100-TILE//2) for t in dry])
    corner = starts.min(axis=0)//SIZE - 1
    extent = (starts.max(axis=0)+TILE)//SIZE + 2
    grid = np.full(tuple(((extent-corner)*EDGE+1)[::-1]),VOID,dtype='<i2')
    samples = voids = 0
    for i,(tile,(west,north)) in enumerate(zip(dry,starts)):
        mask = coast_mask(tile)
        values = elevations(db,origin,int(west),int(north),mask)
        ix,iy = np.array([west,north])//STEP - corner*EDGE
        grid[iy:iy+values.shape[0],ix:ix+values.shape[1]] = values
        samples += int(mask.sum())
        voids += int(np.count_nonzero(mask & (values == VOID)))
        if i%10==0:
            print(i, 'of',len(dry),'land samples',samples,'voids',voids,flush=True)
    assert abs(samples * STEP**2 / 1e6 - 143560) < 100
    assert voids < samples*.01
    source.cache_clear()
    db.close()
    n = write_grid(grid,corner)
    stats = dict(source=SOURCE,rasters=names,step_m=STEP,tiles=n,
                 land_samples=samples,land_voids=voids,max_cm=int(grid.max()),bytes=OUTPUT.stat().st_size)
    (CACHE/'stats.json').write_text(json.dumps(stats,indent=2))
    print(stats)


if __name__ == '__main__':
    build()
