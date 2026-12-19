"""Repeatable analytics pipeline. Runs with Python 3.10+; no third-party packages."""
from pathlib import Path
import csv, json, math, sqlite3, statistics
from collections import defaultdict, Counter
from datetime import date
from generate_data import records

ROOT=Path(__file__).resolve().parent
CONFIG=json.loads((ROOT/'config.json').read_text(encoding='utf-8'))
FIELDS={'id':'TEXT',**CONFIG['fields']}
GROUP=CONFIG['group']; KIND=CONFIG['scenario']
MONTHS=[f'2025-{i:02d}' for i in range(1,13)]

def write_csv(path, rows, fields=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    fields=fields or (list(rows[0]) if rows else [])
    with path.open('w',newline='',encoding='utf-8') as out:
        w=csv.DictWriter(out,fieldnames=fields);w.writeheader();w.writerows(rows)

def divide(a,b): return a/b if b else 0.0
def pct(a,b): return 100*divide(a,b)
def total(rows,key): return sum(r.get(key,0) for r in rows)
def negative(s): return int(any(w in s.lower() for w in ('charged twice','terrible','bad response','broken','unresolved','frustrated','poor service','no refund')))
def valid(r):
    if not r['id'] or r['month'] not in MONTHS or r[GROUP] not in CONFIG['labels']: return False
    for k,t in FIELDS.items():
        if t=='TEXT' and not r[k]: return False
        if t!='TEXT' and (not math.isfinite(r[k]) or (r[k]<0 and k not in ('cash_flow','lat','lon'))): return False
    if KIND=='workforce': return 0<r['employment']<=r['labor_force']
    if KIND=='customer': return 1<=r['severity']<=5 and r['resolved'] in (0,1) and r['churn'] in (0,1) and (r['resolved'] or not r['resolution_hours'])
    if KIND=='health': return r['readmissions']<=r['discharges'] and r['positive_responses']<=r['survey_responses'] and r['capacity']>0
    if KIND=='supply': return r['late_orders']<=r['orders'] and r['quantity']>0
    if KIND=='mobility': return 0<=r['hour']<=23 and r['weather'] in ('Clear','Rain','Snow') and -90<=r['lat']<=90 and -180<=r['lon']<=180
    return r['revenue']>0

def clean(path):
    accepted=[];rejects=[];seen=set()
    with path.open(encoding='utf-8',newline='') as f:
        for raw in csv.DictReader(f):
            try:
                row={k:(str(raw[k]).strip() if t=='TEXT' else int(raw[k]) if t=='INTEGER' else float(raw[k])) for k,t in FIELDS.items()}
                if row['id'] in seen: raise ValueError('duplicate id')
                if not valid(row): raise ValueError('invalid or out-of-range field')
                seen.add(row['id'])
                if KIND=='customer': row['negative']=negative(row['text'])
                accepted.append(row)
            except (TypeError,ValueError,KeyError) as e: rejects.append({'id':raw.get('id',''),'reason':str(e)})
    return accepted,rejects

def aggregate(rows):
    s=lambda k:total(rows,k)
    n=len(rows)
    if KIND=='finance':
        rev=s('revenue');profit=rev-s('expense')
        return dict(revenue=rev,expense=s('expense'),profit=profit,margin=pct(profit,rev),cash_flow=s('cash_flow'))
    if KIND=='workforce':
        months=sorted({r['month'] for r in rows})
        current=[r for r in rows if months and r['month']==months[-1]]
        first=[r for r in rows if months and r['month']==months[0]]
        emp=total(current,'employment');base=total(first,'employment')
        return dict(employment=emp,unemployment=pct(total(current,'labor_force')-emp,total(current,'labor_force')),wage=divide(sum(r['annual_wage']*r['employment'] for r in current),emp),growth=pct(emp-base,base) if len(months)>1 else 0)
    if KIND=='customer': return dict(complaints=n,negative_rate=pct(s('negative'),n),resolution=pct(s('resolved'),n),churn_rate=pct(s('churn'),n),avg_resolution=divide(s('resolution_hours'),s('resolved')))
    if KIND=='health': return dict(discharges=s('discharges'),readmission=pct(s('readmissions'),s('discharges')),wait=divide(s('wait_minutes'),s('visits')),satisfaction=pct(s('positive_responses'),s('survey_responses')),utilization=pct(s('visits'),s('capacity')))
    if KIND=='supply':
        suppliers=defaultdict(float)
        for r in rows: suppliers[r['supplier']]+=r['spend']
        return dict(spend=s('spend'),late_rate=pct(s('late_orders'),s('orders')),concentration=pct(max(suppliers.values(),default=0),s('spend')),unit_cost=divide(s('spend'),s('quantity')),hhi=sum(pct(x,s('spend'))**2 for x in suppliers.values()))
    return dict(trips=s('trips'),fare=s('fare'),duration=divide(s('trip_minutes'),s('trips')),peak=pct(sum(r['trips'] for r in rows if r['hour'] in (7,9,17,19)),s('trips')))

def forecast(rows):
    grouped=[(m,aggregate([r for r in rows if r['month']==m])[CONFIG['main']]) for m in MONTHS if any(r['month']==m for r in rows)]
    values=[v for _,v in grouped]
    if len(values)<4:return [],None
    # Rolling 3-period mean, evaluated only using history preceding each held-out point.
    errors=[abs(values[i]-statistics.mean(values[i-3:i])) for i in range(max(3,len(values)-3),len(values))]
    out=[];history=values[:]
    for i in range(1,4):
        v=max(0,statistics.mean(history[-3:]));history.append(v)
        out.append({'month':f'2026-{i:02d}','predicted':round(v,2)})
    return out,round(statistics.mean(errors),2)

def sigmoid(x):return 1/(1+math.exp(-max(-35,min(35,x))))
def churn_model(rows):
    train=[r for r in rows if r['month']<'2025-10'];test=[r for r in rows if r['month']>='2025-10']
    if not train or not test:return {}
    def x(r): return [1,r['severity']/5,r['negative'],r['resolved']]
    weights=[0.0]*4
    for _ in range(350):
        grad=[0.0]*4
        for r in train:
            v=x(r);err=sigmoid(sum(a*b for a,b in zip(v,weights)))-r['churn']
            for j in range(4):grad[j]+=err*v[j]
        for j in range(4):weights[j]-=.35*grad[j]/len(train)
    scored=[(sigmoid(sum(a*b for a,b in zip(x(r),weights))),r['churn']) for r in test]
    tp=sum(p>=.5 and y==1 for p,y in scored);fp=sum(p>=.5 and y==0 for p,y in scored);fn=sum(p<.5 and y==1 for p,y in scored)
    return {'train_rows':len(train),'test_rows':len(test),'test_accuracy':round(pct(sum((p>=.5)==bool(y) for p,y in scored),len(scored)),2),'precision':round(pct(tp,tp+fp),2),'recall':round(pct(tp,tp+fn),2),'test_churn_prevalence':round(pct(sum(y for _,y in scored),len(scored)),2),'coefficients':dict(zip(['intercept','severity_scaled','negative','resolved'],[round(w,5) for w in weights]))}

def insights(rows):
    result=[]; bygroup={g:[r for r in rows if r[GROUP]==g] for g in CONFIG['labels']}
    for g,data in bygroup.items():
        if not data:continue
        a=aggregate(data);a['group']=g
        if KIND=='finance':
            periods=sorted(data,key=lambda r:r['month']);a['revenue_change_pct']=pct(periods[-1]['revenue']-periods[0]['revenue'],periods[0]['revenue'])
            a['risk_flags']=int(a['margin']<10)+int(a['cash_flow']<0)+int(a['revenue_change_pct']<-10)
            a['expense_spike_months']=sum(periods[i]['expense']>1.15*periods[i-1]['expense'] for i in range(1,len(periods)))
        elif KIND=='workforce':
            a['lat'],a['lon']={'Illinois':(40.0,-89.0),'Texas':(31.0,-99.0),'California':(37.0,-120.0),'New York':(43.0,-75.0),'Florida':(28.0,-82.0),'Ohio':(40.0,-83.0)}[data[0]['state']]
            a['opportunity_score']=round(max(0,min(100,50+2*a['growth']+(a['wage']-65000)/2000-2*a['unemployment'])),2)
        elif KIND=='customer':a['high_severity_pct']=pct(sum(r['severity']>=4 for r in data),len(data))
        elif KIND=='health':
            n=total(data,'discharges');p=divide(total(data,'readmissions'),n);se=math.sqrt(divide(p*(1-p),n))
            a['readmission_ci_low']=100*max(0,p-1.96*se);a['readmission_ci_high']=100*min(1,p+1.96*se)
        elif KIND=='supply': 
            monthly=defaultdict(float)
            for r in data:monthly[r['month']]+=r['spend']
            vals=list(monthly.values());mean=statistics.mean(vals);sd=statistics.pstdev(vals)
            a['spend_anomaly_months']=sum(abs(v-mean)>2*sd for v in vals) if sd else 0
            a['share_total_spend_pct']=pct(a['spend'],total(rows,'spend'))
        elif KIND=='mobility':
            a['lat']=data[0]['lat'];a['lon']=data[0]['lon']
            durations=[divide(r['trip_minutes'],r['trips']) for r in data if r['trips']];median=statistics.median(durations) if durations else 0
            a['duration_anomalies']=sum(v>1.2*median for v in durations)
            bins=defaultdict(lambda:defaultdict(list))
            for r in data:bins[(r['month'],r['hour'])][r['weather']].append(r['trips'])
            effects=[pct(statistics.mean(b['Rain'])-statistics.mean(b['Clear']),statistics.mean(b['Clear'])) for b in bins.values() if b['Rain'] and b['Clear']]
            a['matched_rain_change_pct']=statistics.mean(effects) if effects else None;a['matched_strata']=len(effects)
        result.append(a)
    return result

def run(root=ROOT):
    raw=root/'data/raw.csv'; cleanfile=root/'data/clean.csv'; out=root/'outputs';out.mkdir(exist_ok=True)
    if not raw.exists():write_csv(raw,records(CONFIG),list(FIELDS))
    rows,rejects=clean(raw)
    if not rows:raise ValueError('No valid input records')
    types=FIELDS|({'negative':'INTEGER'} if KIND=='customer' else {})
    write_csv(cleanfile,rows,list(types));write_csv(out/'rejected_rows.csv',rejects,['id','reason'])
    dbpath=out/'analysis.sqlite'
    if dbpath.exists():dbpath.unlink()
    with sqlite3.connect(dbpath) as db:
        db.execute('CREATE TABLE observations ('+', '.join('"'+k+'" '+t+(' PRIMARY KEY' if k=='id' else '') for k,t in types.items())+')')
        db.executemany('INSERT INTO observations VALUES ('+','.join('?' for _ in types)+')',[[r[k] for k in types] for r in rows])
        db.executescript((root/'sql/analysis.sql').read_text())
        cur=db.execute('SELECT * FROM monthly_summary ORDER BY month, category')
        write_csv(out/'sql_monthly_summary.csv',[dict(zip([d[0] for d in cur.description],r)) for r in cur.fetchall()])
    forecasts,mae=forecast(rows)
    summary=insights(rows);write_csv(out/'group_analysis.csv',summary);write_csv(out/'forecast.csv',forecasts,['month','predicted'])
    views={}
    for g in ['All',*CONFIG['labels']]:
        subset=rows if g=='All' else [r for r in rows if r[GROUP]==g]
        trend=[{'month':m,'value':aggregate([r for r in subset if r['month']==m])[CONFIG['main']]} for m in MONTHS]
        for m in ['All',*MONTHS]:
            part=subset if m=='All' else [r for r in subset if r['month']==m]
            if not part:continue
            base=rows if m=='All' else [r for r in rows if r['month']==m]
            views[g+'|'+m]={'kpis':aggregate(part),'trend':trend,'comparison':insights(base),'records':len(part)}
    report={'project':CONFIG['name'],'synthetic':True,'audit':{'input':len(rows)+len(rejects),'accepted':len(rows),'rejected':len(rejects)},'kpis':aggregate(rows),'forecast':forecasts,'forecast_mae':mae,'forecast_metric':CONFIG['main'],'group_analysis':summary,'model':churn_model(rows) if KIND=='customer' else {},'views':views}
    (out/'report.json').write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    from dashboard import render
    render(root,CONFIG,report)
    print(f"{CONFIG['name']}: {len(rows)} valid, {len(rejects)} rejected; dashboard.html generated.")
    return report

if __name__=='__main__':run()
