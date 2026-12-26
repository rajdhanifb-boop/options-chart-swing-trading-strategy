import pandas as pd, numpy as np, sys
df=pd.read_parquet(sys.argv[1]); df['net']=df.pnl-df.charges
df['year']=pd.to_datetime(df.date).dt.year
def stats(g):
    d=g.groupby('date').net.sum().sort_index(); eq=d.cumsum(); dd=(eq-eq.cummax()).min()
    traded=g[g.trades>0]
    return pd.Series({'net_L':d.sum()/1e5,'gross_L':g.pnl.sum()/1e5,'chg_L':g.charges.sum()/1e5,
      'win%':100*(d[d!=0]>0).mean(),'worst_day_k':d.min()/1e3,'best_day_k':d.max()/1e3,'maxDD_L':dd/1e5,
      'trades':int(g.trades.sum()),'yrs+':int((g.groupby('year').net.sum()>0).sum())})
pd.set_option('display.width',250); pd.set_option('display.max_rows',500)
for cfg,gc in df.groupby('cfg'):
    print('=====',cfg)
    t=gc.groupby(['typ','mny','tf']).apply(stats,include_groups=False).round(1)
    t.index=t.index.set_levels([['CE','PE'],['ATM','OTM1','OTM2'],t.index.levels[2]]) if False else t.index
    print(t.to_string())
    print('-- CE+PE combined, by moneyness x tf: net lakh')
    print((gc.groupby(['mny','tf']).net.sum()/1e5).unstack('tf').round(1).to_string())
