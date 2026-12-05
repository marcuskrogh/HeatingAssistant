import numpy as np, json
from scipy.optimize import brentq, least_squares
import cop_model as M
K=M.K
# 1) thermodynamic part from the rated-frequency table, fixed aux 29 W (indoor fan, datasheet)
Q=[];P=[];To=[];Ti=[]
for tin,(qs,ps) in M.TAB.items():
    Q+=list(np.array(qs)*1000); P+=ps; To+=list(M.WB+M.DB_MINUS_WB); Ti+=[tin]*10
Q,P,To,Ti=map(np.array,(Q,P,To,Ti))
def scop(par, tin=20.0):
    tj=np.arange(-10,16); hj=np.array([1,25,23,24,27,68,91,89,165,173,240,280,320,357,356,303,330,326,348,335,315,215,169,151,105,74.])
    load=3200.0*(tj-16)/(-10-16); qd=np.minimum(load,M.q_max(tj)); pe=M.p_el_any(qd,tj,tin,par)
    return float((load*hj).sum()/((pe*hj).sum()+((load-qd)*hj).sum()))
res={}
for paux in (29.0,):
    r=lambda p:(M.p_el(Q,To,Ti,[p[0],0.0,p[1],paux,p[2]])-P)/P
    s=least_squares(r,[0.6,5,3],bounds=([0.1,0,0],[1,30,30]))
    base=[s.x[0],0.0,s.x[1],paux,s.x[2]]; print('table fit (aux 29 W): eta %.3f A %.2f K/kW b0 %.2f K, rel rms %.3f'%(s.x[0],s.x[1],s.x[2],np.sqrt(np.mean(r(s.x)**2))))
# 2) effective fixed loss so that SCOP_on = 5.2 with eta re-anchored to COP 5.52 at the rated point
def par_for(paux, cop_anchor=5.52):
    return M.anchored([base[0],0.0,base[2],paux,base[4]], cop_anchor)
f=lambda pa: scop(par_for(pa))-5.2
print('SCOP at aux 29 W:', scop(par_for(29.0)))
pa_star=brentq(f,0.0,400.0); par=par_for(pa_star)
print('effective fixed loss for SCOP 5.2: %.1f W'%pa_star, 'par', par, 'SCOP', scop(par))
# table reproduction with final par
rr=(M.p_el(Q,To,Ti,par)-P)/P; print('final model vs rated-frequency table: rel rms %.3f, max %.3f'%(np.sqrt(np.mean(rr**2)),np.abs(rr).max()))
for tin in (20,24):
    print('--- indoor',tin)
    for T in (-25,-15,-10,-5,0,2,7,12):
        qm=float(M.q_max(T)); pm=float(M.pel_max(T,tin,par))
        print('T %5.1f Qmax %5d Pelmax %5d COPmax %.2f | COP at 0.5/1.0/1.6/2.4/3.2/4.8 kW:'%(T,qm,pm,qm/pm),[round(float(M.cop(q,T,tin,par)),2) for q in (500,1000,1600,2400,3200,4800)])
json.dump(dict(eta=par[0],ac=par[1],ae=par[2],aux=par[3],b0=par[4],table_fit=list(map(float,s.x)),scop=scop(par)),open('cop_calib.json','w'),indent=1)
