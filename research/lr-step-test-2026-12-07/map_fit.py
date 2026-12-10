"""Offset -> electrical share map: step test (cumulative counter fit) + Nov-Dec hourly meter, joint linear fit."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0,'/workspace/heating/rooms/refit-2026-12-05'); sys.path.insert(0,'/workspace/heating/ha-datasheet-hp')
exec(open("counter_fit.py").read().split("def design")[0].replace("print(off.resample('30min').mean().round(2).to_string())",""))
pm5=ds.p_el_max(5.0); print('Pel_max(5C,24C indoor) = %.0f W, Q_max %.0f W'%(pm5,ds.q_max(5.0)))
# step test: P(t) = pm(T_out)*(a + b*offset(t-lag)); T_out 4-6 C -> pm ~ const; use pm(T_out(t))
To=series('sensor.heat_pump_outside_temperature').dropna()
Tg=To.reindex(grid.union(To.index)).ffill().reindex(grid).fillna(5.0)
pmg=pd.Series([ds.p_el_max(t) for t in Tg.values],index=grid)
res={}
for lag in (0,10,20,30):
    A=[]; 
    for t in tk:
        te=t-pd.Timedelta(minutes=lag); mask=(grid>=tk[0]-pd.Timedelta(minutes=lag))&(grid<te)
        pm=pmg[mask].values/1000/60.0; o=off[mask].values
        A.append([pm.sum(),(pm*o).sum()])
    A=np.array(A); Ad=(A-A[0])[1:]; yd=(ek-ek[0])[1:]
    sol=np.linalg.lstsq(Ad,yd,rcond=None)[0]; r=yd-Ad@sol
    cov=np.linalg.inv(Ad.T@Ad)*(0.1**2/12*2)
    res[lag]=(sol,np.sqrt(np.diag(cov)),np.sqrt((r**2).mean()))
    print('lag %2d  share = %.3f + %.4f*offset   se %.3f %.4f  rms %.3f kWh'%(lag,sol[0],sol[1],*np.sqrt(np.diag(cov)),res[lag][2]))
# Nov hourly
d=pd.read_csv('/workspace/heating/rooms/refit-2026-12-05/living_dataset_v3.csv',parse_dates=['t']).dropna(subset=['P_meter_hour'])
def offf(u):
    u=np.clip(u,1e-4,1-1e-4); return np.clip(1.5*(1+np.log(u/(1-u))/5),0,3)
d['off']=offf(d.u.clip(0,1).values); d['pm']=[ds.p_el_max(t) for t in d.T_out]; d['share']=d.P_meter_hour/d.pm
d['day']=d.t.dt.floor('D')
A=np.c_[np.ones(len(d)),d.off]; c=np.linalg.lstsq(A,d.share,rcond=None)[0]
days=d.day.unique(); bs=[]
rng=np.random.default_rng(1)
for _ in range(400):
    pick=rng.choice(days,len(days)); dd=pd.concat([d[d.day==x] for x in pick]);
    bs.append(np.linalg.lstsq(np.c_[np.ones(len(dd)),dd.off],dd.share,rcond=None)[0])
bs=np.array(bs); print('Nov-Dec: share = %.3f + %.4f*offset   (day-bootstrap se %.3f %.4f)  n=%d'%(c[0],c[1],*bs.std(0),len(d)))
# partial: offsets 0-3 only already; also T_out-matched subset 3-7C
m=(d.T_out>3)&(d.T_out<7); c3=np.linalg.lstsq(np.c_[np.ones(m.sum()),d.off[m]],d.share[m],rcond=None)[0]; print('Nov-Dec 3-7C only: %.3f + %.4f*off n=%d'%(c3[0],c3[1],m.sum()))
json.dump(dict(step={str(k):[v[0].tolist(),v[1].tolist(),float(v[2])] for k,v in res.items()},nov=dict(coef=c.tolist(),se=bs.std(0).tolist(),n=len(d)),pm5=pm5),open('map_fit.json','w'))
