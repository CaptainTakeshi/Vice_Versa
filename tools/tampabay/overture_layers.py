import duckdb, time
REL='2026-11-18.0'; BASE=f's3://overturemaps-us-west-2/release/{REL}'
con=duckdb.connect(); con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET geometry_always_xy=true; SET s3_region='us-west-2';")
def q(sql):
    t=time.time(); r=con.execute(sql).fetchall(); print(f'[{time.time()-t:.1f}s]', str(r)[:1300]); return r
def cond(t): return f"bbox.xmin < -82.12 AND bbox.xmax > -82.88 AND bbox.ymin < 28.26 AND bbox.ymax > 27.69"
print('BASE TYPES', con.execute(f"SELECT DISTINCT regexp_extract(file,'type=([^/]+)/',1) FROM glob('{BASE}/theme=base/*/*.parquet')").fetchall())
print('TRANSPORT TYPES', con.execute(f"SELECT DISTINCT regexp_extract(file,'type=([^/]+)/',1) FROM glob('{BASE}/theme=transportation/*/*.parquet')").fetchall())
for t in ['water','land','land_use','land_cover']:
    try:
        files=con.execute(f"SELECT * FROM glob('{BASE}/theme=base/type={t}/*.parquet')").fetchall()
        if not files: print(t,'no files'); continue
        p=files[0][0]
        cols=[c[0] for c in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{p}')").fetchall()]
        print(t,'files',len(files),'cols',cols[:30])
        q(f"SELECT count(*) FROM read_parquet('{BASE}/theme=base/type={t}/*.parquet') WHERE {cond(t)}")
        if t in ('water','land'):
            q(f"SELECT subtype, class, round(ST_Area(geometry),6) FROM read_parquet('{BASE}/theme=base/type={t}/*.parquet') WHERE bbox.xmin < -82.50 AND bbox.xmax > -82.56 AND bbox.ymin < 28.00 AND bbox.ymax > 27.94 LIMIT 8")
            q(f"SELECT subtype, class, count(*) FROM read_parquet('{BASE}/theme=base/type={t}/*.parquet') WHERE {cond(t)} GROUP BY 1,2 ORDER BY 3 DESC LIMIT 12")
        if t=='land_use':
            q(f"SELECT subtype, class, count(*) FROM read_parquet('{BASE}/theme=base/type={t}/*.parquet') WHERE {cond(t)} GROUP BY 1,2 ORDER BY 3 DESC LIMIT 24")
    except Exception as e: print(t,'ERR',str(e)[:300])
t='segment'
p=con.execute(f"SELECT * FROM glob('{BASE}/theme=transportation/type={t}/*.parquet') LIMIT 1").fetchone()[0]
cols=[c[0] for c in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{p}')").fetchall()]
print(t,'cols',cols[:50])
q(f"SELECT subtype, class, count(*) FROM read_parquet('{BASE}/theme=transportation/type={t}/*.parquet') WHERE {cond(t)} GROUP BY 1,2 ORDER BY 3 DESC LIMIT 28")
q(f"SELECT class, subtype, road_surface, road_flags, speed_limits, round(ST_Length(geometry),5) FROM read_parquet('{BASE}/theme=transportation/type={t}/*.parquet') WHERE bbox.xmin < -82.53 AND bbox.xmax > -82.54 AND bbox.ymin < 27.96 AND bbox.ymax > 27.95 LIMIT 4")
