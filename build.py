"""Run from repository root. Only aggregate results are exported."""
from pathlib import Path
import hashlib, urllib.request, zipfile, re
import duckdb, pandas as pd, numpy as np
from scipy.stats import norm, chisquare, chi2_contingency, t
url='https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip'
def prepare():
    if not Path('raw/orders.csv').exists():
        urllib.request.urlretrieve(url,'source.zip')
        assert hashlib.sha256(Path('source.zip').read_bytes()).hexdigest()=='51695f151f550dbf3268389acac242c2fae7973002977125c353b34df342946e'
        with zipfile.ZipFile('source.zip') as z: z.extractall('raw')
    db=duckdb.connect()
    db.execute(Path('model.sql').read_text())
    return db

def run():
    db=prepare()
    def frame(q):return db.sql(q).df()
    def save(name,x):
        x.to_csv(''+name+'.csv',index=False,float_format='%.10g')
    checks={
    'raw':"select count(*) from src",
    'city changes':"select count(*) from src o join stores s using(store_id) where s.city<>o.city",
    'UTC shifted across band':"""select count(*) from src where ends_with(created_at,'Z') and
    (hour(left(created_at,19)::timestamp)<4)<>(hour(created_at::timestamptz::timestamp)<4)""",
    'exact copies':"select (select count(*) from src)-count(*) from (select distinct * from src)",
    'unique events':"select count(*) from events",
    'tests':"select count(*) from events where is_test",
    'cancelled ex tests':"select count(*) from events where not is_test and status='CANCELLED'",
    'refunds matched':"select count(*) from orders where refund>0",
    'delivered':"select count(*) from orders",
    'post':"select count(*) from post",
    'enabled nights':"select count(*) from nights",
    'idle nights':"select count(*) from nights where n=0",
    'fixed cost':"select round(sum(overhead),2) from ledger",
    'conflicts':"select count(*)-count(distinct order_id) from events",
    'bad source':"select count(*) from src where ends_with(created_at,'Z')<>(source_system='legacy_pos')",
    'bad city or joins':"""select count(*) from events e left join users u using(customer_id)
    left join 'raw/riders.csv' r using(rider_id) where not e.is_test and (e.city is null or e.city is distinct from r.city or e.city is distinct from u.city)""",
    'bad timing':"select count(*) from orders where timely is null or (dt<'2026-09-28' and hr<4)",
    'bad assignment':"select count(*) from users where assigned_at<>'2026-09-28' or signup_date>assigned_at",
    'fee exceptions':"select count(*) from post where hr<4 and delivery_fee<>if(arm='control',25,0)",
    'invalid refunds':"select count(*) from events where (status='REFUNDED')<>(gmv<0)"}
    audit={k:db.sql(v).fetchall()[0][0] for k,v in checks.items()}
    save('audit',pd.DataFrame(audit.items(),columns=['check','rows_or_value']))
    assert list(audit.values())==[340249,102359,17710,1133,336547,900,8661,10005,316981,173726,896,0,2060800]+[0]*7,audit
    assert db.sql("select count(*),count(distinct customer_id) from users").fetchall()[0]==(42000,42000)
    assert db.sql("select count(*) from events where status='REFUNDED'").fetchall()[0][0]==audit['refunds matched']
    assert db.sql("select sum(qty),round(sum(cm),2) from ledger").fetchall()[0]==(173726,13398800.33)
    rows=['| Question | Result | Executable SQL after model.sql |','|---|---|---|']
    for block in Path('answers.sql').read_text().strip().split(';')[:-1]:
        title,q=block.strip().split('\n',1)
        def fmt(x):return f'{x:,.6f}' if title.startswith('-- 12') else (f'{x:,.2f}' if isinstance(x,float) else str(x))
        result='<br>'.join(' · '.join(map(fmt,r)) for r in frame(q).itertuples(index=False,name=None))
        rows.append('| '+title[3:]+' | '+result+' | `'+' '.join(q.split())+';` |')
    Path('ANSWERS.md').write_text('# Zippto • v1.1\n\nNight is [00:00, 04:00) IST. Launch was 28 Sep 2026. Q12 gives waived, paid, lift in that order.\n\n'+'\n'.join(rows)+'\n')
    for name,group in [('economics','city,band'),('hourly','city,band,hr'),('store','city,band,store_id'),('weekly','wk,band,arm')]:
        save(name,frame(f"""select {group},sum(qty) orders,sum(gmv) gmv,sum(refund) refunds,sum(discount) discounts,
        sum(delivery_fee) fees,sum(rev) revenue,sum(rider) rider,sum(pack) packaging,sum(overhead) store_cost,
        sum(cm) margin,sum(cm)/sum(qty) cm_per_order from ledger group by all order by 1,2,3"""))
    # Include users with no purchases. All inference clusters at the randomization unit.
    x=frame("""with pre as (select customer_id,count(*) prior_orders,sum(gmv) prior_gmv from orders where dt<'2026-09-28' group by all),
    a as (select customer_id,countif(hr<4) n,countif(hr>=4) d,sum(if(hr<4,gmv,0)) g,
    sum(if(hr<4,variable_cm,0)) v,sum(if(hr>=4,variable_cm,0)) daycm from post group by all),
    b as (select customer_id,sum(cm) alloc from ledger where band='Night' group by all)
    select u.*,pre.* exclude(customer_id),a.* exclude(customer_id),alloc from users u left join pre using(customer_id)
    left join a using(customer_id) left join b using(customer_id) order by customer_id""").fillna(0)
    free=x.experiment_group.eq('free_delivery')
    x['one']=1
    x['buy']=(x.n>0)*1
    x['repeat']=(x.n>=2)*1
    x['total']=x.v+x.daycm
    x['change']=x.d-x.prior_orders
    x['tenure']=(x.assigned_at-x.signup_date).dt.days
    # Sensitivity to the observed signup-tenure imbalance, HC1 robust OLS.
    X=np.column_stack([np.ones(len(x)),free,x.tenure,x.prior_orders,x.prior_gmv,pd.get_dummies(x.city,drop_first=True,dtype=float)])
    pinv=np.linalg.pinv(X)
    for k in ["n","v","total"]:
        coef=pinv@x[k].values
        se=np.linalg.norm(pinv[1]*(x[k].values-X@coef))*np.sqrt(len(x)/(len(x)-X.shape[1]))
        print("Adjusted",k,coef[1],coef[1]-1.96*se,coef[1]+1.96*se)
    print('SRM, city p',chisquare(free.value_counts()).pvalue,chi2_contingency(pd.crosstab(x.city,free)).pvalue)
    stats=[]
    def compare(label,key,den='one',relative=False):
        vals=[];variances=[]
        for mask in [~free,free]:
            a,b=x.loc[mask,key],x.loc[mask,den]
            r=a.sum()/b.sum()
            vals.append(r)
            variances.append(((a-r*b)/b.mean()).var()/len(a))
        c,f=vals
        delta=f-c
        se=np.sqrt(sum(variances))
        if relative:
            delta=f/c-1
            se=np.sqrt(variances[1]/c**2+variances[0]*f**2/c**4)
        stats.append([label,c,f,delta,delta-1.96*se,delta+1.96*se,2*norm.sf(abs(delta/se)),delta/np.sqrt(np.mean(np.array(variances)*[sum(~free),sum(free)])) if den=='one' and not relative else np.nan])
    for k in ['prior_orders','prior_gmv','tenure','buy','n','repeat','v','alloc','d','daycm','total','change']:compare(k,k)
    for k in ['g','alloc','v']:compare(k+'/order',k,'n')
    compare('orders/buyer','n','buy')
    compare('lift','n',relative=True)
    w=frame("select customer_id,wk,count(*) n from post where hr<4 group by all").pivot(index='customer_id',columns='wk',values='n').reindex(x.customer_id).fillna(0)
    for i,col in enumerate(w):
        x['week']=w[col].values
        compare('W'+str(i+1),'week',relative=True)
    x['fade']=(w.iloc[:,4:].sum(axis=1)-w.iloc[:,:4].sum(axis=1)).values/4
    compare('late-early','fade')
    s=pd.DataFrame(stats,columns='metric paid free effect lower upper p smd'.split())
    save('experiment',s)
    print(s.to_string(index=False))
    save('daytime',x.groupby('buy')[['prior_orders','d','change']].agg(['size','mean']).reset_index())
    print(x.groupby('buy')[['prior_orders','d','change']].mean())
    # Scale control user contributions to the entire city and subtract fixed spend once.
    scenarios=[]
    for city,y in x.groupby('city'):
        z=y.loc[y.experiment_group=='control','v']
        mid=z.mean()*len(y)-515200
        radius=1.96*z.sem()*len(y)
        scenarios.append([city,len(y),len(z),mid,mid-radius,mid+radius])
    print(scenarios)
    save('paid_scenario',pd.DataFrame(scenarios,columns='city users controls margin low high'.split()))
    y=w.sum().to_numpy()
    methods={'expanding':lambda a:a.mean(),'last4':lambda a:a[-4:].mean(),'last':lambda a:a[-1]}
    errors={k:np.mean([abs(y[i]-m(y[:i])) for i in range(4,8)]) for k,m in methods.items()}
    best=min(errors,key=errors.get)
    history=y[-4:] if best=='last4' else y
    mid=methods[best](y)
    # Random walk forecast with iid zero-mean weekly innovations.
    assert best=="last"
    radius=t.ppf(.975,7)*np.sqrt(np.mean(np.diff(y)**2))*np.sqrt(np.arange(1,5))
    print(errors,best,mid,radius,y)
    save('forecast',pd.DataFrame(dict(monday=pd.date_range('2026-11-23',periods=4,freq='7D'),orders=mid,low=mid-radius,high=mid+radius)))
if __name__=='__main__':run()
