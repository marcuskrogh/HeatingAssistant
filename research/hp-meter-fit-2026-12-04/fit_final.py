"""Final living-room pump re-fit with the new HeatPump class (power_scale fixed at 1).

Electric curve fitted to sensor.heat_pump_energi (hourly), COP curve kept (not identifiable
from meter + room data, see fit_results.json / fixed_cop_results.json). Room balance kept by
moving UA and internal gain so that UA*(T-To) - qint absorbs the change in modelled heat.
"""
import json, sys
import numpy as np, pandas as pd
from scipy.optimize import least_squares
sys.path.insert(0, '/workspace/heating/hp-unscaled')
from heatingassistant.engine.heat_sources.heat_pump import HeatPump

d = pd.read_csv('/workspace/heating/lr-model/dataset_15m.csv')
d['t'] = pd.to_datetime(d.ts, unit='s', utc=True); d = d.set_index('t'); d['u'] = d.u.clip(0, 1)
meter = json.load(open('meter_hourly_cached.json'))
pe = pd.Series({pd.Timestamp(r['start'], unit='ms', tz='UTC'): r['change'] * 1000.0 for r in meter})
h = d[['u', 'T_out', 'T', 'sol']].resample('1h').mean(); h['P'] = pe.reindex(h.index); h = h.dropna()
split = pd.Timestamp('2026-11-25', tz='UTC'); tr, te = h[h.index < split], h[h.index >= split]
REF = 7.0
COP_REF = 8.5 * (308.15 - (15.7 + 273.15)) / (308.15 - (REF + 273.15))  # same Carnot curve as live, at 7 C

def pump(p_rated, m, c):
    return HeatPump('lr', 'Living Room', max_power=p_rated * COP_REF, cop_rated=COP_REF, cop_temp_ref=REF,
                    min_load_fraction=m, elec_temp_coeff=c, hvac_mode='heat_cool', cooling_cop=2.9)
def pred(par, df):
    hp = pump(*par)
    return np.array([hp.electrical_power(u, t) for u, t in zip(df.u.values, df.T_out.values)])
sol = least_squares(lambda p: pred(p, tr) - tr.P.values, [420, 0.5, 0.03], bounds=([50, 0, 0], [3000, 0.95, 0.3]))
par = sol.x
def metrics(y, f, idx):
    dd = pd.DataFrame({'y': y, 'f': f}, index=idx).resample('1D').mean().dropna()
    return dict(hourly_r2=round(1 - np.var(y - f) / np.var(y), 3), hourly_rmse_W=round(float(np.sqrt(np.mean((y - f) ** 2))), 1),
                bias_W=round(float(np.mean(f - y)), 1), daily_r2=round(1 - np.var(dd.y - dd.f) / np.var(dd.y), 3),
                daily_rmse_W=round(float(np.sqrt(np.mean((dd.y - dd.f) ** 2))), 1), energy_ratio=round(float(f.sum() / y.sum()), 3), n_hours=len(y))
live = HeatPump('lr', 'Living Room', max_power=3589.0, cop_rated=8.5, cop_temp_ref=15.7, min_load_fraction=0.5, hvac_mode='heat_cool', cooling_cop=2.9)
old_el = lambda df: np.array([live.electrical_power(u, t) for u, t in zip(df.u.values, df.T_out.values)])
hp = pump(*par)
out = dict(
    fitted=dict(max_power_W=round(par[0] * COP_REF, 1), cop_rated=round(COP_REF, 3), cop_temp_ref=REF,
                min_load_fraction=round(par[1], 4), elec_temp_coeff=round(par[2], 5), power_scale=1.0,
                electric_at_full_load_ref_W=round(par[0], 1)),
    electric_fit=dict(train=metrics(tr.P.values, pred(par, tr), tr.index), test=metrics(te.P.values, pred(par, te), te.index)),
    live_set_electric=dict(train=metrics(tr.P.values, old_el(tr), tr.index), test=metrics(te.P.values, old_el(te), te.index)),
)
# operating table
tab = []
for T in (-5, 0, 2, 4, 7, 10):
    row = dict(T_out=T, cop=round(hp.cop(T), 2))
    for u in (0.0, 1.0):
        q = hp.thermal_power(u, T); p = hp.electrical_power(u, T)
        row[f'heat_u{int(u)}_W'] = round(q); row[f'elec_u{int(u)}_W'] = round(p); row[f'heat_over_elec_u{int(u)}'] = round(q / p, 2)
    row['live_heat_u1_W(scaled .6851)'] = round(live.thermal_power(1.0, T) * 0.6851)
    tab.append(row)
out['table'] = tab
# room re-parameterisation keeping the balance: dQ = Q_new - Q_live_scaled ~ a*(T - To) + b
q = d[['u', 'T_out', 'T', 'sol']].dropna()
Qn = np.array([hp.thermal_power(u, t) for u, t in zip(q.u, q.T_out)])
Ql = np.array([live.thermal_power(u, t) * 0.6851 for u, t in zip(q.u, q.T_out)])
dQ = Qn - Ql
X = np.c_[q['T'].values - q.T_out.values, np.ones(len(q))]
(a, b), *_ = np.linalg.lstsq(X, dQ, rcond=None)
resid = dQ - X @ np.array([a, b])
out['room_rebalance'] = dict(UA_W_per_K=round(42.11 + a, 2), internal_gain_W=round(-944.4 - b, 1),
                             note='UA*(T-To) - q_int absorbs the extra modelled heat; solar 2.207 and C 200 MJ/K unchanged',
                             residual_rms_W=round(float(np.sqrt(np.mean(resid ** 2))), 1), mean_extra_heat_W=round(float(dQ.mean()), 1),
                             mean_heat_new_W=round(float(Qn.mean()), 1), mean_heat_live_W=round(float(Ql.mean()), 1))
# free-run score (same procedure as the live set) with new pump + rebalanced room
DT = 900.0; C = 200e6
TY = q['T'].values.astype(float); TO = q.T_out.values.astype(float); SOL = q.sol.values.astype(float)
itest = int((q.index < split).sum()); N = len(TY)
def score(Q, room, i0, i1, hours):
    UA, qint, s = room; n = int(hours * 4); e = []
    for i in range(i0, i1 - n, 4):
        x = float(TY[i])
        for k in range(i, i + n):
            x += DT / C * (UA * (TO[k] - x) + qint + Q[k] + s * SOL[k])
        e.append(x - TY[i + n])
    e = np.array(e); return [round(float(np.sqrt(np.mean(e ** 2))), 3), round(float(e.mean()), 3)]
room_live = (42.11, -944.4, 2.207); room_new = (42.11 + a, -944.4 - b, 2.207)
out['room_scores_rmse_bias_K'] = {
    'live pump + live room': {f'{hh}h': {'train': score(Ql, room_live, 0, itest, hh), 'test': score(Ql, room_live, itest, N, hh)} for hh in (4, 12, 24)},
    'refit pump + live room (no rebalance)': {f'{hh}h': {'train': score(Qn, room_live, 0, itest, hh), 'test': score(Qn, room_live, itest, N, hh)} for hh in (4, 12, 24)},
    'refit pump + rebalanced room': {f'{hh}h': {'train': score(Qn, room_new, 0, itest, hh), 'test': score(Qn, room_new, itest, N, hh)} for hh in (4, 12, 24)},
}
json.dump(out, open('final_fit.json', 'w'), indent=1)
print(json.dumps(out, indent=1))
