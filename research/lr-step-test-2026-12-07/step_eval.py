"""Free-run of the room models over the step test (22:10 -> 04:10), driven by the offsets that were really applied."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0,'/workspace/heating/rooms/refit-2026-12-05'); sys.path.insert(0,'/workspace/heating/hp-unscaled'); sys.path.insert(0,'/workspace/heating/ha-datasheet-hp/research/lr-datasheet-refit-2026-12-05')
from scipy.optimize import least_squares
from st_load import *
import cop_model as M, json as _j
exec(open("counter_fit.py").read().split("def design")[0].replace("print(off.resample('30min').mean().round(2).to_string())",""))
from heatingassistant.engine.heat_sources.heat_pump import HeatPump
CAL=_j.load(open('/workspace/heating/ha-datasheet-hp/research/lr-datasheet-refit-2026-12-05/cop_calib.json')); par=M.anchored([CAL['eta'],CAL['ac'],CAL['ae'],CAL['aux'],CAL['b0']],5.52)
def st5(e):
    d=stats(e)['statistics']
    return pd.Series([x['mean'] for x in d],index=pd.DatetimeIndex([pd.Timestamp(x['start'],unit='ms',tz='UTC').tz_convert(TZ) for x in d]))
idx=pd.date_range('2026-12-06 22:10','2026-12-07 04:10',freq='5min',tz=TZ)
Troom=((st5('sensor.living_room_tempandhum_temppv')+st5('sensor.living_room_tempandhum2_temppv'))/2).reindex(idx)
Tout=st5('sensor.heat_pump_outside_temperature').reindex(idx).ffill().bfill()
ser=series('sensor.eriks_room_tempandhum_temppv').dropna(); Terik=ser.reindex(ser.index.union(idx)).ffill().reindex(idx).ffill().bfill()
offm=off.reindex(idx.union(off.index)).ffill().reindex(idx)
u_app=1/(1+np.exp(-5*(np.maximum(offm,0)/1.5-1))); u_app[offm<=0.01]=0.0
G_LINK=150.27
hp125=HeatPump('lr','LR',max_power=2340.4,cop_rated=5.859,cop_temp_ref=7.0,min_load_fraction=0.7201,elec_temp_coeff=0.08079,hvac_mode='heat_cool',cooling_cop=2.9)
PMAX=M.pel_max(Tout.values,24.0,par)
P7=float(M.pel_max(np.array([7.0]),24.0,par)[0]); KT=0.096
def pel_m(a,b,o): return np.minimum((a+b*o)*(1+KT*(7-Tout.values))*P7,PMAX)
def heat_s(s): return M.heat_from_p(s*PMAX,Tout.values,24.0,par)
Q={ 'installed_2026.12.5':np.array([hp125.thermal_power(u,t) for u,t in zip(u_app,Tout.values)]),
    'literal_datasheet':heat_s(u_app),
    'map_step':M.heat_from_p(pel_m(0.088,0.0537,offm.values),Tout.values,24.0,par),
    'map_comb':M.heat_from_p(pel_m(0.129,0.0344,offm.values),Tout.values,24.0,par)}
Pel={'literal_datasheet':u_app*PMAX,'map_step':pel_m(0.088,0.0537,offm.values),'map_comb':pel_m(0.129,0.0344,offm.values)}
DT=300.0
def run(C,UA,qi,Qh,T0):
    X=T0; out=[]
    for k in range(len(idx)):
        out.append(X); X=X+DT/C*(UA*(Tout.values[k]-X)+G_LINK*(Terik.values[k]-X)+qi+Qh[k])
    return np.array(out)
T0=Troom.iloc[0]; meas=Troom.values; ok=~np.isnan(meas)
def stats_(pred): e=(pred-meas)[ok]; return dict(rmse=float(np.sqrt(np.mean(e**2))),bias=float(e.mean()),end=float(e[-1]))
res={'persistence':stats_(np.full(len(idx),T0))}
SETS={'installed_2026.12.5':(2e8,146.45,82.7),'literal_datasheet':(19.96e6,129.14,600.0),'map_step':(19.96e6,129.14,600.0),'map_comb':(19.96e6,129.14,600.0)}
preds={}
for k,(C,UA,qi) in SETS.items(): preds[k]=run(C,UA,qi,Q[k],T0); res[k]=stats_(preds[k])
# diagnostic refit of C and UA on the step test alone (gain held 600 W and 0 W), new map
fits={}
for qi in (600.0,0.0):
    for k in ('map_comb',):
        f=lambda p: (run(p[0]*1e7,p[1]*50,qi,Q[k],T0)-meas)[ok]
        s=least_squares(f,[1.0,2.0],bounds=([0.05,0.4],[10,8])); fits[f'{k}_gain{int(qi)}']=dict(C=s.x[0]*1e7,UA=s.x[1]*50,rmse=float(np.sqrt(np.mean(s.fun**2))))
res['fits_step_only']=fits
# steady-state balance in the flat part of the +1 K block (00:30-02:10)
m=(idx>=pd.Timestamp('2026-12-07 00:30',tz=TZ))&(idx<pd.Timestamp('2026-12-07 02:10',tz=TZ))
dTdt=np.polyfit(np.arange(m.sum())*300.0,meas[m],1)[0]
Tm=np.nanmean(meas[m]); To_m=Tout.values[m].mean(); TE_m=Terik.values[m].mean()
P_m=float(pel_m(0.129,0.0344,np.nanmean(offm.values[m]))[m].mean()/np.mean(PMAX[m])); Qm=M.heat_from_p(P_m*np.mean(PMAX[m]),To_m,24.0,par)
bal={}
for qi in (0,300,600):
    for C in (20e6,):
        ua=(Qm+qi+G_LINK*(TE_m-Tm)-C*dTdt)/(Tm-To_m); bal[f'gain{qi}']=float(ua)
res['night_balance']=dict(T_room=float(Tm),T_out=float(To_m),T_erik=float(TE_m),dTdt_K_per_h=float(dTdt*3600),offset=float(np.nanmean(offm.values[m])),P_el_W=float(P_m*np.mean(PMAX[m])),Q_W=float(Qm),UA_for_gain=bal)
json.dump(res,open('step_eval.json','w'),indent=1)
print(json.dumps(res,indent=1))
import pickle; pickle.dump(dict(idx=idx,meas=meas,preds=preds,Q=Q,Pel=Pel,offm=offm.values,u_app=np.asarray(u_app),Tout=Tout.values,Terik=Terik.values),open('step_eval.pkl','wb'))

# --- which heat map explains the step response best? (C, UA free per map, gain 600 W held; and C,UA,gain free)
cmp={}
for k in Q:
    row={}
    for qi in (600.0,'free'):
        if qi=='free':
            f=lambda p: (run(p[0]*1e7,p[1]*50,p[2]*300,Q[k],T0)-meas)[ok]; x0=[0.3,2.0,1.0]; lb=[0.05,0.4,-2]; ub=[10,8,8]
        else:
            f=lambda p: (run(p[0]*1e7,p[1]*50,qi,Q[k],T0)-meas)[ok]; x0=[0.3,2.0]; lb=[0.05,0.4]; ub=[10,8]
        s=least_squares(f,x0,bounds=(lb,ub)); r=dict(C=s.x[0]*1e7,UA=s.x[1]*50,rmse=float(np.sqrt(np.mean(s.fun**2))))
        if qi=='free': r['gain']=s.x[2]*300
        row['gain600' if qi==600.0 else 'gainfree']=r
    cmp[k]=row
res['map_comparison']=cmp
# mean heat per block under each map (W): 22:10-00:10, 00:10-02:10, 02:10-04:10
blk=[('0 K','2026-12-06 22:15','2026-12-07 00:10'),('+1 K','2026-12-07 00:10','2026-12-07 02:10'),('+2 K','2026-12-07 02:10','2026-12-07 04:10')]
hb={}
for k in Q:
    hb[k]=[float(Q[k][(idx>=pd.Timestamp(a,tz=TZ))&(idx<pd.Timestamp(b,tz=TZ))].mean()) for _,a,b in blk]
res['block_mean_heat_W']=hb
json.dump(res,open('step_eval.json','w'),indent=1)
print(json.dumps(cmp,indent=1)); print(json.dumps(hb,indent=1))
