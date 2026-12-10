import json, pandas as pd, numpy as np
D='/workspace/heating/rooms/step-test-2026-12-06/'
def load(e):
    d=json.load(open(D+e+'.json'))
    rows=[]
    for s in d['states']:
        rows.append((pd.Timestamp(s['last_updated']).tz_convert('Europe/Copenhagen'), s['state'], s.get('attributes',{})))
    return rows
def series(e):
    r=load(e)
    t=[x[0] for x in r]; v=[]
    for x in r:
        try: v.append(float(x[1]))
        except: v.append(np.nan)
    return pd.Series(v,index=pd.DatetimeIndex(t))
def stats(e):
    d=json.load(open(D+e+'.stats.5minute.json'))
    return d
