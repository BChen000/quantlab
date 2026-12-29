import polars as pl, glob, datetime as dt
O='/home/claude/work/dolt/'
p=pl.concat([pl.read_csv(f,schema_overrides={'open':pl.Float64,'high':pl.Float64,'low':pl.Float64,'close':pl.Float64,'volume':pl.Int64}).with_columns(pl.col('date').str.to_date()) for f in sorted(glob.glob(O+'o20*.csv'))]).rename({'date':'d','act_symbol':'t'})
assert p['d'].max()<=dt.date(2022,12,30)
p=p.sort('t','d'); p.write_parquet(O+'ohlcv.parquet'); print(p.height,p['t'].n_unique(),p['d'].min(),p['d'].max())
g=p.group_by('t').agg(pl.col('d').min().alias('a'),pl.col('d').max().alias('b'))
for y in range(2011,2023):
    act=p.filter((pl.col('d')>=dt.date(y,6,1))&(pl.col('d')<=dt.date(y,6,30)))['t'].unique(); e=g.filter(pl.col('t').is_in(act.implode()))
    print(y,'trading in June',len(act),'gone by end 2022',e.filter(pl.col('b')<dt.date(2022,12,1)).height,'last seen that same year',e.filter(pl.col('b').dt.year()==y).height)
