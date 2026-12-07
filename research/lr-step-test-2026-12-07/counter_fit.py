"""Cumulative-counter fit of electrical power per offset block (step test 6-7 Dec 2026)."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0,'/workspace/heating/rooms/refit-2026-12-05'); sys.path.insert(0,'/workspace/heating/ha-datasheet-hp')
from st_load import *
from heatingassistant.engine.heat_sources.datasheet_hp import DatasheetHeatPumpModel
ds=DatasheetHeatPumpModel([[-25,2300],[-15,3200],[7,6300]],cop_rated=5.52,cop_rated_heat=3200,indoor_temp=24)
TZ='Europe/Copenhagen'
cl=load('climate.living_room_heatpump_heatpumpmv')
rows=[(t,a.get('temperature'),a.get('current_temperature'),s) for t,s,a in cl]
# effective offset (setpoint - unit reading) as step function, from climate rows
t0=pd.Timestamp('2026-12-06 21:00',tz=TZ)
def eff_offset(t):
    last=None
    for r in rows:
        if r[0]<=t: last=r
    if last is None or last[1] is None or last[2] is None: return np.nan
    return last[1]-last[2]
grid=pd.date_range('2026-12-06 21:00','2026-12-07 04:14',freq='1min',tz=TZ)
off=pd.Series([eff_offset(t) for t in grid],index=grid)
# unavailable gap: offset unknown; carry 2 K (setpoint 27, unit 25) as the script had set
off=off.fillna(2.0)
E=series('sensor.heat_pump_energi').dropna()
E=E[E.index>pd.Timestamp('2026-12-06 21:30',tz=TZ)]
print(off.resample('30min').mean().round(2).to_string())
tk=E.index; ek=E.values
def design(lag_min, edges):
    # columns: integral of 1{offset in bin} over [t0, tk - lag]
    A=[]
    for t in tk:
        te=t-pd.Timedelta(minutes=lag_min)
        seg=off[(off.index>=tk[0]-pd.Timedelta(minutes=lag_min))&(off.index<te)]
        A.append([ (np.logical_and(seg.values>=lo,seg.values<hi)).sum()/60.0 for lo,hi in edges])
    return np.array(A)
edges=[(-9,0.75),(0.75,1.5),(1.5,2.5),(2.5,9)]
def fit(lag, edges=edges, shared_pre=False):
    A=design(lag,edges)
    # unknowns: P per bin [kW] ; E at first reading is the anchor -> use differences to first reading
    Ad=A-A[0]; yd=ek-ek[0]
    Ad=Ad[1:]; yd=yd[1:]
    keep=Ad.sum(0)>0.2
    sol,res,rk,sv=np.linalg.lstsq(Ad[:,keep],yd,rcond=None)
    r=yd-Ad[:,keep]@sol
    cov=np.linalg.inv(Ad[:,keep].T@Ad[:,keep])*(0.1**2/12*2)   # difference of two roundings
    return keep,sol,np.sqrt(np.diag(cov)),np.sqrt((r**2).mean()),Ad
for lag in (0,10,20,30):
    keep,sol,se,rms,Ad=fit(lag)
    print('lag',lag,'bins',[e for e,k in zip(edges,keep) if k],'P[W]',(sol*1000).round(0),'se',(se*1000).round(0),'rms resid kWh',round(rms,3))
