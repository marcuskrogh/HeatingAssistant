"""Room re-fit and scoring with the measured actuation map (offset -> electrical share), driven by the logged command u.
Runs the existing machinery of research/lr-datasheet-refit-2026-12-05/refit_room_link.py without its main section."""
import os, sys, json, numpy as np
HERE=os.getcwd(); RES='/workspace/heating/ha-datasheet-hp/research/lr-datasheet-refit-2026-12-05'
os.chdir(RES); sys.path.insert(0,RES)
src=open('refit_room_link.py').read().split("split=int(")[0]
exec(src)
split=int((d.index<pd.Timestamp('2026-11-28',tz='UTC')).sum())
os.chdir(HERE)
SFIX=1.0
def offset_of_u(u):
    u=np.clip(u,1e-4,1-1e-4); o=np.clip(1.5*(1+np.log(u/(1-u))/5),0,3); return np.where(u<=0.0074,0.0,o)
OFF=offset_of_u(U)
par=M.anchored(BASE,5.52); PMAX=M.pel_max(To,24.0,par)
P7=float(M.pel_max(np.array([7.0]),24.0,par)[0]); KT=0.096
def pel_map(a,b):
    return np.minimum((a+b*OFF)*(1+KT*(7-To))*P7,PMAX)
def heat_map(a,b):
    return M.heat_from_p(pel_map(a,b),To,24.0,par)
Qs={'meter':heat_meter(5.52),'literal':heat_cmd_new(5.52),
    'map_step':heat_map(0.088,0.0537),'map_nov':heat_map(0.167,0.0204),'map_comb':heat_map(0.129,0.0344)}
PELS={'map_step':pel_map(0.088,0.0537),'map_nov':pel_map(0.167,0.0204),'map_comb':pel_map(0.129,0.0344),'literal':U*PMAX,'meter':P}
for k,v in Qs.items(): print(k,'mean heat %.0f W  mean elec %.0f W'%(v.mean(),np.nanmean(PELS[k])),flush=True)
# fit with the internal gain held
def fit2(Q,blocks,qi):
    SC2=np.array([1e7,50.0])
    full=lambda q: np.r_[q*SC2,[qi],[1.0]]
    r=lambda q: np.concatenate([tres(full(q),Q,starts(a,b,n,8),n) for a,b in blocks for n in (24,144) if b-a>n+2])
    s=least_squares(r,np.array([1.5e7,120.0])/SC2,bounds=(np.array([3e6,30])/SC2,np.array([3e7,300])/SC2),x_scale='jac')
    return full(s.x),None,None
def cv2(Q,qi=None):
    acc={6:[],36:[]};pers={6:[],36:[]};bias={6:[],36:[]};pars=[]
    for i,(a,b) in enumerate(blocks):
        tr=[bl for j,bl in enumerate(blocks) if j!=i]
        p=(fit2(Q,tr,qi) if qi is not None else fit(Q,tr))[0]; pars.append(p); s=score(p,Q,a,b)
        for h in (6,36): acc[h].append(s[h]['rmse']); pers[h].append(s[h]['pers']); bias[h].append(s[h]['bias'])
    return dict(rmse6=np.mean(acc[6]),rmse36=np.mean(acc[36]),pers6=np.mean(pers[6]),pers36=np.mean(pers[36]),bias36=np.mean(bias[36]),par_min=np.min(pars,0).tolist(),par_max=np.max(pars,0).tolist())
out={}
def rep(lab,Q,qi=None):
    r=cv2(Q,qi); tr=[(0,split)]
    p=(fit2(Q,tr,qi) if qi is not None else fit(Q,tr))[0]; r['chrono_params']=p.tolist(); r['chrono']=score(p,Q,split,N)
    pf=(fit2(Q,blocks,qi) if qi is not None else fit(Q,blocks))[0]; r['full_params']=pf.tolist()
    if qi is None:
        r['full_sd']=fit(Q,blocks)[2].tolist()
    out[lab]=r; print(lab,json.dumps({k:(round(v,3) if isinstance(v,float) else v) for k,v in r.items()},default=float),flush=True)
for k in ('map_comb','map_step','map_nov'):
    rep(k+'_gain600',Qs[k],600.0)
    rep(k+'_gainfree',Qs[k],None)
# installed 2026.12.5, driven by the logged u with its own map (as in the earlier report)
rep('installed_12_5',Q125) if False else None
r=cv2(Q125) if False else None
pi=np.array([2e8,146.45,82.7,2.207]) if False else None
json.dump(out,open('scoring2.json','w'),indent=1,default=float)
