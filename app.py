import pandas as pd
import streamlit as st
from pathlib import Path
st.set_page_config(page_title='Zippto | Night Owl',layout='wide')
@st.cache_data
def read():
    f=pd.read_csv('views.csv.gz',dtype={'slice_key':str})
    f['wk']=f.wk.str[:10]
    f['slice_key']=f.slice_key.str.replace(' 00:00:00','',regex=False)
    f['Orders']=f.qty
    f['GMV ₹']=f.gmv
    f['AOV ₹']=f.gmv/f.qty
    f['CM / order ₹']=f.cm/f.qty
    f['Repeat %']=100*f.repeat/f.buyers
    f['On time %']=100*f.ot/f.qty
    f['Net GMV ₹']=f.gmv-f.refund
    f['Total CM ₹']=f.cm
    f['Refund %']=100*f.refund/f.gmv
    return f
data=read()
metrics=list(data.columns[-9:])
def subset(city,band,wk,arm):
    return data[(data.city==city)&(data.band==band)&(data.wk==wk)&(data.arm==arm)]
def drill(frame,axis):
    d=frame[frame.axis==axis].set_index('slice_key')[metrics].rename_axis(axis)
    if axis=='Hour':d.index=d.index.str.zfill(2)+':00'
    return d.sort_index()
st.caption('ZIPPTO   /   FINANCE & GROWTH     •     28 SEP – 22 NOV 2026     •     IST')
st.title('Night Owl   /   Delivery economics')
st.markdown('**₹21.52 lost per night order** across the pilot. The fee waiver raised order frequency, but the lift faded by week eight.')
with st.sidebar:
    st.header('Explore deliveries')
    city=st.selectbox('City',['All','Bengaluru','Mumbai','Gurugram','Hyderabad'])
    band=st.selectbox('Hour band',['Night','Day','All'])
    wk=st.selectbox('Week starting',['All']+sorted(set(data.wk)-{'All'}))
    arm=st.selectbox('Assignment',['All','control','free_delivery'])
    st.caption('Night runs from midnight to 03:59 IST. Repeat counts buyers with at least two deliveries inside the selected slice. Each order carries its original share of store cost.')
    if Path('Night-Owl.pdf').exists():st.download_button('Read the report',Path('Night-Owl.pdf').read_bytes(),'Night-Owl.pdf')
frame=subset(city,band,wk,arm)
st.caption('   /   '.join([city,band,wk,arm])+'    •    Delivered orders')
row=drill(frame,'Overview').iloc[0]
def fmt(k,v):
    if k=='Orders':return f'{v:,.0f}'
    if '%' in k:return f'{v:.2f}%'
    return f'₹{v:,.2f}'
for col,k in zip(st.columns(6),metrics):
    col.metric(k,fmt(k,row[k]),border=True)
explore,ask,experiment=st.tabs(['Performance','Ask the data','Experiment & outlook'])
with explore:
    l,r=st.columns([2,1])
    metric=l.selectbox('Measure',metrics,index=3)
    axis=r.selectbox('Drill down by',['City','Store','Hour','Week','Date','Band','Group'])
    view=drill(frame,axis)
    if axis in ['Week','Date'] and len(view)>1:st.line_chart(view[metric],color='#087E79',height=240)
    else:st.bar_chart(view[metric],color='#087E79',height=240,sort=False)
    st.dataframe(view.round(2),width='stretch')
    st.download_button('Export this breakdown',view.to_csv(),axis+'.csv')
    st.caption('Repeat and ratios are recomputed within each row. Shared store costs make group CM descriptive. Use the experiment tab for causal comparisons.')
with ask:
    st.write('Ask for a metric by city, hour, week, store, date, band or group. Use the sidebar for filters. This local keyword assistant reads the aggregate tables.')
    q=st.chat_input('Which city has the worst margin per order?')
    if q:
        st.chat_message('user').write(q)
        with st.chat_message('assistant'):
            a=next((a for a in ['City','Hour','Week','Store','Date','Band','Group'] if a.lower() in q.lower() or (a=='City' and 'cities' in q.lower())),'Overview')
            k=next((metrics[i] for phrase,i in [('repeat',4),('on time',5),('on-time',5),('refund',8),('net gmv',6),('gmv',1),('aov',2),('basket',2),('total margin',7),('margin',3),('cm',3),('orders',0)] if phrase in q.lower()),None)
            if k:
                low=any(word in q.lower() for word in ['worst','lowest','least','smallest'])
                d=drill(frame,a).sort_values(k,ascending=low)
                st.write(f'{a} · {k} · {city} / {band} / {wk} / {arm}')
                st.write(f'{d.index[0]}  ·  {fmt(k,d.iloc[0][k])}')
                st.dataframe(d[[k]].round(2))
            else:st.info('Try “Repeat by week” or “GMV by store”.')
with experiment:
    st.caption('Full pilot • independent of sidebar filters • 42,000 assigned users')
    st.subheader('The early lift faded')
    e=pd.read_csv('experiment.csv').set_index('metric')
    w=e.loc['W1':'W8',['effect','lower','upper']]*100
    st.line_chart(w.rename(columns={'effect':'Lift %','lower':'Lower 95%','upper':'Upper 95%'}))
    st.write('The waiver reduced night contribution before fixed costs by ₹12.48 per assignee. Weekly intervals are pointwise.')
    st.subheader('Four-week demand under the pilot policy')
    st.dataframe(pd.read_csv('forecast.csv').round(0),hide_index=True)
    st.caption('Last observed week forecast with approximate 95% prediction bounds. Changing fees or opening hours requires a new forecast.')
