# Living Room step test: analysis and actuation rework (7 Dec 2026)

Data: `/workspace/heating/rooms/step-test-2026-12-06/` (6 Dec 22:00 to 7 Dec 04:14, Copenhagen time). Work files, scripts and figures: `/workspace/heating/rooms/step-test-analysis-2026-12-07/`, and the same in the draft pull request #750 under `research/lr-step-test-2026-12-07/`. Nothing is merged, released or installed; Home Assistant was only read.

## 1. Short answer

- **Offset to power.** The setpoint offset is a weak actuator. At 7 °C outdoors the unit draws about 0.13 of its maximum electrical power at offset 0 K and 0.23 at +3 K, which is 220 W and 395 W of 1696 W. Outdoor temperature moves the draw more than the offset does: 9.6 % more power per kelvin colder.
- **Offset to heat.** Through the datasheet COP this is about 1.3 kW of heat at 0 K and 2.5 kW at +3 K at 5 °C outdoors (table in section 3). The unit's rated maximum is not reachable by the offset in mild weather. The earlier "command = share of maximum electrical power" map was wrong by a factor of 2.4 at full command.
- **Scores.** With the new map, driven by the logged command only (no meter in the loop), the Living Room model beats the installed set and persistence. Leave-one-block-out free-run error is 0.57 K at 6 h and 0.75 K at 36 h, against 0.85 / 1.00 K for the installed 2026.12.5 set and 0.88 / 1.07 K for persistence (section 5).
- **Install?** Not yet. It is better than the installed set on every score, but two things are unsettled and a short repeat test would settle them (section 7): the power at 0 K (the two data sources differ by a factor of 2), and the split between loss conductance and internal gain. The planner check also shows the floor makes the planner use the cooling branch in `heat_cool` mode (section 8). Installing also needs Marcus's yes.

## 2. What was measured, and what the missing blocks cost

The three valid blocks (0 K, +1 K, +2 K) ran at 4 to 6 °C outdoors, overcast, with the doors and window closed. The energy counter has 0.1 kWh resolution and updated every 30 minutes (41 min once), so each block holds 4 to 5 readings.

How the power per block was read: a fit of the cumulative counter against the applied offset, not differences of two readings. The offset that really reached the unit was setpoint minus the unit's own reading (the pump's `current_temperature`). It is not the planned offset: the unit reading fell from 26 to 24 °C during the 0 K block and the script wrote every 15 minutes, so the "0 K" block ran at an effective +0.3 to +1.0 K. I used the effective offset throughout. The counter lag against the real draw is not known; the table shows 10 to 30 minutes.

| Effective offset | Mean power (W) at 5 °C, lag 10 / 20 / 30 min | Uncertainty (1 sigma) |
|---|---|---|
| about 0.4 K (the 0 K block) | 252 / 231 / 199 | ±35 W |
| about 1.0 K | 245 / 264 / 291 | ±31 W |
| 2.0 K | 416 / 426 / 441 | ±32 W |
| 3.0 K (only the 26 minutes of the app's own +3 K before 22:09) | 507 / 477 / 466 | ±60 W |

Plain interval differences agree: 250 W (0 K), 300 W (+1 K), 395 W (+2 K, includes the 15 minute gap where the pump was unavailable). During that gap the counter has no reading; I assumed the offset stayed +2 K, because the setpoint stayed at 27.

**What the missing +3 K and return-to-0 K blocks cost:**

- **No clean +3 K point.** The top of the map rests on 26 minutes before the test and on the multi-week meter. The multi-week meter does cover +3 K well (822 quarter-hour rows at 2.5 K or more), so the top is known to about ±60 W (±300 W of heat) at 5 °C. What is lost: whether the power saturates between +2 and +3 K, and any value above +3 K.
- **No clean 0 K level.** The 0 K block started one hour after +3 K and the room was still cooling, so the unit's floor is the least certain number: 179 W from the step test (a fit of the three blocks) against 338 W from the multi-week meter at 5 °C. That is 0.8 against 1.8 kW of heat. The planner uses exactly this floor whenever it wants little heat.
- **No decay after a long heating block.** The return-to-0 K block would have given the cooling curve after sustained heat, which separates the room's fast and slow capacities. The first 0 K block gave a partial substitute: it identified the fast capacity (below).
- **No second steady state.** The flat +1 K block (23.45 °C, 5.3 °C outdoors, −0.05 K/h) is one steady state. One steady state fixes only `UA × ΔT − internal gain`, so it cannot split loss conductance from internal gain. A +3 K steady state at a different outdoor temperature would have helped; the nights were too uniform.
- **Gap and script lag.** The 02:56 to 03:11 pump outage cost 15 minutes of +2 K, and the 15 minute script cycle made the effective offsets drift (above).

## 3. Offset to power and heat: the fitted maps

Model: `P_el = min( P_el,max(T_out), (a + b·offset) · (1 + k·(7 − T_out)) · P_el,max(7 °C) )`, with `P_el,max(7 °C)` = 1696 W (datasheet 6.3 kW heat at COP 3.7 with the indoor temperature at 24 °C). `k` is 0.096 per K from the multi-week meter. The heat is the datasheet model at that electrical power (COP depends on outdoor temperature and load; the meter-fitted 2340 W is not used as a limit anywhere).

| Source | a (share at 0 K) | b (per K) | Note |
|---|---|---|---|
| Step test (cumulative counter fit, lag 10 to 30 min) | 0.088 ± 0.013 | 0.0537 ± 0.0106 | one night, 5 °C |
| 8 Nov to 4 Dec meter (hourly meter on 2588 quarter-hour rows, outdoor temperature as a covariate) | 0.167 ± 0.007 | 0.0204 ± 0.0027 | day-block bootstrap sd; offset from the logged command through the old sigmoid |
| **Adopted, joint (inverse variance with the disagreement added as extra variance)** | **0.129 ± 0.029** | **0.0345 ± 0.0128** | s0 = 0.129 at 0 K, s1 = 0.233 at +3 K |

The two sources disagree on the floor (0.088 against 0.167) and on the slope (0.054 against 0.020 per K). The multi-week data are hourly and the offset there is the planned one, so its slope is diluted by noise in the offset. The step test is controlled but short and its first block was transient. The joint value sits between them; section 5 shows how each scores.

Adopted map, electrical power (W) and heat (W), heat in brackets:

| Offset | 7 °C | 5 °C | 0 °C | −10 °C |
|---|---|---|---|---|
| 0 K | 219 (1101) | 261 (1337) | 366 (1779) | 575 (2357) |
| +1 K | 277 (1516) | 331 (1765) | 463 (2246) | 729 (2901) |
| +2 K | 336 (1872) | 400 (2138) | 561 (2661) | 882 (3391) |
| +3 K | 394 (2189) | 470 (2473) | 658 (3038) | 1036 (3840) |

For comparison at 5 °C: step test only 179 / 287 / 396 / 504 W (0.8 / 1.5 / 2.1 / 2.6 kW); multi-week only 338 / 379 / 421 / 462 W (1.8 / 2.0 / 2.2 / 2.4 kW); old literal map 0 / 540 / 1079 / 1619 W (0 / 2.8 / 4.6 / 6.0 kW); installed 2026.12.5 map 1.83 / 1.94 / 2.42 / 2.53 kW of heat.

What stands out:

- The installed map's heat (the "2.3 kW" ceiling) is close to the new map at +2 to +3 K and about 40 % too high at 0 K. The ceiling was not wrong as a description of what the actuator delivers. It was wrong as a statement about the pump.
- Colder weather raises the draw at the same offset. At about −10 °C the actuator reaches the unit's rated maximum (1036 against 1059 W), so the rated capacity is available when it is cold. That edge is an extrapolation: the meter covers −3 to +9 °C.
- COP at the mapped points is 5.1 to 5.3 at 5 °C, 4.6 to 4.9 at 0 °C, 3.7 to 4.1 at −10 °C. All are inside the datasheet band.
- The offset explains little of the hourly power in the multi-week data. Correlation of modelled with metered hourly power is 0.46 for the adopted map (0.42 from outdoor temperature alone, 0.22 for the old literal map). The rest is the unit's own thermostat, defrost and room state.

Figures (same design as the earlier plots, constraint limits as shading only):

- `/workspace/heating/rooms/step-test-analysis-2026-12-07/fig1_temperature_history.png`: measured room mean, unit sensor and setpoint, abort limits shaded; and free runs of the sets.
- `.../fig3_heating_power.png`: electrical power per counter update, the modelled power, and the modelled heat.
- `.../fig5_heat_flow_breakdown.png`: heating, internal gain, outside exchange, Erik's Room link, and the balance check with the step-test fit.
- `.../fig7_offset_power_heat_map.png`: offset to power and heat, the sources, and the old maps.

## 4. Room physics seen in the step test

- **Fast capacity.** Fitting only the step window (22:10 to 04:10, applied offsets, heat from the maps, internal gain 600 W) gives a capacity of 2.9 to 4.2 MJ/K with a loss conductance of 114 to 125 W/K, at 0.15 K RMS. The multi-day fits give 5 to 20 MJ/K. A one-node room cannot hold both, which is the two-node (air and mass) issue already open for the 22:00 night drop.
- **Heat maps cannot be told apart by the room temperature.** With capacity and conductance free, every map (installed, adopted, step only, old literal) fits the night to 0.14 to 0.18 K. The old literal map only did so with a capacity of 17 MJ/K (and, with the internal gain free, 2.4 kW of it). The power meter, not the temperature, separates the maps.
- **Steady-state balance (flat +1 K block, 00:30 to 02:10).** Heat from the adopted map is 1.7 kW (312 W electrical). The loss conductance that balances it is 99, 115 or 132 W/K for an internal gain of 0, 300 or 600 W. The free-gain fit of 5 Dec (192 W/K with 1.9 kW of gain) is not supported by this: 192 W/K would need about 3.0 kW of pump heat from 312 W of electricity, a COP of 9.6. With no other heat in the room (Marcus, 5 Dec), the loss conductance is about 100 to 130 W/K.
- **Not settled.** Whether internal gain is 0 or 600 W. That needs a second steady state at a different outdoor temperature (section 7).

## 5. Scores against the installed model and persistence

Same scoring as 5 Dec: 7 blocks of about 3.7 days, free runs of 6 h and 36 h started every hour, the chronological test trains before 28 Nov and tests 28 Nov to 4 Dec, Erik's Room link included, solar held at 1.0, internal gain held at 600 W unless stated. The new rows are driven by the logged command through the map. The meter is not in the loop, which is the real situation of the app.

| Set | 6 h (K) | 36 h (K) | 36 h bias (K) | Chronological 6 h / 36 h (K), bias |
|---|---|---|---|---|
| Persistence | 0.879 | 1.071 | – | 0.858 / 1.067 |
| **Installed 2026.12.5** (old map, C 200 MJ/K) | 0.854 | 1.003 | −0.122 | 0.834 / 0.947, −0.208 |
| 5 Dec proposed set, heat from the meter (the app cannot do this) | 0.690 | 0.800 | −0.064 | 0.629 / 0.604, +0.136 |
| 5 Dec literal map, refit | 0.781 | 1.735 | +0.019 | 0.880 / 2.338, +1.352 |
| **New adopted map, C and UA refit: C 9.24 MJ/K (7.9 to 10.7), UA 126.8 W/K (125.6 to 128.2)** | **0.565** | **0.747** | −0.087 | 0.526 / 0.705, +0.462 |
| Same, map fitted on data before 28 Nov only (no look-ahead) | – | – | – | **0.493 / 0.517, +0.265** (C 5.4, UA 133) |
| Multi-week map only | 0.549 | 0.646 | −0.084 | 0.492 / 0.516, +0.269 |
| Step-test map only | 0.627 | 0.898 | −0.078 | 0.559 / 0.888, +0.614 |
| Adopted map, internal gain free | 0.531 | 0.675 | −0.120 | 0.516 / 0.637; C 7.9, UA 171, gain 1.53 kW |

Against persistence the adopted set is 36 % better at 6 h and 30 % at 36 h (leave-one-block-out), and 43 % and 52 % in the clean chronological test.

Honest limits:

- The map's three numbers were fitted to the whole 8 Nov to 4 Dec meter record, so the leave-one-block-out rows keep a little look-ahead. The row "fitted on data before 28 Nov" removes it and is still good.
- The 36 h bias in the chronological test is +0.26 to +0.46 K (model too warm), above the 0.3 K acceptance limit for the adopted constants. The leave-one-block-out bias passes (−0.09 K).
- The step-test-only map scores worst of the three (0.63 / 0.90). The multi-week data prefer a higher floor and a flatter slope, as the sources' disagreement suggests.
- C is now an interior value (not at a bound). The old 20 MJ/K was an artefact of leaving the outdoor-temperature dependence out of the power.
- On the step night itself (22:10 to 04:10 from the measured start, C 20 MJ/K sets) every model is too warm: persistence 1.07 K RMS, installed 1.01, adopted 0.78, step-test map 0.62, old literal map 0.56. This is the fast-capacity effect of section 4, not the map.
- The closed-loop planner check on the new set is worse than on 5 Dec; see section 8.

## 6. Pull request #750 (draft): what changed

Branch `cursor/lr-datasheet-heat-pump`. Datasheet heat pump unchanged unless two new keys are present, so every other install behaves as before.

- `command_share_zero` and `command_share_full` (new datasheet keys), plus the existing `elec_temp_coeff`: electrical draw `P_el = min(rated maximum, (1 + elec_temp_coeff (cop_temp_ref − T_out)) (s0 + (s1 − s0) u) P_el,max(cop_temp_ref))`. Heat is the datasheet inverse at that power, so the COP stays a function of outdoor temperature and load.
- The command u is now linear in the setpoint offset: offset = `delta_sat` × u (3 K at u = 1). The old sigmoid stays for cooling and for every pump without the new keys. The read-back from the climate entity is the exact inverse.
- Planner: `heat_slope`, `command_for_heat` (exact inverse, saturating at the floor and at the actuator limit), `heating_capacity` (what the offset can reach, never above the rated maximum), `elec_per_unit_heat`, `elec_offset_heat` and `elec_temp_factor` follow the same map. The planner's energy cost stays affine in u except where the rated maximum caps it.
- Snapshot and revert carry the keys. The Configuration source editor keeps them.
- PROPOSED pump constants (no migration applies them): `LIVING_HEAT_PUMP_DATASHEET` with shares 0.129 and 0.233 and `elec_temp_coeff` 0.096. The room re-fit (C 9.24 MJ/K, UA 126.8 W/K, gain 600 W) was removed from `room_fits`; it is not shipped.
- Tests (`tests/test_datasheet_heat_pump.py`): literal map unchanged without the keys; floor and full-command electrical power; cold-weather rise and the rated cap; monotone heat, COP band 3.0 to 6.2 and capacity never above the rated maximum; inverse, slope and affine energy constants; linear offset round trip; snapshot, revert and config. `test_planner_uses_the_proposed_set` now expects the actuator limit (about 2.2 kW at 7 °C against 6.3 kW rated). The strict expected-failure on the night cooling rate stays.

Physical plausibility, checked in code and tests:

- Heat rises with the command at every outdoor temperature and is never below the floor (1.1 to 1.8 kW at 7 to 0 °C).
- Electrical power never exceeds the unit's rated maximum at that outdoor temperature.
- COP at every mapped point is inside 3.0 to 6.2.
- The floor has a consequence. At zero command the pump still delivers about 1.3 kW at 5 °C, so the planner cannot shed heat below that. It matters only when the loss is below the floor: with UA 127 W/K, above about 14 °C outdoors. Cooling stays a separate branch (u < 0), so heating to cooling is discontinuous in the model; the planner has no reason to cool in winter.

## 7. Install or repeat?

**Needs a short repeat test before an install decision.** The new set is clearly better than the installed one (0.57 / 0.75 K against 0.85 / 1.00 K, and 30 to 52 % better than persistence), but:

1. **The 0 K floor is unsettled** (179 W against 338 W at 5 °C). The adopted value sits in the middle. A clean 0 K block would fix it.
2. **The split of loss conductance and internal gain is unsettled.** A second steady state at a different outdoor temperature is needed.
3. **The chronological bias is above the 0.3 K limit** for the adopted constants (+0.46 K).
4. **A one-node room cannot hold the fast and slow capacity together.** The two-node room is the next model step either way.
5. **Cooling steps in the planner** (section 8): needs a decision, heat-only planning for this pump (a configuration change) or a negative command meaning idle.

Repeat test, blocks in order (about 11 h on one night):

1. **0 K from rest, 3 h.** Start only after at least 3 h at the app's normal low load, not after +3 K. Write the setpoint every 5 minutes as `current_temperature + 0`, so the effective offset really is 0 (the 15 minute cycle let it drift).
2. **+1 K, 2 h.**
3. **+3 K, 3 h.** The block that did not run. Optionally 1 h at +4 K and +5 K to see whether the power keeps rising, since the app's maximum offset setting is 5 K and its mapping stops at 3 K.
4. **Return to 0 K, 2 h.** The cooling curve after sustained heat, which separates the capacities.
5. **A colder night (outdoor 4 K or more below the first night).** Hold +1 K for 2 h after the first three blocks have equilibrated, for the second steady state.
6. **Power logging.** A clamp or plug-in meter on the outdoor unit's feed would remove the 0.1 kWh counter limit (a 2 h block is now accurate to about 7 % at best). If not, keep the counter and extend each block to 3 h.

Also fix the test script: it froze after the 15 minute unavailable gap and did not abort itself. Give its delay a timeout and let it continue after the climate entity returns.

Not done: the mild-weather case (above 14 °C outdoors) is not tested, and the Home Assistant configuration is untouched. The experiments feature in the app is still a no-op (internal note `bug-sysid-experiments.md`).

## 8. Closed loop (planner check on the new set)

Same test as 5 Dec (`closed_loop.py`): the app's own planner, weights 200 / 250 / 100 / 0, the proposed room set with the new pump map as plant, the Erik's Room link, 24 h from 2 Dec 04:00, setpoint 26 K, comfort offset 1 by day and 3 from 22:00 to 05:00. The plant uses the planner's own map, so this tests tuning and the floor, not the map.

| Case | Band violation (K·h) | Largest violation (K) | Electricity (kWh) | Heat (kWh) | Command movement (RMS per step) | Cooling steps |
|---|---|---|---|---|---|---|
| 5 Dec set, literal map (earlier result) | 0.77 | 0.34 | 7.33 | 38.6 | 0.052 | 0 |
| New set, `heat_cool` as live | 2.75 | 0.87 | 8.53 | 44.1 | 0.117 | 4 |
| **New set, planner in heat-only mode** | **1.45** | **0.24** | 8.38 | 44.5 | 0.066 | 0 |

- **Cooling steps.** With a floor of about 1.2 kW at zero command, the only way to give less heat is the cooling branch, and the planner uses it (4 steps near 04:00). The real unit may or may not cool for a negative offset; that is untested. In heat-only mode the planner cannot do this. Switching the Living Room pump's `hvac_mode` to `heat` for planning would remove it, but that is a Home Assistant configuration change, so it needs Marcus's yes. I did not change it.
- **Violations.** The largest one (0.87 K in the `heat_cool` run) is at 05:00, when the comfort floor steps from 23 to 25 °C. The actuator can add only about 2.6 kW at 5 °C, so recovering takes 2 h. The test gives the planner only the current comfort offset, not the schedule ahead. The real app knows its schedule and can heat ahead, so this overstates the real case, but the lower actuator limit is real. In heat-only mode the largest violation is 0.24 K.
- **Heat and electricity** are 14 to 15 % higher than in the 5 Dec run because the room set changed (smaller capacity, so the planner heats more to hold the band) and the map gives more heat per kWh at the floor.

---
## Files in this folder

- `map_fit2.py` (current offset and outdoor-temperature map), `scoring2.py`, `fixed_score2.py`, `extra2.py`, `chrono_clean.py` (scores), `step_eval.py` (step-night free runs and steady-state balance), `plots.py` (figures), `counter_fit.py` (cumulative counter fit), `closed_loop.py` (planner check).
- Superseded, kept for the record: `map_fit.py`, `scoring.py`, `fixed_score.py`, `extra.py`, `nov_map.py`. They use a map without the outdoor-temperature factor and show why it is needed (chronological 36 h error 1.0 to 1.2 K against 0.5 to 0.7 K).
- `data/`: the exported step-test histories the fits read. The scripts read their inputs from `/workspace/heating/rooms/...` on the box; point `D` in `st_load.py` and the paths in the scripts at `data/` to rerun elsewhere.
