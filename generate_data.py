from random import Random
import math
from datetime import date
def records(spec):
    r=Random(42); kind=spec["scenario"]; groups=spec["labels"]; rows=[]
    def add(month, **values): rows.append(dict(id=f"R{len(rows)+1:06d}",month=month,**values))
    for m in range(1,13):
        mo=f"2025-{m:02d}"
        for i,g in enumerate(groups):
            if kind=="finance":
                rev=round((130000+22000*i)*(1+(.018 if i!=0 else -.025)*(m-1))*r.uniform(.94,1.06),2)
                exp=round(rev*(.71+.05*i+(.025*m if i==0 else .002*m))*r.uniform(.97,1.03),2)
                cash=round(rev-exp-r.uniform(4000,18000),2)
                add(mo,company=g,revenue=rev,expense=exp,cash_flow=cash)
            elif kind=="workforce":
                state,industry=g.split(" • "); emp=round((12000+i*2700)*(1+.004*m+i*.0015*m)*r.uniform(.99,1.01))
                force=round(emp/(.94+.007*i))
                add(mo,market=g,state=state,industry=industry,employment=emp,labor_force=force,annual_wage=round((61000+i*4200)*(1+.0025*m)*r.uniform(.98,1.02),2))
            elif kind=="customer":
                for j in range(35+i*4):
                    sev=r.choices([1,2,3,4,5],[28,25,22,15,10])[0]; neg=r.random()<.18+.13*sev
                    msg=r.choice(["charged twice and no refund","terrible delay and bad response","broken item and unresolved issue","frustrated by poor service"]) if neg else r.choice(["helpful support and quick response","good service and resolved issue","request for account information","delivery status inquiry"])
                    resolved=int(r.random()<.95-.09*sev); hours=round(r.uniform(2,12)*sev,1) if resolved else 0
                    probability=1/(1+math.exp(-(-3.5+.54*sev+1.1*neg-.6*resolved)))
                    add(mo,category=g,customer_id=f"C{m:02d}{i}{j:03d}",text=msg,severity=sev,resolved=resolved,resolution_hours=hours,churn=int(r.random()<probability))
            elif kind=="health":
                d=r.randint(200,450)+i*30; read=round(d*(.07+.018*i+r.uniform(-.015,.015))); visits=r.randint(400,750)
                survey=r.randint(80,180); cap=600+i*50
                add(mo,hospital=g,discharges=d,readmissions=read,visits=visits,wait_minutes=round(visits*(22+5*i+r.uniform(-4,4)),2),survey_responses=survey,positive_responses=round(survey*(.9-.045*i)),capacity=cap)
            elif kind=="supply":
                for cat in ["Electronics","Packaging"]:
                    qty=r.randint(300,900)*(3 if i==0 else 1); cost=(19 if cat=="Electronics" else 5)*(1+.035*i+.01*m)
                    orders=r.randint(25,65); late=round(orders*(.06+.04*(i==0)+.01*i+r.uniform(0,.04)))
                    add(mo,supplier=g,category=cat,quantity=qty,spend=round(qty*cost*r.uniform(.94,1.06),2),orders=orders,late_orders=late)
            else:
                centers=[(41.88,-87.63),(41.95,-87.66),(41.87,-87.73),(41.78,-87.63)]
                for day in [4,11,18,25]:
                    for hour in [7,9,12,17,19,22]:
                        weather=r.choices(["Clear","Rain","Snow"],[70,25,5] if m in [1,2,12] else [75,25,0])[0]
                        peak=hour in [7,9,17,19]; trips=max(0,round((44+7*i)*(1.6 if peak else 1)*(1.16 if weather=="Rain" else .85 if weather=="Snow" else 1)*r.uniform(.8,1.2)))
                        add(mo,zone=g,day=f"{mo}-{day:02d}",hour=hour,weather=weather,trips=trips,fare=round(trips*(11+2*i)*r.uniform(.9,1.1),2),trip_minutes=round(trips*(18+3*i+(4 if weather!="Clear" else 0)),2),lat=centers[i][0],lon=centers[i][1])
    # deliberate duplicate and invalid row make the ETL audit meaningful.
    rows.append(rows[0].copy()); bad=rows[1].copy();bad["id"]="INVALID";bad["month"]="";rows.append(bad)
    return rows
