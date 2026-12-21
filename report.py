"""Typeset the v1.1 pilot report. Narrative is specific to this data release."""
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
from reportlab.lib.colors import HexColor
from pathlib import Path
import pandas as pd
for key,font in [('R','DejaVuSans'),('B','DejaVuSans-Bold'),('M','DejaVuSansMono')]:
    fm.registerFont(TTFont(key,'/usr/share/fonts/truetype/dejavu/'+font+'.ttf'))
c=canvas.Canvas('Night-Owl.pdf',pagesize=(600,820))
c.setTitle('Zippto | Night Owl • Pilot decision')
ink='#112D42';teal='#00776D';muted='#496273';red='#AB3F28';light='#E8F4F0';paper='#F3F6F8';white='#FFFFFF'
def rect(x,y,w,h,col):
    c.setFillColor(HexColor(col));c.rect(x,820-y-h,w,h,fill=1,stroke=0)
def txt(x,y,s,size=10,font='R',col=ink,right=False):
    c.setFont(font,size);c.setFillColor(HexColor(col))
    (c.drawRightString if right else c.drawString)(x,820-y,str(s))
    if not right and x+fm.stringWidth(str(s),font,size)>574:print('overflow',s)
def para(y,s,size=10.5,x=36,width=528,col=ink,lead=16):
    for line in simpleSplit(s,'R',size,width):
        txt(x,y,line,size,'R',col);y+=lead
    return y
def start(n,label,title):
    if n>1:c.showPage()
    rect(0,0,600,6,teal)
    txt(36,37,'ZIPPTO    /    NIGHT OWL',10,'B',teal)
    txt(564,37,label.upper(),9,'B',muted,True)
    txt(36,85,title,22,'B')
    rect(36,773,528,1,'#CCDADC')
    txt(36,794,'PILOT   /   28 SEP – 22 NOV 2026      •      IST      •      INR      /      v1.1',8,'B',muted)
    txt(564,794,f'{n:02}    /    07',9,'B',teal,True)
def h(y,s):txt(36,y,s,13,'B',teal)
def table(y,rows,widths,ht=26,sz=9):
    for i,row in enumerate(rows):
        rect(36,y,528,ht,ink if not i else (paper if i%2 else white))
        x=36
        for j,(s,w) in enumerate(zip(row,widths)):
            f='B' if not i or not j else 'R'
            size=min(sz,(w-11)/max(1,fm.stringWidth(str(s),f,1)))
            txt(x+w-6 if j else x+6,y+ht*.65,s,size,f,white if not i else (red if str(s).startswith('-') else ink),j>0)
            x+=w
        y+=ht
    return y
start(1,'Memo to the CFO','End the waiver. Keep a paid pilot.')
rect(36,109,528,97,light)
para(133,'Restore the ₹25 fee. Keep Bengaluru open and run a four-week paid test in Mumbai. In Gurugram and Hyderabad, consolidate coverage where shifts can be cancelled. Freeze expansion until paid orders cover the full night shift.',12,50,493,ink,19)
for x,a,b in [(36,'−₹6.32 lakh','Night contribution'),(222,'+14.85%','Orders per user lift'),(411,'−₹12.48','Night CM per user Δ')]:
    txt(x,252,a,17,'B',ink);txt(x,272,b,9,'B',muted)
h(318,'1   /   The night shift costs more than the orders earn')
para(341,'A night order contributes ₹48.71 before store costs. Each shift needs 47.2 orders at that mix to cover ₹2,300. The average store handled 32.7. All four cities lost money, with Gurugram and Hyderabad accounting for 84% of the shortfall.')
h(425,'2   /   The waiver bought frequency at a loss')
para(448,'Free delivery added 0.097 night orders per assigned user, yet reduced night contribution before fixed costs by ₹12.48 per user (95% CI −₹14.16 to −₹10.80). Including daytime purchases, the estimated loss was ₹7.47 per user. The extra volume did not cover the fees given up.')
h(545,'3   /   The evidence for lasting habit is weak')
para(568,'Of 8,968 night buyers, 85.72% returned at least once. But the randomized lift fell from 36.6% to roughly zero in eight weeks. Conversion rose only 0.35 percentage points, and the confidence interval includes zero. Repeat alone cannot establish a habit caused by free delivery.')
rect(36,644,528,110,paper)
txt(49,666,'Risk and next decision',11,'B',teal)
para(686,'The test changed price. It cannot tell us how many night purchases replaced day orders. Before closing stores, verify avoidable shift costs and test matched catchments with and without night service. Keep a catchment only if incremental all-day contribution covers the shift and service quality holds.',10,49,499,ink,15)
start(2,'Unit economics','The fixed shift wipes out ₹48.71')
para(113,'The cost sheet pays Zippto 22% of discounted merchandise value plus the delivery fee. A night basket is ₹100.22 smaller and its rider costs ₹23.19 more than a day delivery.')
table(156,[['Per delivered order','Night ₹','Day ₹'],['Gross basket','475.08','575.30'],['Less discount','10.84','11.73'],['Goods margin at 22%','102.13','123.99'],['Add delivery fee','11.58','15.00'],['Net revenue','113.71','138.99'],['Less rider','58.00','34.81'],['Less packaging','7.00','7.00'],['Less store shift','70.23','0.00'],['Contribution','-21.52','97.17']],[270,129,129],21,9.5)
h(398,'Same store budget, different demand')
econ=pd.read_csv('economics.csv').sort_values(['band','orders'],ascending=False)
rows=[['City / band','Orders','GMV','Disc.','Fee','Rev.','Rider','Store','CM']]
for r in econ.itertuples():
    rows.append([r.city+' / '+r.band,f'{r.orders:,.0f}']+[f'{v/r.orders:.2f}' for v in [r.gmv,r.discounts,r.fees,r.revenue,r.rider,r.store_cost,r.margin]])
table(415,rows,[109,53,54,46,46,57,51,57,55],22,8.5)
para(634,'Amounts after order count are ₹ per order. Each row also deducts ₹7 packaging. Rider rates are ₹58 at 00–03, ₹42 at 04–05 and 22–23, and ₹34 otherwise. See hourly.csv for city × hour detail.',9.5,lead=14)
para(690,'16 enabled stores × 56 nights × ₹2,300 = ₹2,060,800. Divide each shift by its own deliveries. The calendar retains empty shifts at full cost. All 896 shifts had at least 10 orders. Refunds reduce net GMV separately. Reducing goods margin by 22% of refunds as a sensitivity lowers night CM to −₹24.36.',9.5,lead=14)
start(3,'Fee experiment','More orders from a similar buyer base')
para(113,'42,000 customers were assigned on 28 September. All are included, even with zero orders. The 20,902 controls paid ₹25 at night. The 21,098 treated customers paid ₹0. All observed night fees matched assignment.')
s=pd.read_csv('experiment.csv').set_index('metric')
rows=[['Eight-week outcome','Paid','Free','Δ','95% CI for Δ','p']]
for key,label,m,k in [('buy','Converted (%)',100,2),('n','Orders / user',1,3),('repeat','2+ orders (%)',100,2),('orders/buyer','Orders / buyer',1,3),('g/order','AOV (₹)',1,2),('v/order','Variable CM / order',1,2),('alloc/order','Full CM / order',1,2),('v','Variable CM / user',1,2),('d','Day orders / user',1,3),('daycm','Day CM / user',1,2),('total','24h variable CM / user',1,2)]:
    r=s.loc[key]
    fmt=lambda v:f'{v*m:.{k}f}'
    rows.append([label,fmt(r.paid),fmt(r.free),fmt(r.effect),fmt(r.lower)+' to '+fmt(r.upper),'<.001' if r.p<.001 else f'{r.p:.3f}'])
table(177,rows,[147,64,63,62,137,55],24,9)
para(484,'Δ is free minus paid. Percentage differences use points. Relative night order lift was 14.85% (95% CI 9.99% to 19.72%). Only the fee was randomized. Basket value and orders per buyer depend on who converts. Allocated store costs also depend on other users’ orders.',10,lead=15)
h(568,'Randomization checks')
para(591,'The 50:50 split is plausible (χ² p=.339), as is city balance (p=.492). Pre-launch orders averaged 3.414 vs 3.408 and GMV ₹1,973 vs ₹1,962. Treated accounts were 2.95 days newer (p=.009, standardized difference −0.026). Adjusting for tenure, city, prior orders and GMV gives +0.097 orders and −₹12.48 variable night CM per user.',10,lead=15)
para(683,'Tests use two-sided normal approximations, independent users and pointwise 95% intervals. Ratios use user-level delta-method errors. Fixed spend is shared, so variable CM per assignee measures the pricing effect. Adjusted estimates use robust HC1 errors. Secondary comparisons are exploratory.',9.5,lead=14,col=muted)
start(4,'Persistence & spillover','The opening-week lift faded')
para(113,'Weekly night orders per assigned user, free relative to paid. Bars show 95% confidence intervals. The same users remain in the denominator each week.')
for p in [-10,0,10,20,30,40,50]:
    y=350-p*3.6
    rect(79,y,474,1,muted if p==0 else '#DFE9E9');txt(70,y+3,str(p)+'%',8,'R',muted,True)
for i in range(8):
    r=s.loc['W'+str(i+1)]
    x=107+i*60
    y=350-r.effect*360
    rect(x-1,350-r.upper*360,2,(r.upper-r.lower)*360,teal)
    c.setFillColor(HexColor(teal));c.circle(x,820-y,4,fill=1,stroke=0)
    txt(x-14,350-r.upper*360-9,f'{100*r.effect:.1f}%',8,'B')
    txt(x-7,406,'W'+str(i+1),9,'B')
h(448,'A direct test of the change')
para(472,'For each user, subtract mean weekly orders in weeks 1–4 from weeks 5–8. The treated group fell by 0.0106 and controls rose by 0.0013. The difference is −0.0119 orders per week (95% CI −0.0159 to −0.0079, p<.001). This paired comparison preserves within-user dependence.')
para(550,'The week-eight interval still allows about −7.5% to +7.4% lift. Results fit a novelty effect, but an offer that fades and a changing customer mix can look similar. A post-waiver holdout is needed to measure persistence.')
h(625,'Do night buyers also order more by day?')
para(649,'Barely. Night buyers averaged 3.439 day orders after launch versus 3.437 for other users. Before launch those groups averaged 3.454 and 3.399. Grouping by later behavior creates selection bias. The randomized waiver added an estimated 0.033 day orders per user (95% CI −0.026 to +0.091). There is no clear daytime benefit.')
start(5,'Operating plan','Bengaluru is the best paid pilot')
para(113,'What if everyone paid ₹25? Scale each city’s control contribution before store costs per assigned user to its full user base, then subtract ₹515,200 per city. These are eight-week scenarios at observed control behavior.')
rows=[['City','Actual CM','Paid scenario','Approx. 95% range']]
for r in pd.read_csv('paid_scenario.csv').sort_values('margin',ascending=False).itertuples():
    a=econ[(econ.city==r.city)&(econ.band=='Night')].margin.iloc[0]
    rows.append([r.city,f'{a:,.0f}',f'{r.margin:,.0f}',f'{r.low:,.0f} to {r.high:,.0f}'])
table(173,rows,[120,105,120,183],27,10)
para(333,'INR. Ranges use ±1.96 control-user standard errors scaled to city population. They exclude changes in rider supply, congestion, customer response to withdrawal and spillovers. Mumbai’s range crosses zero. Gurugram and Hyderabad still lose over ₹2 lakh each at the point estimates.',10,lead=15)
h(423,'Four-week baseline under unchanged pilot terms')
table(442,[['Week starting','Night orders','95% prediction range'],['23 Nov 2026','3,538','3,252 – 3,824'],['30 Nov 2026','3,538','3,134 – 3,942'],['07 Dec 2026','3,538','3,043 – 4,033'],['14 Dec 2026','3,538','2,966 – 4,110']],[175,145,208],24,10)
para(589,'Forecast from 22 November, with 14,152 orders over four weeks. At the pilot’s ₹48.71 variable CM and 448 shifts, that implies a loss of about ₹3.41 lakh. Reforecast once pricing or store coverage changes.')
para(668,'Rolling one-week tests on weeks 5–8 yielded mean absolute errors of 55 orders for last week, 89 for a four-week average and 150 for the expanding mean. The selected random walk uses seven weekly differences and independent zero-mean Gaussian shocks. Intervals widen with √horizon. Only four test points make model selection uncertain.',9.5,lead=14,col=muted)
start(6,'Audit & AI judgment','From 340,249 rows to 316,981 orders')
table(119,[['Operation in sequence','Affected','Remaining'],['Read orders.csv','—','340,249'],['Convert Z timestamps to IST','102,224','340,249'],['Canonicalize city from store ID','102,359','340,249'],['Remove normalized copies','3,702','336,547'],['Exclude test events','900','335,647'],['Exclude cancellations','8,661','326,986'],['Attach negative refunds to parents','10,005','316,981'],['Limit to launch onward','143,255','173,726']],[300,105,123],24,10)
h(369,'The order of operations matters')
para(392,'Legacy POS timestamps end in Z. The app uses local time. Ignoring the offset changes the band for 17,710 raw rows and moves 201 across launch. Night includes 00:00 and excludes 04:00. Store IDs resolve casing, trailing spaces, BLR, Bangalore, Bombay, Gurgaon and Hyd. All non-test cities agree with rider and customer records.',10,lead=15)
para(477,'Duplicates comprise 3,477 deliveries, 102 cancellations and 123 refunds. Of 917 raw test rows, 900 unique events lack customer matches. Raw missing delivery times cover 8,793 cancellations and 10,128 refunds. No delivered time is missing. Blank promo codes remain blank. Use recorded discounts.',10,lead=15)
para(560,'Match each negative event to its original ID after removing the terminal -R. All 10,005 matched. Attribute the refund to the original order’s city and time. Count each delivery once, even when refunded. No normalized ID conflicts remained.',10,lead=15)
h(637,'Where AI needed correction')
para(661,'AI drafted the SQL and checks. Its first customer integrity check flagged 900 join failures because it included test events. Grouping unmatched rows by is_test showed every failure was synthetic. The revised check requires complete joins after test exclusion. A separate check confirms the dashboard totals across all 405 filter combinations.',10,lead=15)
start(7,'Answer key','Twelve answers and their SQL')
para(110,'Run model.sql once in DuckDB from the repository root. The queries below use its tables. ANSWERS.md pairs each result with copyable SQL.',9.5,lead=13)
y=150
for i,row in enumerate(Path('ANSWERS.md').read_text().splitlines()[6:]):
    title,answer,q=[a.strip().strip(chr(96)) for a in row.strip('|').split('|')]
    ans=answer.replace('<br>','   /   ')
    if i==11:ans='Free 0.746706   /   Control 0.650129   /   Lift 14.855%'
    if i%2==0:rect(30,y-12,540,45,paper)
    txt(36,y,title,9,'B',teal)
    if i==1:
        y+=13;txt(36,y,ans,8,'B')
    else:txt(564,y,ans,8.5,'B',ink,True)
    y+=13
    for line in simpleSplit(q,'M',7.7,525):
        txt(36,y,line,7.7,'M',muted);y+=10
    y+=21
print('end',y)
c.save()
from pypdf import PdfReader,PdfWriter
writer=PdfWriter()
writer.add_page(PdfReader('Night-Owl.pdf').pages[0])
writer.write('CFO-Memo.pdf')
