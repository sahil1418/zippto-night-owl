from streamlit.testing.v1 import AppTest
import pandas as pd
d=pd.read_csv('views.csv.gz')
for axis,x in d.groupby('axis'):
    a=x.groupby(['city','band','wk','arm'])[['qty','cm','gmv','ot','refund']].sum()
    if axis=='Band':ref=a
    else:pd.testing.assert_frame_equal(a,ref,atol=.001)
assert len(ref)==405
app=AppTest.from_file('app.py',default_timeout=45).run()
assert not app.exception,app.exception
assert [m.value for m in app.metric]==['29,343','₹13,940,154.26','₹475.08','₹-21.52','85.72%','80.31%']
def choose(name,val):
    next(s for s in app.selectbox if s.label==name).select(val).run()
    assert not app.exception
choose('City','Hyderabad')
assert app.metric[3].value=='₹-52.14'
choose('Hour band','Day')
choose('Assignment','control')
choose('Week starting','2026-10-05')
choose('Drill down by','Store')
app.chat_input[0].set_value('lowest margin by store').run()
assert not app.exception
print('Dashboard checks passed')
