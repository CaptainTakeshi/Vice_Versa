"""Extend the Florida DEM onto the north backdrop, confined to coast.py buffers.

Run after state_elevation and state_cover. Border.pft is a sparse PFE1 override.
Apply its non-void raw cm after the four-cell coastal mask, before subtracting
120 cm and multiplying by DistrictWeight. The extrapolation is scenery.
"""
import json
import struct
from pathlib import Path

import numpy as np

from state_elevation import ROOT, TILE, OUTPUT as DEM, INDEX, EDGE, STEP, SIZE, VOID, coast_mask

OUTPUT = DEM.with_name('Border.pft')
RADIUS = 8  # 32 m nodes. Hold the nearest dry height for 96 m, fade to flat by 256 m.


def read(path, cover=False):
    with path.open('rb') as f:
        magic,size,n,step = struct.unpack('<4sIII',f.read(16))
        assert (magic,size,step)==(b'PFC1' if cover else b'PFE1',SIZE,STEP)
        index = np.fromfile(f,INDEX,n)
    dtype = np.dtype('u1' if cover else '<i2')
    width = EDGE if cover else EDGE+1
    length = width**2*dtype.itemsize
    assert np.all(index['size']==length) and np.all(index['count']==width**2)
    assert np.all(index['pos']==16+24*n+length*np.arange(n))
    assert path.stat().st_size==16+n*(24+length)
    return index,np.memmap(path,dtype,'r',offset=16+24*n,shape=(n,width,width))


def region(path, corner, shape, cover=False):
    index,data = read(path,cover)
    values = np.full(shape,0 if cover else VOID,dtype=data.dtype)
    blocks = values.reshape(shape[0]//EDGE, EDGE, -1, EDGE).transpose(0,2,1,3)
    x,y = index['x']-corner[0],index['y']-corner[1]
    valid = (x>=0)&(x<blocks.shape[1])&(y>=0)&(y<blocks.shape[0])
    blocks[y[valid],x[valid]] = data[valid,:EDGE,:EDGE]
    return values


def four(cells):
    result = np.zeros_like(cells,dtype=bool)
    result[1:,1:] = cells[1:,1:] & cells[:-1,1:] & cells[1:,:-1] & cells[:-1,:-1]
    return result


def extend():
    tiles = [t for t in json.loads((ROOT/'coast.json').read_bytes()) if t['kind']=='buffer']
    starts = np.array([(t['x']//100-TILE//2,t['y']//100-TILE//2) for t in tiles])
    corner = starts.min(axis=0)//SIZE-1
    end = (starts.max(axis=0)+TILE)//SIZE+2
    shape = tuple(((end-corner)*EDGE)[::-1])
    dem = region(DEM,corner,shape)
    cells = region(DEM.with_name('Cover.pft'),corner,shape,True)!=0
    inland = four(cells)
    buffer = np.zeros(shape,dtype=bool)
    for tile,(west,north) in zip(tiles,starts):
        x,y = np.array([west,north])//STEP-corner*EDGE
        area = np.s_[y:y+TILE//STEP,x:x+TILE//STEP]
        buffer[area] = coast_mask(tile)
        cells[area] |= coast_mask(dict(tile,verts=np.asarray(tile['verts'])-STEP*50))
    safe = four(cells)
    del cells
    # Restore only nodes suppressed at the join, where the missing neighboring
    # land-cover cells all lie on actual backdrop mesh. Keep water edges flat.
    restore = safe & ~inland & (dem>120)
    del inland
    out = np.full(shape,VOID,dtype='<i2')
    out[restore] = dem[restore]
    print('Restored seam nodes',np.count_nonzero(restore),flush=True)
    del restore

    # Limit the exact nearest-neighbor search to a narrow strip. A path of
    # adjacent land/buffer nodes must exist, so detached islands stay flat.
    reach = dem!=VOID
    for _ in range(RADIUS-1):
        wider = reach.copy()
        wider[:,1:] |= reach[:,:-1]
        wider[:,:-1] |= reach[:,1:]
        reach = wider.copy()
        reach[1:] |= wider[:-1]
        reach[:-1] |= wider[1:]
        reach &= buffer | (dem!=VOID)
    y,x = (buffer & safe & reach & (dem==VOID)).nonzero()
    del wider,reach,safe,buffer
    offsets = sorted((i*i+j*j,j,i) for j in range(1-RADIUS,RADIUS)
                     for i in range(1-RADIUS,RADIUS) if 0<i*i+j*j<RADIUS**2)
    for d2,j,i in offsets:
        h = dem[y+j,x+i]
        found = h!=VOID
        use = h>120
        t = max(0.,(d2**.5-3)/(RADIUS-3))
        scale = 1-t*t*(3-2*t)
        out[y[use],x[use]] = np.rint(120.+(h[use]-120.)*scale)
        y,x = y[~found],x[~found]
    return out,corner


def build():
    out,corner = extend()
    # The padding above ensures that every shared edge appears in both tiles.
    blocks = np.lib.stride_tricks.sliding_window_view(out,(EDGE+1,EDGE+1))[::EDGE,::EDGE]
    used = np.empty(blocks.shape[:2],dtype=bool)
    for j,row in enumerate(blocks):
        used[j] = (row!=VOID).any(axis=(1,2))
    x,y = used.T.nonzero()
    n = len(x)
    assert 0<n<8000
    index = np.empty(n,dtype=INDEX)
    index['x'],index['y'] = x+corner[0],y+corner[1]
    index['pos'] = 16+24*n+578*np.arange(n)
    index['size'],index['count'] = 578,289
    temp = OUTPUT.with_suffix('.pft.partial')
    payload = blocks[y,x]
    with temp.open('wb') as f:
        f.write(struct.pack('<4sIII',b'PFE1',SIZE,n,STEP))
        index.tofile(f)
        payload.tofile(f)
    saved,values = read(temp)
    assert np.array_equal(index,saved) and np.array_equal(values,payload)
    del values
    temp.replace(OUTPUT)
    print('Border tiles',n,'distinct nodes',np.count_nonzero(out!=VOID),'bytes',OUTPUT.stat().st_size)


if __name__=='__main__':
    build()
