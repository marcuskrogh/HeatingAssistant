import sys, json, numpy as np, pandas as pd
from datetime import datetime, timezone
sys.path.insert(0,'/workspace/HeatingAssistant')
from heatingassistant.engine.solar_model import room_solar_gains_from_exposure
d=pd.read_csv('living_15m_2026-11-08_2026-12-04.csv')
d['t']=pd.to_datetime(d.ts,unit='s',utc=True); d=d.set_index('t')
d=d[~d.index.duplicated()].reindex(pd.date_range(d.index.min(),d.index.max(),freq='15min',tz='UTC')).interpolate(limit=4)
om=json.load(open('openmeteo.json'))['hourly']
cc=pd.Series(np.array(om['cloud_cover'],float)/100.0,index=pd.to_datetime(om['time']).tz_localize('UTC'))
ccq=cc.reindex(cc.index.union(d.index)).interpolate('time').reindex(d.index)
raw=np.array([room_solar_gains_from_exposure(3.0,270.0,t.to_pydatetime(),55.81,12.36,cloud_cover=float(c)) for t,c in zip(d.index,ccq.values)])
# app smoothing: first-order filter, tau 3600 s, 900 s step
a=np.exp(-900/3600.0); f=np.zeros_like(raw); x=0.0
for i,v in enumerate(raw): x=a*x+(1-a)*v; f[i]=x
d['sol_fixed']=f; d['sol_fixed_raw']=raw; d['cloud']=ccq.values
fix_t=pd.Timestamp('2026-12-03T18:45Z')   # 2026.12.2 installed 19:42 local (location set)
post=d.index>fix_t+pd.Timedelta('2h')
print('post-fix app solar vs reconstruction: mean app %.1f mean rec %.1f corr %.3f'%(d.sol[post].mean(),d.sol_fixed[post].mean(),np.corrcoef(d.sol[post],d.sol_fixed[post])[0,1]))
print('pre-fix mean app (lat/lon 0) %.1f vs reconstructed %.1f W'%(d.sol[~post].mean(), d.sol_fixed[~post].mean()))
m=json.load(open('meter_hourly_2026-11-08_2026-12-05.json'))
pe=pd.Series({pd.Timestamp(r['start'],unit='ms',tz='UTC'):r['change']*1000.0 for r in m})
d['P_meter_hour']=pe.reindex(d.index.floor('h')).values
d.index.name='t'; d.to_csv('living_dataset_v2.csv')
print(len(d), d.isna().sum().to_dict())
