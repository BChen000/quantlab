import os, sys, polars as pl
A=sys.argv[1]+'/data/prices/'; U=sys.argv[2]+'/price/'; OUT=sys.argv[3]; CUT=pl.date(2023,1,1)
parts=[]; seen=set()
for src,d in (('alm',A),('uw',U)):
    for f in sorted(os.listdir(d)):
        if not f.endswith('.csv'): continue
        t=f[:-4]
        if t in seen: continue
        try:
            if src=='alm': x=pl.read_csv(d+f,columns=['date','open','close','adj_close','volume'],schema_overrides={c:pl.Float64 for c in('open','close','adj_close','volume')},ignore_errors=True).rename({'date':'d'})
            else: x=pl.read_csv(d+f,columns=['Date','Open','Close','Volume'],schema_overrides={c:pl.Float64 for c in('Open','Close','Volume')},ignore_errors=True).rename({'Date':'d','Open':'open','Close':'close','Volume':'volume'}).with_columns(pl.col('close').alias('adj_close'))
        except Exception: continue
        x=x.with_columns(pl.col('d').cast(pl.String).str.slice(0,10).str.to_date(strict=False)).filter((pl.col('d')<CUT)&(pl.col('d')>=pl.date(2003,1,1))).drop_nulls()
        if x.height<120: continue
        seen.add(t); parts.append(x.select('d','open','close','adj_close','volume').with_columns(pl.lit(t).alias('t'),pl.lit(src).alias('src')))
p=pl.concat(parts); assert p['d'].max()<__import__('datetime').date(2023,1,1)
p.write_parquet(OUT); print(p.height,p['t'].n_unique(),p['d'].max(),p.group_by('src').agg(pl.col('t').n_unique()).to_dicts())
