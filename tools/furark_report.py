"""FurArk network traffic report (all 7 FurArk sites). Reads the two traffic snapshots:
  /tmp/traffic_live.json (shelterdayout traffic-data branch) and /tmp/db_traffic.json (dbsites traffic-data branch).
Writes charts to OUT. Used when Ward asks "how's traffic" (Dec 26, 2026: include every FurArk site)."""
import json, datetime as dt, collections
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib.dates as md
A=json.load(open('/tmp/traffic_live.json')); B=json.load(open('/tmp/db_traffic.json'))
import os, sys
OUT=(sys.argv[1] if len(sys.argv)>1 else '/tmp/furark_rep').rstrip('/')+'/'
os.makedirs(OUT, exist_ok=True)
SITES=[('shelterdayout.com',A),('shelteradoption.com',A),('petrescuenearme.com',A),('petinsurancedatabase.com',B),('petinsuranceforcats.com',B),('lowcostvetnearme.com',B),('furark.com',A)]
COL={'shelterdayout.com':'#ff7a59','shelteradoption.com':'#14937f','petrescuenearme.com':'#0f766e','petinsurancedatabase.com':'#3b6fd8','petinsuranceforcats.com':'#e0a100','lowcostvetnearme.com':'#7c5cff','furark.com':'#9aa3ad'}
per={}
for h,src in SITES:
    if h not in src['sites']: continue
    per[h]={x['date']:x for x in src['sites'][h]['daily']}
days=sorted({d for h in per for d in per[h]}); D=[dt.date.fromisoformat(d) for d in days]
def ser(h,k): return [per[h].get(d,{}).get(k,0) for d in days]
def tot(k): return [sum(per[h].get(d,{}).get(k,0) for h in per) for d in days]
def cum(a):
    o=[];s=0
    for x in a: s+=x;o.append(s)
    return o
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.alpha':.25})
def two_pane(fn,title,kv,kvis,lab):
    f,(a1,a2)=plt.subplots(2,1,figsize=(10,6.4),sharex=True,gridspec_kw={'height_ratios':[2.2,1]})
    v,u=tot(kv),tot(kvis); cv,cu=cum(v),cum(u)
    a1.plot(D,cv,color='#0b7a75',lw=2.4,label=f'{lab} page views'); a1.plot(D,cu,color='#ff7a59',lw=2.4,label=f'{lab} visitors')
    a1.annotate(f'{cv[-1]:,}',(D[-1],cv[-1]),xytext=(6,0),textcoords='offset points',color='#0b7a75',fontweight='bold',va='center')
    a1.annotate(f'{cu[-1]:,}',(D[-1],cu[-1]),xytext=(6,0),textcoords='offset points',color='#ff7a59',fontweight='bold',va='center')
    a1.set_title(title,loc='left',fontweight='bold'); a1.legend(frameon=False,loc='upper left'); a1.set_ylabel('running total')
    w=.36; a2.bar([d-dt.timedelta(hours=5) for d in D],v,width=w,color='#0b7a75',label='views'); a2.bar([d+dt.timedelta(hours=5) for d in D],u,width=w,color='#ff7a59',label='visitors')
    a2.set_ylabel('daily volume'); a2.xaxis.set_major_formatter(md.DateFormatter('%b %-d'))
    f.tight_layout(); f.savefig(OUT+fn,dpi=130); plt.close(f)
two_pane('1_all_traffic.png','FurArk network: all traffic since launch (including bots)','views','visitors','all')
two_pane('2_real_people.png','FurArk network: real people only (bots removed)','people_views','people_visitors','real')
# 3 real visitors per day by site, stacked
f,a=plt.subplots(figsize=(10,4.4)); bot=[0]*len(days)
for h in per:
    y=ser(h,'people_visitors')
    if sum(y)==0 and h!='furark.com': pass
    a.bar(D,y,bottom=bot,color=COL[h],label=h,width=.8); bot=[b+c for b,c in zip(bot,y)]
a.set_title('Real visitors per day, by site',loc='left',fontweight='bold'); a.legend(frameon=False,fontsize=8,ncol=3,loc='upper left'); a.xaxis.set_major_formatter(md.DateFormatter('%b %-d'))
f.tight_layout(); f.savefig(OUT+'3_real_by_site.png',dpi=130); plt.close(f)
# 4 real search visits per day by engine
eng=collections.defaultdict(lambda: collections.Counter())
for h,src in SITES:
    if h not in src['sites']: continue
    for d,m in (src['sites'][h].get('people_sources',{}).get('daily',{}) or {}).items():
        for k,n in m.items():
            if k=='google': eng[d]['Google']+=n
            elif k=='bing': eng[d]['Bing']+=n
            elif k in ('duckduckgo','yahoo','other search','ecosia','brave','chatgpt','perplexity'): eng[d]['DuckDuckGo, Yahoo, AI and other search']+=n
f,a=plt.subplots(figsize=(10,4.2)); bot=[0]*len(days)
for k,c in [('Google','#4285f4'),('Bing','#00a4ef'),('DuckDuckGo, Yahoo, AI and other search','#9aa3ad')]:
    y=[eng[d][k] for d in days]; a.bar(D,y,bottom=bot,color=c,label=f'{k} ({sum(y):,})',width=.8); bot=[b+v for b,v in zip(bot,y)]
a.set_title('Real search visits per day, by engine (all FurArk sites)',loc='left',fontweight='bold'); a.legend(frameon=False,loc='upper left'); a.xaxis.set_major_formatter(md.DateFormatter('%b %-d'))
f.tight_layout(); f.savefig(OUT+'4_search_by_engine.png',dpi=130); plt.close(f)
# 5 impact per day: clicks to shelters/rescues/clinics + requests sent
imp={x['date']:x for x in A['impact']['daily']}
f,a=plt.subplots(figsize=(10,4.2)); parts=[('clicks_from_dayout','ShelterDayOut clicks to shelters','#ff7a59'),('clicks_from_adopt','ShelterAdoption clicks to shelters','#14937f'),('clicks_from_rescue','PetRescueNearMe clicks to rescues','#0f766e'),('requests_sent','Day-out requests sent','#f2b33d')]
bot=[0]*len(days)
for k,l,c in parts:
    y=[imp.get(d,{}).get(k,0) for d in days]; a.bar(D,y,bottom=bot,color=c,label=f'{l} ({sum(y):,})',width=.8); bot=[b+v for b,v in zip(bot,y)]
y=ser('lowcostvetnearme.com','clicks_out'); a.bar(D,y,bottom=bot,color='#7c5cff',label=f'LowCostVetNearMe clicks to clinics ({sum(y):,})',width=.8)
a.set_title('Impact per day: people sent to shelters, rescues and vet clinics',loc='left',fontweight='bold'); a.legend(frameon=False,fontsize=8,loc='upper left'); a.xaxis.set_major_formatter(md.DateFormatter('%b %-d'))
f.tight_layout(); f.savefig(OUT+'5_impact.png',dpi=130); plt.close(f)
# table
today=days[-1]; wk=[d for d in days if d>=(dt.date.fromisoformat(today)-dt.timedelta(days=6)).isoformat()]
rows=[]
for h in per:
    s=lambda k,ds=days: sum(per[h].get(d,{}).get(k,0) for d in ds)
    first=min(per[h]) if per[h] else '-'
    rows.append((h,first,s('people_visitors'),s('people_views'),s('visitors'),s('views'),s('people_visitors',wk),s('people_visitors',[today]),s('people_search_visits')))
for r in rows: print('|'.join(map(str,r)))
print('TOTAL',[sum(r[i] for r in rows) for i in range(2,9)])
print('days',days[0],days[-1]); print('impact since launch',{k:A['impact']['since_launch'].get(k) for k in ['clicks_from_dayout','clicks_from_adopt','clicks_from_rescue','requests_sent']})
print('db clicks', {h:B['sites'][h]['clicks'].get('by_day') for h in ['petinsurancedatabase.com','petinsuranceforcats.com','lowcostvetnearme.com']})
print('outreach', json.dumps(A.get('outreach'))[:300])

# 7 AI crawler requests per day (from the server access logs; Jan 2, 2027)
ai=(A.get('ai_crawlers') or {}).get('days') or {}
if ai:
    BOTS=['GPTBot','OAI-SearchBot','ChatGPT-User','PerplexityBot','Perplexity-User','ClaudeBot','Claude-SearchBot','Claude-User','meta-externalagent','Applebot','Amazonbot','DuckAssistBot','Bytespider','CCBot']
    ad=sorted(ai); AD=[dt.date.fromisoformat(d) for d in ad]
    f,a=plt.subplots(figsize=(10,4.4)); bot=[0]*len(ad)
    cols=plt.cm.tab20.colors
    for i,b in enumerate(BOTS):
        y=[sum(ai[d].get(s_,{}).get(b,0) for s_ in ai[d]) for d in ad]
        if sum(y): a.bar(AD,y,bottom=bot,color=cols[i%20],label=f'{b} ({sum(y):,})',width=.8); bot=[p+q for p,q in zip(bot,y)]
    a.set_title('AI crawler requests per day (all FurArk sites)',loc='left',fontweight='bold'); a.legend(frameon=False,fontsize=8,ncol=3,loc='upper left'); a.xaxis.set_major_formatter(md.DateFormatter('%b %-d'))
    f.tight_layout(); f.savefig(OUT+'7_ai_crawlers.png',dpi=130); plt.close(f)
    for d in ad[-7:]: print('ai', d, {s_: sum(v.values()) for s_,v in ai[d].items()})
