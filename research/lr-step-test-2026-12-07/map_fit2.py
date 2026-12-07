"""Offset + outdoor temperature map: P_el = (a + b*offset) * (1 + k*(7 - T_out)) * P_el_max(7 C), capped at P_el_max(T_out)."""
import sys, json, numpy as np, pandas as pd
from scipy.optimize import least_squares
sys.path.insert(0,'/workspace/heating/rooms/refit-2026-12-05'); sys.path.insert(0,'/workspace/heating/ha-datasheet-hp')
exec(open("counter_fit.py").read().split("def design")[0].replace("print(off.resample('30min').mean().round(2).to_string())",""))
P7=ds.p_el_max(7.0); print('Pel_max(7C)=%.0f'%P7)
d=pd.read_csv('/workspace/heating/rooms/refit-2026-12-05/living_dataset_v3.csv',parse_dates=['t']).dropna(subset=['P_meter_hour'])
u=d.u.clip(0,1).values; uu=np.clip(u,1e-4,1-1e-4); d['off']=np.where(u<=0.0074,0,np.clip(1.5*(1+np.log(uu/(1-uu))/5),0,3))
d['pm']=[ds.p_el_max(t) for t in d.T_out]; d['day']=d.t.dt.floor('D')
def pred(p,off,T): a,b,k=p; return np.minimum((a+b*off)*(1+k*(7-T))*P7, [ds.p_el_max(t) for t in T] if not np.isscalar(T) else ds.p_el_max(T))
def fitnov(df):
    f=lambda p: (pred(p,df.off.values,df.T_out.values)-df.P_meter_hour.values)
    return least_squares(f,[0.15,0.04,0.05],bounds=([0,0,-0.1],[1,0.5,0.3])).x
pn=fitnov(d); print('Nov: a=%.3f b=%.4f k=%.3f/K'%tuple(pn))
rng=np.random.default_rng(2); days=d.day.unique(); bs=[]
for _ in range(150):
    pick=rng.choice(days,len(days)); dd=pd.concat([d[d.day==x] for x in pick]); bs.append(fitnov(dd))
bs=np.array(bs); print('Nov bootstrap sd',bs.std(0).round(4)); print('corr',np.corrcoef(bs.T).round(2).tolist())
resid=pred(pn,d.off.values,d.T_out.values)-d.P_meter_hour.values; print('Nov rmse %.0f W (const-by-T only?)'%np.sqrt(np.mean(resid**2)),' corr',np.corrcoef(pred(pn,d.off.values,d.T_out.values),d.P_meter_hour.values)[0,1])
# alternative: no offset dependence (b=0) to see how much offset adds
f0=lambda p: (pred([p[0],0.0,p[1]],d.off.values,d.T_out.values)-d.P_meter_hour.values)
s0=least_squares(f0,[0.3,0.05]).x; r0=f0(s0); print('Nov, T only (b=0): rmse %.0f W, corr %.3f'%(np.sqrt(np.mean(r0**2)),np.corrcoef(pred([s0[0],0,s0[1]],d.off.values,d.T_out.values),d.P_meter_hour.values)[0,1]))
# step test: cumulative counter fit with the same T factor, free (a,b), k fixed from Nov
To_=series('sensor.heat_pump_outside_temperature').dropna(); Tg=To_.reindex(grid.union(To_.index)).ffill().reindex(grid).fillna(5.0)
res={}
for lag in (10,20,30):
    A=[]
    for t in tk:
        te=t-pd.Timedelta(minutes=lag); m=(grid>=tk[0]-pd.Timedelta(minutes=lag))&(grid<te)
        fT=(1+pn[2]*(7-Tg[m].values))*P7/1000/60.0; o=off[m].values
        A.append([fT.sum(),(fT*o).sum()])
    A=np.array(A); Ad=(A-A[0])[1:]; yd=(ek-ek[0])[1:]
    sol=np.linalg.lstsq(Ad,yd,rcond=None)[0]; cov=np.linalg.inv(Ad.T@Ad)*(0.1**2/12*2); res[lag]=(sol,np.sqrt(np.diag(cov)))
    print('step lag %d: a=%.3f b=%.4f  se %.3f %.4f'%(lag,*sol,*np.sqrt(np.diag(cov))))
ths=np.mean([res[l][0] for l in res],0); se=np.mean([res[l][1] for l in res],0)
print('step mean',ths,'se',se)
nse=bs.std(0)[:2]; diff=ths-pn[:2]; print('diff step-nov',diff)
v1=se**2+(0.5*abs(diff))**2; v2=nse**2+(0.5*abs(diff))**2; w1=1/v1;w2=1/v2; comb=(ths*w1+pn[:2]*w2)/(w1+w2); csd=np.sqrt(1/(w1+w2)); print('combined a,b',comb,'sd',csd)
k=pn[2]
for T in (-10,0,5,7):
    print('T=%d'%T,[round(float(pred([comb[0],comb[1],k],o,T if T>-99 else T))) for o in (0,1,2,3)],' Pmax',round(ds.p_el_max(T)))
json.dump(dict(P7=P7,nov=dict(a=pn[0],b=pn[1],k=pn[2],sd=bs.std(0).tolist()),step=dict(a=ths[0],b=ths[1],se=se.tolist()),comb=dict(a=comb[0],b=comb[1],sd=csd.tolist()),k=k,
   nov_rmse=float(np.sqrt(np.mean(resid**2))),nov_corr=float(np.corrcoef(pred(pn,d.off.values,d.T_out.values),d.P_meter_hour.values)[0,1]),
   nov_Tonly_rmse=float(np.sqrt(np.mean(r0**2))),nov_Tonly_corr=float(np.corrcoef(pred([s0[0],0,s0[1]],d.off.values,d.T_out.values),d.P_meter_hour.values)[0,1])),open('map_fit2.json','w'),indent=1)
