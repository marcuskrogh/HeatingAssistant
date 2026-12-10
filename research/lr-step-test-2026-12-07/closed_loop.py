"""Closed-loop check of the planner weights on the proposed Living Room set with the measured actuation (the plant uses the planner's own map).

Plant: one node, C 19.96 MJ/K, UA 129.14 W/K, internal gain 600 W, Erik link
150.27 W/K to a measured Erik's Room temperature, heat = datasheet pump at the
command (the planner's own map; the real unit's actuator mismatch is NOT in
this plant). Outdoor and Erik temperatures from the log, 2 Dec 2026 03:00Z on.
Setpoint 26, comfort offset 1 by day and 3 from 22:00 to 05:00 local.
"""
import sys, json, time
sys.path.insert(0, '/workspace/heating/ha-datasheet-hp')
import numpy as np, pandas as pd
from datetime import timezone
from heatingassistant.engine.control_loop import ControlEngine
from heatingassistant.engine.room_fits import LIVING_HEAT_PUMP_DATASHEET as HP, ERIK_LIVING_LINK_R
# Historical 7 Dec room fit. Removed from room_fits; not a shipping set.
ROOM = {"thermal_mass": 9.24e6, "r_external": 1.0 / 126.8, "internal_gain": 600.0, "solar_scale": 1.0}

lab, rate, soft, lin, track = sys.argv[1], *map(float, sys.argv[2:6])
hours = float(sys.argv[6]) if len(sys.argv) > 6 else 24
d = pd.read_csv('../lr-datasheet-refit-2026-12-05/living_dataset_v3.csv', parse_dates=['t']).set_index('t')
w = d.loc['2026-12-02 03:00':].iloc[: int(hours * 4) + 200]
C, UA, QI, G = ROOM['thermal_mass'], 1.0 / ROOM['r_external'], ROOM['internal_gain'], 1.0 / ERIK_LIVING_LINK_R
cfg = {
    "rooms": [{"name": "Living Room", "thermal_mass": C, "r_external": 1 / UA, "setpoint": 26.0,
               "comfort_offset": 1.0, "input_rate_of_movement_penalty": rate,
               "soft_constraint_weight": soft, "soft_constraint_linear_weight": lin,
               "tracking_weight": track}],
    "heat_sources": [dict(HP, name="hp", type="heat_pump", room="Living Room",
                          hvac_mode="heat_cool", cooling_cop=2.9)],
    "energy_weight": 0.001, "energy_price_weight": 250.0,
}
eng = ControlEngine(cfg)
eng.model.rooms["Living Room"].internal_gain = QI
pump = eng.heat_sources[0]
T = float(w['T'].iloc[0]); n = eng._controller.horizon
rows = []; t0 = time.time()
for k in range(int(hours * 4)):
    ts = w.index[k]; loc = ts.tz_convert('Europe/Copenhagen')
    night = loc.hour >= 22 or loc.hour < 5
    off = 3.0 if night else 1.0
    tout = w.T_out.values[k:k + n]; tout = np.r_[tout, [tout[-1]] * (n - len(tout))]
    eng.compute_actions({"Living Room": T}, float(tout[0]), {"Living Room": 26.0},
                        now=ts.to_pydatetime(), outdoor_forecast=list(map(float, tout)),
                        price_forecast=[1.0] * n, comfort_offsets={"Living Room": off})
    eng.mark_nmpc_busy(); plan = eng.solve_nmpc_blocking(); eng.apply_nmpc_result(plan)
    out = eng.compute_actions({"Living Room": T}, float(tout[0]), {"Living Room": 26.0},
                              now=ts.to_pydatetime(), outdoor_forecast=list(map(float, tout)),
                              price_forecast=[1.0] * n, comfort_offsets={"Living Room": off})
    u = float(out.get("hp", 0.0))
    q = pump.thermal_power(u, float(tout[0])); p = pump.electrical_power(u, float(tout[0])) if u >= 0 else pump.electrical_power(u, float(tout[0]))
    for _ in range(3):
        T += 300.0 / C * (UA * (tout[0] - T) + G * (w.T_erik.values[k] - T) + QI + q)
    viol = max(0.0, (26 - off) - T) + max(0.0, T - (26 + off))
    rows.append(dict(t=str(ts), T=T, u=u, q=q, p=p, off=off, viol=viol))
r = pd.DataFrame(rows)
res = dict(label=lab, weights=[rate, soft, lin, track], hours=hours,
           viol_Kh=float(r.viol.sum() / 4), max_viol=float(r.viol.max()),
           energy_kWh=float(r.p.clip(lower=0).sum() / 4 / 1000), heat_kWh=float(r.q.sum() / 4 / 1000),
           du_rms=float(np.sqrt(np.mean(np.diff(r.u) ** 2))), T_mean=float(r['T'].mean()),
           T_min=float(r['T'].min()), T_max=float(r['T'].max()), cooling_steps=int((r.u < -0.01).sum()),
           wall_s=time.time() - t0)
r.to_csv(f'cl_{lab}.csv', index=False); json.dump(res, open(f'cl_{lab}.json', 'w'), indent=1)
print(json.dumps(res))
