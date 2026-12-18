"""Sample ESA WorldCover 2021 v200 onto the 32 m Florida terrain cells.

Run from project root after coast.py. Contains modified ESA WorldCover
data (2021), CC BY 4.0. https://doi.org/10.5281/zenodo.7254221
https://creativecommons.org/licenses/by/4.0/
Reprojected to the project's local EPSG:32617 grid, sampled at cell centers,
and clipped to FWC land. Class codes are unchanged. Missing or outside = 0.
"""
import json
import struct
import zlib
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from urllib.request import urlopen

import numpy as np
from PIL import Image

from state_elevation import (ROOT, ORIGIN, TILE, STEP, SIZE, EDGE, INDEX,
                             OUTPUT as TERRAIN, coast_mask, projection)

CACHE = ROOT / 'state' / 'cover'
OUTPUT = TERRAIN.with_name('Cover.pft')
SOURCE = 'https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map'
REGIONS = [(24,81),(24,84),(27,81),(27,84),(27,87),(30,84),(30,87),(30,90)]
PIXELS = 36000
BLOCK = 1024
ACROSS = (PIXELS + BLOCK - 1) // BLOCK


def name(south, west):
    return f'ESA_WorldCover_10m_2021_v200_N{south}W{west:03}_Map.tif'


def metadata(path, south, west):
    # Full COGs are 1.3 billion pixels each. Read just the TIFF directory,
    # then inflate individual 1 MiB tiles as needed, avoiding giant images.
    with Image.open(path) as im:
        tags = im.tag_v2
        assert im.mode == 'P' and im.size == (PIXELS, PIXELS)
        assert tags[33922] == (0,0,0,-west,south+3,0)
        assert np.allclose(tags[33550][:2], 3 / PIXELS)
        keys = {k:v for k,_,_,v in np.array(tags[34735][4:]).reshape(-1,4)}
        assert keys[2048] == 4326 and keys[1025] == 1
        assert tags[259] == 8 and tags[317] == 1 and tags[322] == tags[323] == BLOCK
        offsets, lengths = tags[324], tags[325]
        assert len(offsets) == len(lengths) == ACROSS**2
        assert max(x+y for x,y in zip(offsets,lengths)) <= path.stat().st_size
        return offsets, lengths


def fetch(region):
    path = CACHE / name(*region)
    if path.exists():
        return metadata(path, *region)
    with urlopen(f'{SOURCE}/{path.name}', timeout=120) as stream:
        data = stream.read()
        assert stream.status == 200 and len(data) == int(stream.headers['Content-Length'])
    temp = path.with_suffix('.partial')
    temp.write_bytes(data)
    info = metadata(temp, *region)
    temp.replace(path)
    print('Cached',path.name,len(data),flush=True)
    return info


def download():
    CACHE.mkdir(parents=True,exist_ok=True)
    # Allow only the known WorldCover raster dimensions for this metadata scan.
    limit = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = PIXELS**2
    try:
        with ThreadPoolExecutor(3) as pool:
            return dict(zip(REGIONS,pool.map(fetch, REGIONS)))
    finally:
        Image.MAX_IMAGE_PIXELS = limit


def sample_blocks(sources):
    @lru_cache(maxsize=128)
    def block(region, i):
        offsets, lengths = sources[region]
        with (CACHE / name(*region)).open('rb') as stream:
            stream.seek(offsets[i])
            raw = zlib.decompress(stream.read(lengths[i]))
        return np.frombuffer(raw, np.uint8).reshape(BLOCK, BLOCK)

    def sample(lon, lat):
        # Global pixel coordinates, origin at (0 degrees east, 90 north).
        x = np.floor(lon * (PIXELS // 3)).astype(np.int32)
        y = np.floor((90 - lat) * (PIXELS // 3)).astype(np.int32)
        region = (87 - 3 * (y // PIXELS)) * 100 - 3 * (x // PIXELS)
        x %= PIXELS
        y %= PIXELS
        keys = region * ACROSS**2 + (y // BLOCK) * ACROSS + x // BLOCK
        unique, index = np.unique(keys, return_inverse=True)
        chunks = []
        for key in unique:
            code,i = divmod(int(key), ACROSS**2)
            chunks.append(block(divmod(code,100), i))
        return np.stack(chunks)[index, y % BLOCK, x % BLOCK]

    return sample


def write(grid, corner):
    blocks = grid.reshape(grid.shape[0]//EDGE, EDGE, -1, EDGE).transpose(2,0,1,3)
    x,y = blocks.any(axis=(2,3)).nonzero()
    n = len(x)
    count = EDGE**2
    directory = np.empty(n,dtype=INDEX)
    directory['x'] = x + corner[0]
    directory['y'] = y + corner[1]
    directory['pos'] = 16 + 24*n + np.arange(n)*count
    directory['size'] = directory['count'] = count
    temp = CACHE / 'Cover.pft.partial'
    with temp.open('wb') as out:
        out.write(struct.pack('<4sIII',b'PFC1', SIZE, n, STEP))
        directory.tofile(out)
        for i in range(0,n,16384):
            blocks[x[i:i+16384],y[i:i+16384]].tofile(out)
    assert temp.stat().st_size == 16+n*(24+count)
    with temp.open('rb') as stream:
        assert struct.unpack('<4sIII',stream.read(16)) == (b'PFC1',SIZE,n,STEP)
        assert np.array_equal(directory,np.fromfile(stream,INDEX,n))
        for i in range(0,n,16384):
            values = np.fromfile(stream,np.uint8,16384*count).reshape(-1,EDGE,EDGE)
            assert np.array_equal(values,blocks[x[i:i+16384],y[i:i+16384]])
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    temp.replace(OUTPUT)
    return n


def build():
    sources = download()
    sample = sample_blocks(sources)
    db,xy = projection()
    db.execute('SET threads=3; SET preserve_insertion_order=true')
    origin = xy(*ORIGIN)
    db.fetchall()
    dry = [t for t in json.loads((ROOT/'coast.json').read_bytes()) if t['kind']=='land']
    starts = np.array([(t['x']//100-TILE//2,t['y']//100-TILE//2) for t in dry])
    corner = starts.min(axis=0)//SIZE
    extent = (starts.max(axis=0)+TILE+SIZE-1)//SIZE
    grid = np.zeros(tuple(((extent-corner)*EDGE)[::-1]),dtype=np.uint8)
    totals = np.zeros(256,dtype=np.int64)
    for i,(tile,(west,north)) in enumerate(zip(dry,starts)):
        # The elevation mask samples grid nodes. Shift the shoreline back
        # by half a cell in cm to test cell centers instead.
        tile['verts'] = np.asarray(tile['verts']) - STEP*50
        row,col = coast_mask(tile).nonzero()
        if not len(row):
            continue
        db.register('samples', {'east': origin[0]+west+STEP*(col+.5),
                                'north': origin[1]-north-STEP*(row+.5)})
        geo = db.execute("""
            SELECT ST_X(p) lon, ST_Y(p) lat FROM (
                SELECT ST_Transform(ST_Point(east,north),'EPSG:32617','EPSG:4326') p
                FROM samples)
        """).fetchnumpy()
        db.unregister('samples')
        values = sample(geo['lon'],geo['lat'])
        totals += np.bincount(values,minlength=256)
        ix,iy = np.array([west,north])//STEP - corner*EDGE
        grid[iy+row,ix+col] = values
        if i%20 == 0:
            print(i,'of',len(dry),'cells',totals.sum(),flush=True)
    db.close()
    classes = {int(c):int(totals[c]) for c in totals.nonzero()[0]}
    print(classes,flush=True)
    assert set(classes) <= {0,10,20,30,40,50,60,70,80,90,95,100}
    assert abs(totals.sum()*STEP**2/1e6-143560) < 100
    assert np.count_nonzero(grid) == totals.sum()-totals[0]
    n = write(grid,corner)
    stats = dict(source=SOURCE,rasters=[name(*r) for r in sources],tiles=n,
                 step_m=STEP,land_cells=classes,bytes=OUTPUT.stat().st_size)
    (CACHE/'stats.json').write_text(json.dumps(stats,indent=2))
    print(stats)


if __name__ == '__main__':
    build()
