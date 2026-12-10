"""Room re-fit with the datasheet heat-pump model held fixed (heat inferred from the energy meter)."""
import sys, json, numpy as np, pandas as pd
from scipy.optimize import least_squares
import cop_model as M
sys.path.insert(0,'/workspace/heating/hp-unscaled')
from heatingassistant.engine.heat_sources.heat_pump import HeatPump
CAL=json.load(open('cop_calib.json'))
BASE=[CAL['eta'],CAL['ac'],CAL['ae'],CAL['aux'],CAL['b0']]
d=pd.read_csv('living_dataset_v3.csv',parse_dates=['t']).set_index('t').dropna(subset=['P_meter_hour'])
T=d['T'].values; To=d.T_out.values; S=d.sol_corr.values; U=d.u.clip(0,1).values; P=d.P_meter_hour.values; TE=d.T_erik.ffill().bfill().values
G_LINK=1.0/0.006654688227856524  # live Erik's Room <-> Living Room link, 150.27 W/K (Erik fit 2026-12-03)
N=len(T); DT=900.0
idx=np.arange(N); gaps=np.r_[False, np.diff(d.index.values).astype('timedelta64[s]').astype(int)>900]
def heat_meter(anchor):
    par=M.anchored(BASE,anchor); return M.heat_from_p(P,To,T,par)
def heat_cmd_new(anchor):  # command read as fraction of max electrical power (the literal map)
    par=M.anchored(BASE,anchor); pm=M.pel_max(To,24.0,par); return M.heat_from_p(U*pm,To,24.0,par)
hp125=HeatPump('lr','LR',max_power=2340.4,cop_rated=5.859,cop_temp_ref=7.0,min_load_fraction=0.7201,elec_temp_coeff=0.08079,hvac_mode='heat_cool',cooling_cop=2.9)
hp124=HeatPump('lr','LR',max_power=3589.0,cop_rated=8.5,cop_temp_ref=15.7,min_load_fraction=0.5,hvac_mode='heat_cool',cooling_cop=2.9)
Q125=np.array([hp125.thermal_power(u,t) for u,t in zip(U,To)]); Q124=np.array([hp124.thermal_power(u,t) for u,t in zip(U,To)])*0.6851
SOL_APP=d.sol.values  # the old sets were fitted on the logged (lat/lon 0) solar
def runs(p,Q,st,n,Sx=S):
    C,UA,qi,s=p; X=T[st].copy(); out=np.empty((n,len(st)))
    for j in range(n):
        k=st+j; X=X+DT/C*(UA*(To[k]-X)+G_LINK*(TE[k]-X)+qi+Q[k]+s*Sx[k]); out[j]=X
    return out
def starts(a,b,n,step=4):
    s=np.arange(a,b-n-1,step)
    # drop windows spanning a data gap
    cg=np.cumsum(gaps); return s[cg[s+n]==cg[s]]
def tres(p,Q,st,n): return (runs(p,Q,st,n)-np.stack([T[st+j+1] for j in range(n)])).ravel()
LO=[3e6,30,-600,0]; HI=[3e7,300,4000,3.0]; SC=np.array([1e7,50,300,1.0])
FIX={}  # index -> value held fixed (3 = solar factor, 2 = internal gain)
def fit(Q,blocks,p0=(8e6,100,0,0.3)):
    free=[i for i in range(4) if i not in FIX]
    def full(q):
        p=np.empty(4); p[free]=q*SC[free]
        for i,v in FIX.items(): p[i]=v
        return p
    r=lambda q: np.concatenate([tres(full(q),Q,starts(a,b,n,8),n) for a,b in blocks for n in (24,144) if b-a>n+2])
    s=least_squares(r,np.array(p0)[free]/SC[free],bounds=(np.array(LO)[free]/SC[free],np.array(HI)[free]/SC[free]),x_scale='jac')
    p=full(s.x); J=s.jac; cv_=np.linalg.pinv(J.T@J); sdf=np.sqrt(np.abs(np.diag(cv_)))
    sd=np.zeros(4); sd[free]=sdf*SC[free]; corr=np.zeros((4,4)); corr[np.ix_(free,free)]=cv_/np.outer(sdf,sdf)
    return p, corr, sd
def score(p,Q,a,b,Sx=S):
    o={}
    for h in (6,36):
        n=h*4; st=starts(a,b,n)
        e=runs(p,Q,st,n,Sx)[-1]-T[st+n]; pe=T[st]-T[st+n]
        o[h]=dict(rmse=float(np.sqrt(np.mean(e**2))),pers=float(np.sqrt(np.mean(pe**2))),bias=float(e.mean()))
    return o
edges=np.linspace(0,N,8).astype(int); blocks=[(edges[i],edges[i+1]) for i in range(7)]
def cv(Q,fixed=None,Sx=S):
    acc={6:[],36:[]};pers={6:[],36:[]};bias={6:[],36:[]};pars=[]
    for i,(a,b) in enumerate(blocks):
        p=np.array(fixed) if fixed is not None else fit(Q,[bl for j,bl in enumerate(blocks) if j!=i])[0]
        pars.append(p); s=score(p,Q,a,b,Sx)
        for h in (6,36): acc[h].append(s[h]['rmse']); pers[h].append(s[h]['pers']); bias[h].append(s[h]['bias'])
    return dict(rmse6=np.mean(acc[6]),rmse36=np.mean(acc[36]),pers6=np.mean(pers[6]),pers36=np.mean(pers[36]),bias36=np.mean(bias[36]),
                par_min=np.min(pars,0).tolist(),par_max=np.max(pars,0).tolist())
split=int((d.index<pd.Timestamp('2026-11-28',tz='UTC')).sum())
out={'N':N,'days':N/96,'split_index':split}
def report(lab,Q,fixed=None,Sx=S):
    r=cv(Q,fixed,Sx)
    p=np.array(fixed) if fixed is not None else fit(Q,[(0,split)])[0]
    r['chrono_params']=p.tolist(); r['chrono']=score(p,Q,split,N,Sx)
    if fixed is None:
        pf,corr,sd=fit(Q,blocks); r['full_params']=pf.tolist(); r['full_sd']=sd.tolist(); r['corr']=np.round(corr,2).tolist()
        r['at_bound']=[bool(i not in FIX and (abs(v-l)<1e-3*abs(h-l) or abs(v-h)<1e-3*abs(h-l))) for i,(v,l,h) in enumerate(zip(pf,LO,HI))]; r['fixed']={str(k):v for k,v in FIX.items()}
    out[lab]=r
    print(lab, json.dumps({k:(round(v,3) if isinstance(v,float) else v) for k,v in r.items() if k not in('corr',)}, default=float), flush=True)
for anc in (5.52,4.5,6.0):
    Qm=heat_meter(anc)
    print('anchor',anc,'mean meter heat %.0f W'%Qm.mean())
    for qi in (0.0,300.0,600.0):
        FIX={3:1.0,2:qi}; report(f'meter_heat_cop{anc}_solar1_qint{int(qi)}',Qm)
FIX={}
report('set_2026_12_5_as_installed',Q125,fixed=[2e8,146.45,82.7,2.207],Sx=SOL_APP)
report('set_2026_12_4',Q124,fixed=[2e8,42.11,-944.4,2.207],Sx=SOL_APP)
Qc=heat_cmd_new(5.52); print('literal command map: mean heat %.0f W vs meter %.0f W'%(Qc.mean(),heat_meter(5.52).mean()))
pm=M.pel_max(To,24.0,M.anchored(BASE,5.52)); out['meter_vs_command']=dict(mean_P_over_Pelmax=float(np.mean(P/pm)),mean_u=float(U.mean()),
   P_over_Pelmax_at_u_ge_0p95=float(np.mean((P/pm)[U>=0.95])),P_over_Pelmax_at_u_le_0p05=float(np.mean((P/pm)[U<=0.05])), corr_u_P=float(np.corrcoef(U,P)[0,1]))
print(out['meter_vs_command'])
json.dump(out,open('refit_room_phys.json','w'),indent=1,default=float)
