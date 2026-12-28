"""Swing-break option-selling backtest on the option's own chart (Nifty weekly options).
Rules (base):
 - Swing low/high = candle whose low/high is beyond K candles on each side (K=2), known only after K more candles close.
 - Candle CLOSES below latest unused swing low -> sell next size in sequence (5,4,3,2,1), max 15 lots.
 - Each entry hedged: buy same-type further-OTM option whose premium is closest to 10% of sold premium, same lots.
 - Candle CLOSES above latest swing high -> exit everything (sold + hedges). Then wait for a NEW swing low.
 - STOP LOSS RULE: no sale (first or add-on) without a stop loss that sits ABOVE the selling price. No such stop -> no trade.
   The stop is hit only when a candle of the SAME timeframe as the trade CLOSES above it (a spike above it does not count).
 - Intraday: no new entry after 15:00, everything squared off at 15:15.
"""
import pandas as pd, numpy as np, sys, json
import pyarrow.parquet as pq
from multiprocessing import Pool
import os
S=os.path.dirname(os.path.abspath(__file__))
LOT=65
NMIN=361            # 09:15 .. 15:15
LAST_ENTRY=345      # 15:00

SLIP=0.005
def cost(price,lots,side):
    val=price*lots*LOT
    brk=20.0; exch=0.000353*val
    stt=0.001*val if side=='S' else 0.0
    stamp=0.00003*val if side=='B' else 0.0
    gst=0.18*(brk+exch)
    slip=max(0.05,SLIP*price)*lots*LOT
    return brk+exch+stt+stamp+gst+slip

def build_day(g):
    base=pd.Timestamp(g.date.iloc[0])+pd.Timedelta(hours=9,minutes=15)
    mi=((g.t-base).dt.total_seconds()//60).astype(int).values
    g=g.assign(m=mi); g=g[(g.m>=0)&(g.m<NMIN)]
    if g.empty or g.m.min()>1: return None
    out={}
    sp=np.full(NMIN,np.nan); s=g.groupby('m').spot.first(); sp[s.index.values]=s.values
    out['spot']=pd.Series(sp).ffill().bfill().values
    for typ in ('CE','PE'):
        gg=g[g.typ==typ]
        if gg.empty: return None
        ks=np.sort(gg.k.unique()); kidx={k:i for i,k in enumerate(ks)}
        arr={}
        for c in ('open','high','low','close'):
            a=np.full((NMIN,len(ks)),np.nan,dtype=np.float64)
            a[gg.m.values,[kidx[k] for k in gg.k.values]]=gg[c].values
            arr[c]=pd.DataFrame(a).ffill().values
        out[typ]=(ks,kidx,arr)
    return out

def check_stop_rule(exit_rule,sl_pts,sl_pct):
    """Refuse to run a variation that could trade without a stop loss."""
    if exit_rule not in ('swing','none'): raise ValueError(f'unknown exit_rule: {exit_rule!r}')
    for name,v in (('sl_pts',sl_pts),('sl_pct',sl_pct)):
        if v is not None and not (np.isfinite(v) and v>0): raise ValueError(f'{name} must be above 0, got {v!r}')
    if exit_rule=='none' and sl_pts is None and sl_pct is None:
        raise ValueError('this variation has no stop loss: use exit_rule "swing", sl_pts or sl_pct')

def stop_level(avg,last_high,exit_rule,sl_pts,sl_pct):
    """Tightest active stop loss for a sold option with average selling price avg. None = no stop available."""
    s=[]
    if exit_rule=='swing' and last_high is not None: s.append(last_high)
    if sl_pts is not None: s.append(avg+sl_pts)
    if sl_pct is not None: s.append(avg*(1+sl_pct))
    return min(s) if s else None

def run_day(o,typ,mny,tf,K=2,sizes=(5,4,3,2,1),hedge_pct=0.10,maxlots=15,sl_pts=None,exit_rule='swing',first_entry=0,slip=0.005,skip_expiry=False,only_expiry=False,sl_pct=None):
    global SLIP; SLIP=slip
    check_stop_rule(exit_rule,sl_pts,sl_pct)
    atm=int(round(o['spot'][0]/50)*50)
    k=atm+(50 if typ=='CE' else -50)*mny
    ks,kidx,A=o[typ]
    if k not in kidx: return None
    ci=kidx[k]; C=A['close']
    if np.isnan(C[:3,ci]).all(): return None
    # resample to tf-minute candles
    nb=(NMIN+tf-1)//tf
    hi=np.empty(nb); lo=np.empty(nb); cl=np.empty(nb); bend=np.empty(nb,dtype=int)
    for b in range(nb):
        a=b*tf; e=min(a+tf,NMIN)
        hi[b]=np.nanmax(A['high'][a:e,ci]); lo[b]=np.nanmin(A['low'][a:e,ci]); cl[b]=C[e-1,ci]; bend[b]=e-1
    if np.isnan(cl).any():
        return None
    lastSL=None; lastSL_b=-1; lastSH=None
    pos=[]; used=-1; level=0; pnl=0.0; ch=0.0; trades=0; maxheld=0; gross_sold=0.0
    def close_all(m):
        nonlocal pnl,ch,pos,level
        for lots,sp,hc,hp in pos:
            px=C[m,ci]
            pnl+=(sp-px)*lots*LOT; ch+=cost(px,lots,'B')
            if hc is not None:
                hpx=C[m,hc]
                if np.isnan(hpx): hpx=0.05
                pnl+=(hpx-hp)*lots*LOT; ch+=cost(hpx,lots,'S')
        pos=[]; level=0
    for j in range(nb):
        m=bend[j]
        i=j-K
        if i>=K:
            if lo[i]<lo[i-K:i].min() and lo[i]<=lo[i+1:j+1].min(): lastSL=lo[i]; lastSL_b=j
            if hi[i]>hi[i-K:i].max() and hi[i]>=hi[i+1:j+1].max(): lastSH=hi[i]
        held=sum(p[0] for p in pos)
        if held:
            avg=sum(p[0]*p[1] for p in pos)/held
            stop=stop_level(avg,lastSH,exit_rule,sl_pts,sl_pct)
            if cl[j]>stop:     # cl[j] = close of the trade's own timeframe candle
                close_all(m); trades+=1; used=j; continue
        if lastSL is not None and lastSL_b>used and cl[j]<lastSL and level<len(sizes) and first_entry<=m<=LAST_ENTRY:
            lots=min(sizes[level],maxlots-held)
            sp=C[m,ci]
            stop=stop_level((sum(p[0]*p[1] for p in pos)+lots*sp)/(held+lots),lastSH,exit_rule,sl_pts,sl_pct) if lots>0 else None
            if stop is not None and stop>sp:     # no valid stop loss -> no trade
                hc=None; hp=0.0
                if hedge_pct:
                    row=C[m]; sel=(ks>k) if typ=='CE' else (ks<k)
                    cand=np.where(sel & ~np.isnan(row))[0]
                    if len(cand):
                        hc=cand[np.argmin(np.abs(row[cand]-hedge_pct*sp))]; hp=row[hc]
                pos.append((lots,sp,hc,hp)); ch+=cost(sp,lots,'S')+(cost(hp,lots,'B') if hc is not None else 0)
                gross_sold+=sp*lots*LOT
                level+=1; used=j; maxheld=max(maxheld,held+lots)
    if pos:
        close_all(NMIN-1); trades+=1
    return pnl,ch,trades,maxheld

def work(args):
    dates,configs=args
    t=pq.read_table(S+'/all.parquet',filters=[('date','in',list(dates))]).to_pandas()
    rows=[]
    for d,g in t.groupby('date'):
        o=build_day(g)
        if o is None: continue
        for name,kw,tfs in configs:
            for typ in ('CE','PE'):
                for mny in (0,1,2):
                    for tf in tfs:
                        r=run_day(o,typ,mny,tf,**kw)
                        if r: rows.append((name,d,typ,mny,tf)+r)
    return rows

if __name__=='__main__':
    configs=json.load(open(sys.argv[1]))   # list of [name, kwargs, tfs]
    out=sys.argv[2]
    days=sorted(pq.read_table(S+'/all.parquet',columns=['date']).column('date').unique().to_pylist())
    chunks=[days[i:i+20] for i in range(0,len(days),20)]
    with Pool(4) as p:
        res=p.map(work,[(c,configs) for c in chunks],chunksize=1)
    rows=[r for rr in res for r in rr]
    df=pd.DataFrame(rows,columns=['cfg','date','typ','mny','tf','pnl','charges','trades','maxlots'])
    df.to_parquet(out); print(len(df),'rows')
