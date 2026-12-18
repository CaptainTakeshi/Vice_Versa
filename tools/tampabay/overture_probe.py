import duckdb, time, json, sys
REL = '2026-11-18.0'
BASE = f's3://overturemaps-us-west-2/release/{REL}'
# Tampa Bay bbox (lon_min, lat_min, lon_max, lat_max)
BBOX = (-82.88, 27.69, -82.12, 28.26)
con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial;")
con.execute("SET s3_region='us-west-2';")
def q(sql):
    t = time.time()
    r = con.execute(sql).fetchall()
    print(f'[{time.time()-t:.1f}s]', r[:12])
    return r

for theme in ['buildings', 'transportation', 'base', 'places', 'divisions']:
    try:
        paths = con.execute(f"SELECT * FROM glob('{BASE}/theme={theme}/*/*.parquet') LIMIT 5").fetchall()
        print(theme, [p[0].split('/theme=')[1] for p in paths])
    except Exception as e:
        print(theme, 'ERR', str(e)[:180])

# Building columns + count for bbox. Find all type dirs under buildings.
bpaths = [p[0] for p in con.execute(f"SELECT * FROM glob('{BASE}/theme=buildings/*/*.parquet')").fetchall()]
print('building files', len(bpaths), bpaths[:2])
if bpaths:
    print('cols', con.execute(f"DESCRIBE SELECT * FROM read_parquet('{bpaths[0]}')").fetchall()[:30])
    q(f"""SELECT count(*) FROM read_parquet('{BASE}/theme=buildings/type=building/*.parquet')
          WHERE bbox.xmin < {BBOX[2]} AND bbox.xmax > {BBOX[0]} AND bbox.ymin < {BBOX[3]} AND bbox.ymax > {BBOX[1]}""")
    q(f"""SELECT height, num_floors, subtype, class, round(ST_Area(ST_Transform(geometry, 'EPSG:4326','EPSG:3086'))) a
          FROM read_parquet('{BASE}/theme=buildings/type=building/*.parquet')
          WHERE bbox.xmin < -82.50 AND bbox.xmax > -82.51 AND bbox.ymin < 27.97 AND bbox.ymax > 27.96 LIMIT 8""")
