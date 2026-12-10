import sys, math, numpy as np, pandas as pd
sys.path.insert(0,'/workspace/heating/ha-datasheet-hp')
from heatingassistant.engine.heat_sources.datasheet_hp import DatasheetHeatPumpModel
ds=DatasheetHeatPumpModel([[-25,2300],[-15,3200],[7,6300]],cop_rated=5.52,cop_rated_heat=3200,indoor_temp=24)
df=pd.read_csv('/workspace/heating/rooms/refit-2026-12-05/living_dataset_v3.csv',parse_dates=['t'])
def off(u):
    u=np.clip(u,1e-4,1-1e-4); return np.clip(1.5*(1+np.log(u/(1-u))/5),0,3)
df['off']=off(df.u.values)
df['pmax']=[ds.p_el_max(t) for t in df['T_out']]
df['share']=df.P_meter_hour/df.pmax
print(len(df), df[['u','off','T_out','P_meter_hour','share']].describe().round(3))
df['obin']=pd.cut(df.off,[-.01,0.3,0.8,1.2,1.6,2.0,2.5,3.01])
g=df.groupby('obin',observed=True).agg(n=('off','size'),off=('off','mean'),P=('P_meter_hour','mean'),share=('share','mean'),Tout=('T_out','mean'))
print(g.round(3))
A=np.c_[np.ones(len(df)),df.off]; c,res,_,_=np.linalg.lstsq(A,df.share,rcond=None); print('share = %.3f + %.3f*off'%tuple(c), 'corr',np.corrcoef(df.off,df.share)[0,1])
# also P vs off with T_out
A=np.c_[np.ones(len(df)),df.off,df.T_out]; c2=np.linalg.lstsq(A,df.P_meter_hour,rcond=None)[0]; print('P = %.1f + %.1f off + %.1f Tout'%tuple(c2))
