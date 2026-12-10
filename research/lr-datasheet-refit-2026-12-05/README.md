<!-- Copy of the analysis report; scripts in this folder reproduce it. Paths in the scripts point at the analysis box (/workspace/heating/...). -->
# Living Room: datasheet heat pump and room re-fit (5 Dec 2026)

Follows `re-estimation-after-2026.12.5.md`. Nothing is installed: the Home Assistant configuration is unchanged, and the new sets exist only as PROPOSED constants in the draft pull request.

## 1. What changed in the approach

- The meter-fitted 2340 W "max_power" is dropped. It was the heat the old map gave at full command (399.5 W electrical × COP 5.86), fitted to the energy meter. It is not a property of this heat pump.
- The heat pump is now modelled from the Mitsubishi documentation only (section 2). Nothing in it is fitted to the room or to the meter.
- Only the room is re-fitted: thermal capacity C, loss conductance UA, internal gain and solar factor.

## 2. Heat-pump model (MSZ-LN25VG indoor unit with MUZ-LN25VGHZ outdoor unit)

### 2.1 Capacity limit over the horizon

The maximum heat Q_max(T_out) is piecewise linear through three documented points and flat outside them:

| Outdoor | Q_max | Source |
|---|---|---|
| −25 °C | 2.3 kW | Mitsubishi UK M-series model list, operation-limit capacity (the same list gives 3.2 kW at −10 °C) |
| −15 °C | 3.2 kW | Product sheet: Hyper Heating keeps nominal capacity down to −15 °C |
| +7 °C | 6.3 kW | Product sheet: maximum heating capacity (range 1.0–6.3 kW) |

Below −25 °C the planner gives the pump no heat (the curve's first point is its operating limit). The planner evaluates Q_max at the forecast outdoor temperature of every step, so the heating limit over the horizon follows the outdoor forecast. Example: 6.3 kW at 7 °C, 5.31 kW at 0 °C, 3.2 kW at −15 °C.

### 2.2 COP against outdoor temperature and load

Steady modulation (Q ≥ 1.0 kW), heat Q in kW, temperatures in kelvin:

- T_c = T_in (condensing side)
- T_e = T_out − a·Q (evaporating side), a = 8.137 K/kW
- P_el(Q) = Q·(T_c − T_e) / (η·T_c) + P_aux

What each term does:

- η is a constant second-law efficiency (the fraction of the ideal reversed-Carnot COP).
- The approach a·Q makes the COP fall toward maximum output.
- P_aux is a fixed loss (fans, controls, inverter). It makes the COP fall at low output.

Below the 1.0 kW minimum the unit cycles. The model uses EN 14825 cycling degradation for air-to-air units, with part-load ratio CR = Q/1.0 kW and Cd = 0.25:

- COP(Q) = COP(1.0 kW)·(1 − Cd·(1 − CR))

How each constant was set:

| Constant | Value | How it is set | Source |
|---|---|---|---|
| a (approach slope) | 8.137 K/kW | Least squares on the rated-frequency HEAT table (indoor 15/21/26 °C, outdoor wet bulb −25 to +20 °C). The fit is 8.5 % RMS with a 29 W auxiliary load. | MUZ-LN25VGHZ service manual |
| P_aux (fixed loss) | 113.9 W | Solved so that the EN 14825 average-climate seasonal COP (SCOP, on-mode, Pdesignh 3.2 kW at −10 °C, indoor 20 °C) is 5.2 | Product sheet SCOP 5.2. The indoor fan alone is 29 W; the rest is an effective loss. |
| η | 0.915 | Solved so that COP = 5.52 at 3.2 kW, 7 °C outdoor dry bulb, 20 °C indoor | Product sheet COP 5.52 at nominal load |
| Q_min | 1.0 kW | Bottom of the modulation range | Product sheet |
| Cd | 0.25 | EN 14825 default | EN 14825 |
| Indoor temperature for the COP | 24 °C in operation | Assumption: the room's mean over the fit window is 24.3 °C. The rating point stays at 20 °C. | Room log |

Assumptions to know about:

- Outdoor dry bulb = wet bulb + 1 K when reading the service-manual table (the 7/6 °C rating convention).
- The rated-frequency table is at a fixed compressor speed. Once the fixed loss is calibrated to the seasonal COP, the model reproduces that table to only 18 % RMS (the table is not an operating curve). The datasheet points it must hit (COP 5.52, SCOP 5.2) are hit exactly.
- The cold-climate SCOP of 4.0 was not checked, because I did not have the EN 14825 cold-climate bin table at hand.
- The unit is a Nordic "HZ" variant. Its COP anchor comes from the Swedish product sheet. That is the main uncertainty, which is why the sensitivity check in section 5 exists.

Resulting COP at 20 °C indoor (24 °C indoor is about 0.3–0.6 lower):

| Outdoor | 0.5 kW | 1.0 kW | 1.6 kW | 2.4 kW | 3.2 kW | 4.8 kW | At Q_max (Q_max) |
|---|---|---|---|---|---|---|---|
| 7 °C | 4.54 | 5.19 | 5.94 | 5.93 | 5.52 | 4.59 | 3.88 (6.3 kW) |
| 0 °C | 4.00 | 4.57 | 5.15 | 5.13 | 4.82 | 4.10 | 3.89 (5.31 kW) |
| −15 °C | 3.18 | 3.64 | 4.00 | 3.99 | 3.80 | – | 3.80 (3.2 kW) |

### 2.3 Maximum electrical power and the command

- Maximum electrical power: P_el,max(T_out) = Q_max(T_out) / COP(Q_max, T_out). It is not fitted.
  - At 24 °C indoor this is 1695 W at 7 °C, 1428 W at 0 °C and 879 W at −15 °C.
- The command u is the share of maximum electrical power: P_el = u·P_el,max(T_out).
  - Heat = u × P_el,max(T_out) × COP(T_out, load).
  - Heat is the exact inverse of P_el(Q) (closed form) and is monotone in u.
- The electrical draw is linear in u at each outdoor temperature, so the planner's energy-cost code is unchanged.
  - It uses `elec_per_unit_heat` = P_el,max(7 °C) and `elec_temp_factor` = P_el,max(T)/P_el,max(7 °C).
- Heat is not linear in u. The planner's Jacobian now uses the local slope dQ/du, and the equilibrium command uses the exact inverse.
- Cooling is unchanged: P_el,max(rated) = 6300/5.52 = 1141 W × cooling COP 2.9 gives 3.3 kW (the datasheet cooling maximum is 3.5 kW).

## 3. Room data and fixes

- Window: 8 Nov 00:00 to 4 Dec 23:30 UTC, 15-minute samples (2589). Heat comes from the hourly energy meter (`sensor.heat_pump_energi`) through the COP model, using the measured room temperature as indoor. Mean heat is 2214 W, mean electrical power 453 W.
- **Solar bug.** Before 2026.12.2 (3 Dec 19:42) the app computed solar at latitude/longitude 0/0. The logged gain averaged 317 W and peaked after local sunset.
  - I recovered the cloud cover the app used by inverting the logged values, then recomputed the gain at 55.81 N, 12.36 E with the app's own medium/west preset.
  - The corrected mean is 36 W.
- **Erik's Room link.** The live app links Erik's Room and the Living Room at 150.27 W/K. Earlier Living Room fits ignored it. The fit now includes it, using the measured Erik's Room temperature (mean 1.3 K colder, about 190 W out of the Living Room). On its own this improved the 6 h error from 0.74 to 0.65 K.
- Outdoor temperature was checked against Open-Meteo: bias +0.13 K, correlation 0.99. It is not a source of error.

## 4. Fit and scores

Scoring:

- Leave-one-block-out uses 7 blocks of about 3.7 days each.
- Free-run forecasts of 6 h and 36 h start every hour. Windows across data gaps are dropped.
- The chronological test trains before 28 Nov and tests 28 Nov to 4 Dec.
- Persistence means "the temperature stays as it is now".

| Set | 6 h error (K) | 36 h error (K) | 36 h bias (K) | Chronological test, 6 h / 36 h (K) |
|---|---|---|---|---|
| **Proposed** (C 19.96 MJ/K, UA 129.14 W/K, internal 600 W held, solar 1.0 held) | **0.690** | **0.800** | −0.064 | 0.629 / 0.604 (bias +0.136) |
| Free internal gain (C 15.48 MJ/K, UA 191.6, internal 1907 W, solar 1.0) | 0.647 | 0.637 | −0.037 | 0.606 / 0.542 |
| Internal 300 W held | 0.718 | 0.887 | −0.076 | 0.653 / 0.626 |
| Internal 0 W held (C goes to its 30 MJ/K bound) | 0.740 | 0.961 | −0.081 | 0.679 / 0.663 |
| 2026.12.5 set as installed (C 200 MJ/K, UA 146.45, internal 82.7, old map) | 0.854 | 1.003 | −0.122 | 0.834 / 0.947 |
| 2026.12.4 set | 0.860 | 1.039 | −0.120 | 0.840 / 0.983 |
| Persistence | 0.879 | 1.071 | – | 0.858 / 1.067 |

All rows include the Erik's Room link. The old sets are scored on the solar they were fitted with.

Proposed set, with spread across the 7 cross-validation fits:

- C: 19.96 MJ/K (17.7–21.6)
- UA: 129.14 W/K (127.3–131.2)

**Why internal gain and solar are held, not fitted:**

- **Internal gain.** Left free, it climbs to 1.9 kW along a ridge with UA (correlation 0.99).
  - Over the same window the house meter shows 501.9 kWh in total and 293.6 kWh for the heat pump. Everything else in the house is about 322 W on average, including the Office and Erik's Room heaters.
  - The Tesla charger sub-meter (337.5 kWh) exceeds that remainder, so `sensor.total_power_consumption` apparently does not include it. The house figure is therefore uncertain.
  - Electricity plus four occupants cannot give 1.9 kW. I held the internal gain at 600 W, the physical upper estimate.
  - The free fit's extra constant heat points to something unmodelled (see decisions).
- **Solar factor.** Left free, it goes to 0 (its lower bound) and is not identified. The corrected November–December gain averages only 36 W. It is held at 1.0, which is the app's own medium/west preset.

### Acceptance

| Criterion | Proposed set |
|---|---|
| Beats persistence by at least 20 % | **Pass.** 21.5 % at 6 h and 25.3 % at 36 h (cross-validation); 26.7 % and 43.4 % in the chronological test |
| No parameter at a bound | **Pass for the fitted parameters** (C, UA). Internal gain and solar are held, not fitted. Fitted freely, internal gain does not hit a bound but is not physical, and solar goes to its lower bound. |
| 36 h bias under 0.3 K | **Pass.** −0.064 K (cross-validation), +0.136 K (chronological) |

`test_planner_tracks_logged_day`, 13 Nov replay with metered heat and the Erik's Room link:

- 24 h open-loop error is 0.72 K. It passes the 1.0 K limit.
- The night cooling rate fails. The model cools 0.14 K/h and the room held flat (0.00 K/h). The limit is 0.1 K/h, and no one-node set I tried passes (0.12–0.17 K/h).
  - The cause: at 22:00 night mode drops the air 1 K within an hour, and the room then holds flat on 200–300 W. One capacity cannot do both.
  - That check is now a separate strict expected-failure test with this reason. The fix is an air node plus a mass node.

## 5. COP sensitivity (anchor at 3.2 kW / 7 °C)

Internal gain is held at 600 W and solar at 1.0.

| COP anchor | Mean heat | C (MJ/K) | UA (W/K) | 6 h / 36 h error (K) | 36 h bias (K) | Chronological 6 h / 36 h (K) |
|---|---|---|---|---|---|---|
| 4.5 | 1872 W | 16.79 | 112.5 | 0.682 / 0.792 | −0.068 | 0.618 / 0.602 |
| **5.52** | 2214 W | 19.96 | 129.1 | 0.690 / 0.800 | −0.064 | 0.629 / 0.604 |
| 6.0 | 2373 W | 21.48 | 136.9 | 0.693 / 0.804 | −0.063 | 0.633 / 0.605 |

- The temperatures do not identify the COP: forecast errors change by less than 0.015 K.
- C and UA scale with the heat level, roughly in proportion to the COP anchor.
- All three anchors pass the acceptance criteria.

## 6. Actuator mismatch (needs a decision before any install)

- The app does not set the compressor load. It sets a setpoint offset on the unit's own thermostat (up to +3 K), and the unit decides the load.
- Against the datasheet maximum electrical power, the metered draw tells this story:

  | Condition | Mean metered draw / P_el,max |
  |---|---|
  | All samples | 0.29 |
  | Full command (u ≥ 0.95) | 0.33 |
  | Zero command (u ≤ 0.05) | 0.21 |

  The correlation between command and metered power is only 0.26.
- Read literally (u = share of maximum electrical power), the commands would mean 3.68 kW of average heat. The meter-derived figure is 2.21 kW.
- The old 2.3 kW came from this: it is what the unit delivers when the app asks for its maximum offset. It is not the unit's capacity.
- With the datasheet map, the planner would believe it has 6.3 kW at u = 1, while the setpoint-offset actuation delivers about a third of that. The estimator's disturbance state would have to absorb the gap.
- There is no live power sensor in Home Assistant, only the energy counter at 0.1 kWh resolution. A power-feedback loop would need a power sensor.

## 7. Planner weights (200 / 250 / 100 / 0)

I checked the weights in closed loop with HeatingAssistant's own planner (`closed_loop.py`). This is not Mirra: Mirra's Living Room plant does not have the datasheet pump yet.

The test plant:

- the proposed room set with the datasheet pump;
- the Erik's Room link, with measured Erik's Room temperatures;
- logged outdoor temperatures;
- 24 h from 2 Dec 04:00 Copenhagen time;
- setpoint 26, comfort offset 1 by day and 3 from 22:00 to 05:00;
- flat price.

The plant uses the planner's own heat map, so this checks tuning only. It does not include the actuator mismatch in section 6.

| Weights (rate / soft / soft-linear / tracking) | Band violation (K·h) | Largest violation (K) | Electricity (kWh) | Heat (kWh) | Command movement (RMS per step) |
|---|---|---|---|---|---|
| 200 / 250 / 100 / 0 (live) | 0.77 | 0.34 | 7.33 | 38.6 | 0.052 |
| 200 / 1000 / 300 / 0 | 0.47 | 0.29 | 7.41 | 38.8 | 0.072 |
| 50 / 250 / 100 / 0 | 0.64 | 0.30 | 7.45 | 39.2 | 0.067 |

What the runs show:

- **The live weights behave.** By day the planner holds 24.96–24.98 °C, just under the 25 °C band edge, on 2.0–2.3 kW of heat at commands of 0.22–0.28. That heat level matches the meter-derived 2.2 kW, which is a good plausibility check of the model.
- **Where the violations come from.**
  - Most come from riding about 0.03 K under the lower edge all day.
  - The largest single violation is at 05:00, when the band floor steps from 23 to 25 °C. The test passes only the current comfort offset, not the schedule ahead. The app knows its schedule, so in real use it can heat ahead of that step.
- **Stronger comfort weights help a little.** 1000 / 300 cut the violation by 40 % for 1 % more electricity and more command movement.
- **No re-tune is needed** for the new model. If Marcus wants the room to sit inside the band rather than on its edge, raise the soft-linear weight (for example to 300). This is a tuning choice, not a fix.


## 8. Proposed Home Assistant configuration (not installed)

Living Room room set:

- thermal_mass 19960000 J/K
- r_external 0.0077435 K/W (1/129.14)
- internal_gain 600 W
- solar_scale 1.0
- solar_exposure medium and solar_facing 270, as now

Erik's Room link unchanged: r 0.006655 K/W.

Living Room Heater (type heat_pump, hvac_mode heat_cool, cooling_cop 2.9; the other keys as now):

- max_power 6300
- cop_rated 5.52
- cop_temp_ref 7.0
- min_load_fraction 0
- elec_temp_coeff 0
- capacity_curve [[−25, 2300], [−15, 3200], [7, 6300]]
- cop_rated_heat 3200
- cop_rating_indoor 20
- cop_indoor_temp 24
- cop_approach_k_per_kw 8.137
- cop_aux_power 113.9
- min_heat 1000
- cycling_degradation 0.25

## 9. Decisions for Marcus

1. **Actuation.** Choose one:
   - (a) keep the setpoint-offset actuation and accept the mismatch (not recommended with the datasheet map);
   - (b) add a power sensor (for example a metering plug or clamp on the outdoor unit) and an inner loop that trims the offset until the metered power matches u·P_el,max;
   - (c) run a step test first (below) and map offset to power.
2. **Step test.** On a dry day with the house steady, hold offsets of 0, +1, +2 and +3 K for 2 h each, and log the energy counter and the unit's own room sensor (`sensor.heat_pump_room_temperature`, which reads 26.0 against the room's 24–25 °C).
   - This maps offset to power and also identifies C separately from UA. Today the ridge between UA and internal gain is the weak point of the fit.
3. **Internal gain.** Is there other heat in the open-plan zone (floor heating, a stove, a heated hall or kitchen)? If yes, the free-fit 1.9 kW may be real and the free set is better (0.647 / 0.637 K). If no, keep 600 W.
4. **Two-node room.** The night drop at 22:00 needs an air node plus a mass node. This is the next model step.
5. **COP anchor.** The HZ COP comes from the Swedish sheet. The results hold from 4.5 to 6.0.
