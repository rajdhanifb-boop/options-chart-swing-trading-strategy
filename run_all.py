"""One-click backtest. Steps: 1) download data (~630 MB, once)  2) combine  3) test your rules  4) save results.csv"""
import os, sys, json, urllib.request, subprocess
HERE=os.path.dirname(os.path.abspath(__file__)); D=os.path.join(HERE,'data'); os.makedirs(D,exist_ok=True)
URL='https://huggingface.co/datasets/artist-23/nifty-options-data/resolve/main/NIFTY/WEEK/{}.parquet'
def main():
    names=[f'ATM{k}_{t}' for t in ('CE','PE') for k in ['-10','-9','-8','-7','-6','-5','-4','-3','-2','-1','','+1','+2','+3','+4','+5','+6','+7','+8','+9','+10']]
    for i,n in enumerate(names,1):
        f=os.path.join(D,n+'.parquet')
        if not os.path.exists(f) or os.path.getsize(f)==0:
            print(f'Downloading {i}/42: {n}',flush=True); urllib.request.urlretrieve(URL.format(n),f+'.part'); os.replace(f+'.part',f)
    if not os.path.exists(os.path.join(HERE,'all.parquet')):
        print('Combining data...',flush=True)
        subprocess.check_call([sys.executable,os.path.join(HERE,'prep.py'),D])
    print('Running backtest (a few minutes)...',flush=True)
    cfg=os.path.join(HERE,'cfg_base.json'); out=os.path.join(HERE,'res_base.parquet')
    subprocess.check_call([sys.executable,os.path.join(HERE,'bt.py'),cfg,out])
    import pandas as pd
    df=pd.read_parquet(out); df['net']=df.pnl-df.charges; df['strike']=df.mny.map({0:'ATM',1:'OTM1',2:'OTM2'})
    t=(df.groupby(['strike','tf']).net.sum()/1e5).unstack('strike').round(1)
    t.index.name='timeframe_min'; t.to_csv(os.path.join(HERE,'results.csv'))
    print('\nNet profit after costs, Rs lakh, 5 years (CE+PE together):\n',t.to_string())
    print('\nSaved to results.csv')
if __name__=='__main__': main()
