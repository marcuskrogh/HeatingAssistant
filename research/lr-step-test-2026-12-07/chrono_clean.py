import os,sys,json
exec(open('scoring2.py').read().split("# fit with the internal gain held")[0].replace("for k,v in Qs.items(): print","for k,v in []: print"))
exec(open('scoring2.py').read().split("# fit with the internal gain held")[1].split("out={}")[0])
tr=np.arange(N)<split; ok=~np.isnan(P)
def f(p,m): 
    a,b,k=p; pe=np.minimum((a+b*OFF[m])*(1+k*(7-To[m]))*P7,PMAX[m]); return pe-P[m]
m=tr&ok; p=least_squares(lambda q:f(q,m),[0.15,0.04,0.05],bounds=([0,0,-0.1],[1,0.5,0.3])).x
print('map fitted on data before 28 Nov only: a=%.3f b=%.4f k=%.3f'%tuple(p))
Q=M.heat_from_p(np.minimum((p[0]+p[1]*OFF)*(1+p[2]*(7-To))*P7,PMAX),To,24.0,par)
pr=fit2(Q,[(0,split)],600.0)[0]; r=score(pr,Q,split,N); print('room params (C,UA)',pr[:2],'chrono 6h %.3f 36h %.3f bias36 %.3f persistence %.3f/%.3f'%(r[6]['rmse'],r[36]['rmse'],r[36]['bias'],r[6]['pers'],r[36]['pers']))
# the meter-driven comparison with the same room fit
Qm=Qs['meter']; pm_=fit2(Qm,[(0,split)],600.0)[0]; rm=score(pm_,Qm,split,N); print('meter-driven chrono 6h %.3f 36h %.3f'%(rm[6]['rmse'],rm[36]['rmse']))
# adopted map (full-data) with the pre-28 Nov room fit
Qa=Qs['map_comb']; pa=fit2(Qa,[(0,split)],600.0)[0]; ra=score(pa,Qa,split,N); print('adopted map, chrono room fit: C,UA',pa[:2],'6h %.3f 36h %.3f bias36 %.3f'%(ra[6]['rmse'],ra[36]['rmse'],ra[36]['bias']))
json.dump(dict(map_pre28=p.tolist(),chrono_clean=dict(rmse6=r[6]['rmse'],rmse36=r[36]['rmse'],bias36=r[36]['bias'],pers6=r[6]['pers'],pers36=r[36]['pers'],C=pr[0],UA=pr[1]),meter=dict(rmse6=rm[6]['rmse'],rmse36=rm[36]['rmse']),adopted_chrono=dict(rmse6=ra[6]['rmse'],rmse36=ra[36]['rmse'],bias36=ra[36]['bias'],C=pa[0],UA=pa[1])),open('chrono_clean.json','w'),indent=1)
