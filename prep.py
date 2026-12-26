import pandas as pd, glob, sys
D=sys.argv[1]
parts=[]
for f in glob.glob(D+'/*.parquet'):
    df=pd.read_parquet(f,columns=['datetime','date','strike_price','spot','open','high','low','close','option_type'])
    parts.append(df)
df=pd.concat(parts,ignore_index=True)
df['t']=df.datetime+pd.Timedelta(hours=5,minutes=30)
df['typ']=df.option_type.map({'CALL':'CE','PUT':'PE'})
df=df.drop(columns=['datetime','option_type']).rename(columns={'strike_price':'k'})
n0=len(df); df=df.drop_duplicates(['typ','k','t']); print('dups dropped',n0-len(df))
for c in ['open','high','low','close','spot']: df[c]=df[c].astype('float32')
df['k']=df.k.astype('int32')
df=df.sort_values(['date','typ','k','t']).reset_index(drop=True)
print(df.head(), len(df), df.t.dt.time.min(), df.t.dt.time.max())
print('strike gaps:', sorted(df.k.drop_duplicates().diff().value_counts().head().index.tolist()))
df.to_parquet(D+'/../all.parquet')
