"""Quick row counts for the South Florida Overture bbox."""
import duckdb, time
REL = '2026-11-18.0'
BASE = f's3://overturemaps-us-west-2/release/{REL}'
BBOX = "bbox.xmin < -79.90 AND bbox.xmax > -82.90 AND bbox.ymin < 27.69 AND bbox.ymax > 25.10"
con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET geometry_always_xy=true; SET s3_region='us-west-2';")
for name, sql in [
    ('water', f"SELECT count(*) FROM read_parquet('{BASE}/theme=base/type=water/*.parquet') WHERE {BBOX}"),
    ('land_cover', f"SELECT count(*) FROM read_parquet('{BASE}/theme=base/type=land_cover/*.parquet') WHERE {BBOX}"),
    ('buildings', f"SELECT count(*) FROM read_parquet('{BASE}/theme=buildings/type=building/*.parquet') WHERE {BBOX}"),
    ('roads', f"SELECT count(*) FROM read_parquet('{BASE}/theme=transportation/type=segment/*.parquet') WHERE {BBOX} AND subtype='road'"),
]:
    t = time.time()
    n = con.execute(sql).fetchone()[0]
    print(f'{name}: {n:,} rows ({time.time()-t:.1f}s)', flush=True)
