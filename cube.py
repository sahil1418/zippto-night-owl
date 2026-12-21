"""Materialize aggregate views for an offline dashboard. No customer IDs leave the build."""
from build import prepare
import pandas as pd
def generate(db):
    data=db.sql("select city,band,arm,wk::varchar wk,store_id,hr,dt::varchar dt,customer_id,qty,gmv,cm,ot,refund from ledger").df()
    parts=[]
    def expand(frame,keys):
        # Enumerate every All/single-value selection in four dimensions.
        if keys:
            k=keys[0]
            expand(frame,keys[1:])
            expand(frame.assign(**{k:'All'}),keys[1:])
            return
        for axis in ['Overview','City','Week','Hour','Store','Date','Band','Group']:
            col={'City':'city','Week':'wk','Hour':'hr','Store':'store_id','Date':'dt','Band':'band','Group':'arm'}.get(axis)
            f=frame.assign(slice_key='Total' if not col else data[col])
            keys2=['city','band','wk','arm','slice_key']
            g=f.groupby(keys2,dropna=False)
            out=g[['qty','gmv','cm','ot','refund']].sum()
            counts=f.groupby(keys2+['customer_id']).size()
            out['buyers']=counts.groupby(level=list(range(5))).size()
            out['repeat']=counts.ge(2).groupby(level=list(range(5))).sum()
            parts.append(out.reset_index().assign(axis=axis))
    expand(data,['city','band','wk','arm'])
    pd.concat(parts).to_csv('views.csv.gz',index=False,float_format='%.8f',compression={'method':'gzip','mtime':0})
if __name__=='__main__':generate(prepare())
