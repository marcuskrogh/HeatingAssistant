import os,sys,json
exec(open('scoring.py').read().split("# fit with the internal gain held")[0].replace("for k,v in Qs.items(): print","for k,v in []: print"))
out={}
# 1. how well do the maps predict the hourly metered power
Pm=P
for k,pel in (('literal',U*PMAX),('map_step',(0.104+0.0698*OFF)*PMAX),('map_comb',(0.166+0.0502*OFF)*PMAX)):
    ok=~np.isnan(Pm); out['pel_'+k]=dict(corr=float(np.corrcoef(pel[ok],Pm[ok])[0,1]),rmse=float(np.sqrt(np.mean((pel[ok]-Pm[ok])**2))),bias=float(np.mean(pel[ok]-Pm[ok])),meanP=float(pel[ok].mean()))
out['pel_meter_mean']=float(np.nanmean(Pm)); out['pel_const_rmse']=float(np.nanstd(Pm))
print(json.dumps(out,indent=1))
# 2. installed model driven by logged u (as in the earlier report) via its own heat map, C free to 2e8 like the live set
LO[0]=3e6; HI[0]=3e7
def cvC(Q,qi,hiC):
    global HI
    HI=[hiC,300,4000,3.0]
    SC2=np.array([1e7 if hiC<=3e7 else 5e7,50.0])
    def fit3(blocks_):
        full=lambda q: np.r_[q*SC2,[qi],[1.0]]
        r=lambda q: np.concatenate([tres(full(q),Q,starts(a,b,n,8),n) for a,b in blocks_ for n in (24,144) if b-a>n+2])
        s=least_squares(r,np.array([1.5e7,120.0])/SC2,bounds=(np.array([3e6,30])/SC2,np.array([hiC,300])/SC2),x_scale='jac'); return full(s.x)
    acc={6:[],36:[]};b36=[];pars=[]
    for i,(a,b) in enumerate(blocks):
        p=fit3([bl for j,bl in enumerate(blocks) if j!=i]); pars.append(p); s=score(p,Q,a,b)
        for h in (6,36): acc[h].append(s[h]['rmse'])
        b36.append(s[36]['bias'])
    return dict(rmse6=float(np.mean(acc[6])),rmse36=float(np.mean(acc[36])),bias36=float(np.mean(b36)),par_min=np.min(pars,0).tolist(),par_max=np.max(pars,0).tolist())
for k in ('map_step','map_comb'):
    out['wideC_'+k]=cvC(Qs[k],600.0,2e8); print(k,'C bound 200 MJ/K',out['wideC_'+k],flush=True)
# 3. installed set, chronological and cv scores (fixed params) -- recompute for the table
pI=[2e8,146.45,82.7,2.207]
r=cv(Q125,fixed=pI,Sx=SOL_APP); out['installed']=r; print('installed',r)
rp=score(np.array(pI),Q125,split,N,SOL_APP); out['installed_chrono']=rp; print(rp)
json.dump(out,open('extra.json','w'),indent=1,default=float)
