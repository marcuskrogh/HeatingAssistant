import sys, numpy as np, pandas as pd
sys.path.insert(0,'/workspace/HeatingAssistant')
from heatingassistant.engine.solar_model import room_solar_gains_from_exposure as G
d=pd.read_csv('living_dataset_v2.csv',parse_dates=['t']).set_index('t')
a=np.exp(-900/3600.0)
s=d.sol.values; raw=np.r_[s[0], (s[1:]-a*s[:-1])/(1-a)]; raw=np.clip(raw,0,None)
fix_t=pd.Timestamp('2026-12-03T18:45Z'); pre=d.index<=fix_t
cgrid=np.linspace(0,1,51); c_rec=np.full(len(d),np.nan)
for i,(t,r) in enumerate(zip(d.index,raw)):
    if not pre[i]: continue
    g=np.array([G(3.0,270.0,t.to_pydatetime(),0.0,0.0,cloud_cover=c) for c in cgrid])
    if g[0]<=1.0: continue
    j=np.argmin(np.abs(g-r)); c_rec[i]=cgrid[j]
cr=pd.Series(c_rec,index=d.index)
ok=cr.notna()&pre
print('recovered cloud samples',ok.sum(),'corr with open-meteo %.2f'%np.corrcoef(cr[ok],d.cloud[ok])[0,1], 'mean rec %.2f om %.2f'%(cr[ok].mean(),d.cloud[ok].mean()))
# cloud to use: recovered where available (pre-fix daytime at lat0), app value post-fix, else hourly-interpolated recovered, else open-meteo
cl=cr.copy(); cl=cl.interpolate(limit=8).fillna(d.cloud)
newraw=np.array([G(3.0,270.0,t.to_pydatetime(),55.81,12.36,cloud_cover=float(c)) for t,c in zip(d.index,cl.values)])
f=np.zeros_like(newraw); x=0.0
for i,v in enumerate(newraw): x=a*x+(1-a)*v; f[i]=x
d['sol_corr']=np.where(pre,f,d.sol.values)
print('mean sol: app(as logged) %.1f, corrected %.1f; post-fix app %.1f'%(d.sol.mean(),d.sol_corr.mean(),d.sol[~pre].mean()))
d.to_csv('living_dataset_v2.csv')
