import zipfile, glob, polars as pl, sys; from multiprocessing import Pool
B='Assets Liabilities InventoryNet AccountsReceivableNetCurrent StockholdersEquity StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest CashAndCashEquivalentsAtCarryingValue LongTermDebt LongTermDebtNoncurrent Goodwill AssetsCurrent LiabilitiesCurrent'.split()
F='GrossProfit CostOfRevenue CostOfGoodsAndServicesSold CostOfGoodsSold ResearchAndDevelopmentExpense IncomeTaxExpenseBenefit PaymentsToAcquirePropertyPlantAndEquipment SellingGeneralAndAdministrativeExpense Revenues SalesRevenueNet RevenueFromContractWithCustomerExcludingAssessedTax InterestExpense DepreciationDepletionAndAmortization ShareBasedCompensation'.split()
K={t.encode():t for t in B+F}; BS=set(B)
def one(f):
    z=zipfile.ZipFile(f); s=pl.read_csv(z.read('sub.txt'),separator='\t',quote_char=None,infer_schema_length=0,columns=['adsh','cik','form','period','filed'],truncate_ragged_lines=True,encoding='utf8-lossy').filter(pl.col('form').is_in(['10-K','10-Q'])); P=dict(zip(s['adsh'].to_list(),s['period'].to_list())); R=[]
    with z.open('num.txt') as h:
        hd=h.readline().decode().rstrip('\n').split('\t'); a,t,d,q,v=(hd.index(k) for k in ('adsh','tag','ddate','qtrs','value')); ic=[hd.index(k) for k in ('coreg','segments') if k in hd]
        for l in h:
            r=l.split(b'\t')
            if r[t] not in K or any(r[k] for k in ic): continue
            ad=r[a].decode(); p=P.get(ad)
            if not p: continue
            dd=r[d].decode(); g=K[r[t]]; Q=r[q].decode()
            if g in BS:
                if Q!='0' or dd!=p: continue
                w=0
            else:
                if Q not in('1','4'): continue
                w=0 if dd==p else (1 if dd[:4]==str(int(p[:4])-1) and abs(int(dd[4:6])-int(p[4:6]))<=1 else -1)
                if w<0: continue
            try: R.append((ad,g,int(Q),w,float(r[v])))
            except ValueError: pass
    x=pl.DataFrame(R,schema=['adsh','tag','q','prev','v'],orient='row').unique(['adsh','tag','q','prev'],keep='first').join(s.select('adsh',pl.col('cik').cast(pl.Int64),'form','period','filed'),on='adsh'); x.write_parquet('/home/claude/sec/x16_'+f.split('/')[-1][:-4]+'.parquet'); return f[-10:],x.height
if __name__=='__main__':
    with Pool(2) as p:
        for r in p.imap_unordered(one,sorted(glob.glob('/home/claude/sec/fs/*.zip'))): print(r,flush=True)
    print('DONE')
