import os,sys,json
exec(open('scoring2.py').read().split("# fit with the internal gain held")[0].replace("for k,v in Qs.items(): print","for k,v in []: print"))
out={}
pf=[19.96e6,129.14,600.0,1.0]
for k in ('meter','map_step','map_nov','map_comb'):
    r=cv(Qs[k],fixed=pf); r['chrono']=score(np.array(pf),Qs[k],split,N); out[k]=r
    print(k,'fixed proposed room set: cv6 %.3f cv36 %.3f bias36 %.3f chrono %.3f/%.3f bias %.3f'%(r['rmse6'],r['rmse36'],r['bias36'],r['chrono'][6]['rmse'],r['chrono'][36]['rmse'],r['chrono'][36]['bias']))
json.dump(out,open('fixed_score2.json','w'),indent=1,default=float)
