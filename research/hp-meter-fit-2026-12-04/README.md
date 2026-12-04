# Living-room heat pump: meter fit (2026-12-04)

Fit of the living-room pump against `sensor.heat_pump_energi` with
`power_scale` fixed at 1 (the plant no longer scales a heat pump).

Data: hourly meter energy 8 Nov to 1 Dec 2026 (`meter_hourly_cached.json`,
0.1 kWh resolution) and the app's 15-minute log of room temperature, command,
outdoor temperature and solar (`dataset_15m.csv`, not committed).
Train 8 to 24 Nov (408 h), test 25 Nov to 1 Dec (159 h).

## Result (`LIVING_HEAT_PUMP_METER_FIT` in `engine/room_fits.py`)

| parameter | value |
|---|---|
| max_power | 2340.4 W |
| cop_rated / cop_temp_ref | 5.859 at 7.0 degC (same Carnot curve as 8.5 at 15.7 degC) |
| min_load_fraction | 0.7201 |
| elec_temp_coeff | 0.08079 1/K |
| power_scale | 1.0 |

Electric model `P = P_rated * (m + (1-m) u) * (1 + c (T_ref - T_out))`,
with `P_rated = max_power / cop_rated` = 399.5 W.

| metric | train | test | live set, test |
|---|---|---|---|
| hourly R2 | 0.223 | 0.196 | 0.123 |
| hourly RMSE | 167 W | 227 W | 314 W |
| bias | 0 W | -35 W | -210 W |
| daily R2 | 0.861 | 0.705 | 0.111 |
| daily RMSE | 34 W | 63 W | 224 W |
| energy ratio | 1.00 | 0.94 | 0.61 |

The meter does not identify COP. A joint room and COP fit is flat in
held-out error for COP 2.6 to 5.9, so the existing COP curve is kept and only
the electric curve is fitted.

The unscaled pump gives about 1.95x the heat the live set models (mean
2311 W vs 1183 W over the data). The room must be rebalanced with it:
`LIVING_METER_FIT_ROOM` (UA 146.45 W/K, internal gain +82.7 W, thermal mass
200 MJ/K, solar 2.207). Free-run test-week RMSE at 4/12/24 h:
live 0.919/1.395/0.429 K, refit pump with live room 0.917/1.412/0.722 K,
refit pump with rebalanced room 0.914/1.376/0.421 K.

Neither constant is applied by any migration yet.
Script paths are box-local (`/workspace/heating/...`); adjust before re-running.
