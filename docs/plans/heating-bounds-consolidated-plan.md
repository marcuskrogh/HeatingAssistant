# Heating bounds: one design

Define only. Marcus approved the bounds work on 8 Dec 2026, 23:34, then at 23:35 asked that it fit the wider heat-pump and HeatingAssistant work so nothing is built twice. This plan is that map. It changes no control code. Marcus merges, releases and installs himself.

Checked on `main` `372ce10e` (2026.12.8) and draft PR #750 (`cursor/lr-datasheet-heat-pump`, head `c5e8bef`). The house is still on 2026.12.6.

## One abstraction

Every heater, heat pump or Tuya panel, has the same three layers. Span exploration later writes the same parameters. It does not grow a second formula.

**Envelope.** Thermal limits against outdoor temperature. Plot bounds and planner input limits both read this.

- Heating `Q_max(T)` reuses #750: 6.3 kW at 7 °C, 3.2 kW at −15 °C, 2.3 kW at −25 °C. The points are DATASHEET (Hero sheet; the −25 °C point is the declared operation-limit capacity #750 already uses). The piecewise-linear shape, and placing 6.3 kW at 7 °C, is ESTIMATED, because OBH768F has no maximum-frequency table. Below the operating-limit temperature the envelope is 0. The sheet says heating to −35 °C; OBH768F p. 19 says −25 °C. #750 uses −25 °C. Record both.
- Cooling `Q_cool_max(T)`: DATASHEET top 3.5 kW (Hero sheet, range 0.8–3.5 kW, nominal 2.5 kW). The shape is ESTIMATED from the OBH768F rated-frequency cooling table, which falls as outdoor temperature rises. Cooling is 0 below −10 °C (sheet and manual agree).
- Panels: `Q_max` is the nameplate, today 1,300 W ASSUMED (no power datapoint). Cooling is 0.
- No minimum-modulation bounds (Marcus, 23:02). 1.0 kW heating and 0.8 kW cooling are not edges.

**Mapping.** Command `u` to delivered thermal power, and `u` to the climate write.

- One continuous map from `−Q_cool_max(T)` through 0 to `authority(T) · Q_max(T)`. There is no dead band and no hysteresis band, for the heat pump or for a panel (Marcus, 9 Dec 2026, 07:44). A command off zero is already on the line.
- `u = 0` turns the unit off: the model heat is 0, and the climate write is `hvac_mode: off`. The main-line floor goes away (`min_load_fraction` 0.7201, about 1.7–2.5 kW at `u = 0`). A minimal hold, using the existing actuation protections where they already exist, stops rapid off/on cycling. That hold is a time guard, not a power dead band.
- `authority ≤ 1` is the share of the envelope the actuator can reach. `delta_sat = 3 K` is not full power. The MEASURED starting authority is #750’s shares: 0.129 at 0 K and 0.233 at +3 K. The plant heat at `u = 1` is that share of the envelope, not 6.3 kW. Span exploration may later replace the authority number. It does not add a gap around zero.
- Panels use the same map with no dead band. The envelope prior stays 1,300 W (ASSUMED) until a meter or a heat balance replaces it. Erik’s old dead band is dropped. There is no later panel dead-band pull request.

**Efficiencies.** Separate from the envelope.

- Heating COP stays #750: anchor COP 5.52 at 3.2 kW and 580 W, 7 °C (OBH768F p. 7); SCOP 5.2 average and 4.0 cold (Hero sheet).
- Cooling EER is a new fit to OBH768F: 2.5 kW at 485 W, EER 5.15; rated-frequency EER from about 7.5 at 21 °C to 4.0 at 46 °C. Tooltip and API only. The planner cost does not use it.

**Learned store,** later, not in the bounds pull requests. `heater_models/<room>_<heater>.json` from the span-exploration design updates these parameters. It does not store a second curve.

## Order

1. **Display (c), first, on `main`.** `power_bounds_history` per room. Read-only. `max_heating_power_W` and `max_cooling_power_W` are the reachable limits (authority times the envelope; on today’s meter-fit model the authority is inside the capacity function). The same functions fill the forecast steps. Optional `datasheet_max_heating_power_W` and `datasheet_max_cooling_power_W` may appear later on history points and forecast steps without renaming or removing the reachable fields. The plot draws the reachable maximum as the bound and the datasheet maximum as a thin dashed reference. Claude Code draws that plot. No JS, HTML or CSS here. No controller path changes.
2. **Slim #750, still a draft.** Keep the datasheet heating curve, the heating COP, the optional `capacity_curve` switch (configs without it stay on the meter-fit model), and the 7 Dec measured shares as the first MEASURED authority defaults (`command_share_zero` 0.129, `command_share_full` 0.233). Take off the merge path: both proposed Living Room room sets, and any planner behaviour that treats `u = 1` as the full 6.3 kW. Those room sets were fitted to a plant that (b) will change.
3. **(a) Envelope,** stacked on the slimmed #750 branch. Heating maximum is #750’s curve, up to 6.3 kW. Cooling maximum goes down to −3.5 kW with the estimated shape. No minimum-modulation bounds.
4. **(b) Mapping,** stacked on (a). Continuous command-to-power through 0. Remove the heat floor. No dead band. `u = 0` writes `hvac_mode: off`, with a minimal hold against rapid cycling. Authority starts at the MEASURED shares 0.129 and 0.233.
5. **EER,** stacked on (b). Cooling model only, tooltip and API. Heating COP unchanged. Planner cost unchanged.
6. **Install 2026.12.8** is Marcus’s. That is what puts `heating_assistant.start_step_test` and `stop_step_test` in the house. Span exploration calls those services. It does not call `schedule_experiment`.
7. **Span exploration,** after (b), in its own pull requests per phase of the design note. It learns the mapping parameters. Phase 0 is Marcus’s short house check of the step test.
8. **Living Room room re-estimation** after the plant uses (b). It replaces both proposed room sets on #750 (5 Dec, and 7 Dec `c5e8bef`: C 9.24 MJ/K, UA 126.8 W/K).

Marcus accepted this order on 9 Dec 2026, 07:44. (c) does not wait for 2–5. The live Living Room stays on the meter-fit model, `capacity_curve` unset, until (a) and (b) are installed together.

## Pull requests

| Change | Base | Carries | Leaves out |
|---|---|---|---|
| Display history | `main` | `power_bounds_history` only | front end, new envelope numbers, control |
| Front end | that branch, or `main` with a mocked payload | the plot brief, in Claude Code | Python |
| #750, slimmed | `cursor/lr-datasheet-heat-pump` | heating curve, heating COP, measured shares as defaults | room migration; `u = 1` equals 6.3 kW |
| (a) Envelope | slim #750 | cooling envelope; no minimum-modulation bounds | mapping, EER, room fit |
| (b) Mapping | (a) | continuous `u` through 0; `hvac_mode: off`; cycle hold; measured authority | dead band; learning loop; room fit |
| EER | (b) | cooling EER; tooltip and API | planner cost; heating COP |
| Span exploration | after (b) | the experiment loop on `start_step_test` | a second power formula |
| Room re-fit | after (b) is the plant | Living Room C, UA, gain | heat-pump formula |

#715, #722, #702 and #684 stay out of this stack.

## Drop, merge, or leave

- **#750 is kept and split, not replaced.** The library stays. The room re-fits and the “full datasheet power at `u = 1`” behaviour do not merge. The 7 Dec shares are measured points on the new mapping. They are not the mapping: `s0 = 0.129` is still heat at `u = 0`, which the 23:02 decision rejects.
- **#753 stays open** until 2026.12.8 works at home. `schedule_experiment` is still the no-op at the end of the app service handler. 2026.12.8 added `start_step_test` and `stop_step_test` instead. Do not build a second runner.
- **Panel prior stays 1,300 W.** Erik’s room dead band is dropped entirely. The shared mapping introduces no dead band and no hysteresis band.
- **Minimum modulation** is neither a bound nor a mapping floor.

## Risks to live control

- This document: none.
- (c) and the front end: none, if existing forecast fields and controller paths stay as they are. The house is on 2026.12.6 until an install, so a merged display change is still not live.
- (a): planner limits change only when a `capacity_curve` is configured. Turning that on for the Living Room before (b) would tell the planner it has up to 6.3 kW. Do not enable it before (b).
- (b): the model heat at `u = 0` drops from about 1.7–2.5 kW to 0, `u = 1` is the measured share of the envelope, and the climate write becomes `hvac_mode: off`. Cycling is the live risk; the hold is there to limit it. Draft only. No install. Do not enable `capacity_curve` on the Living Room until (a) and (b) are installed together.
- EER: tooltip and API only. The planner cost is unchanged.
- Span exploration and the room re-fit are not in these pull requests. They actuate only after Marcus approves a run, and only after 2026.12.8 is installed.
- Using −25 °C as the heating cutoff stops the envelope in weather the Hero sheet still rates.

## Decisions (Marcus, 9 Dec 2026, 07:44)

1. Slim #750 in place.
2. Keep the live Living Room on the meter-fit model, `capacity_curve` unset, until (a) and (b) are installed together.
3. `u = 0` turns the unit off with `hvac_mode: off`.
4. Cooling EER is tooltip and API only, not the planner cost.
5. Keep #753 open until 2026.12.8 works at home.
6. Keep 1,300 W as the panel prior. Drop Erik’s room dead band. No later dead-band pull request, and no hysteresis band in the shared mapping.
7. MEASURED starting authority is #750’s shares: 0.129 at 0 K, 0.233 at +3 K.
8. The plotted bound is the reachable maximum. The datasheet maximum is a thin dashed reference (`datasheet_max_heating_power_W`, `datasheet_max_cooling_power_W`).

## Workflow

Class: feature. Template: feature-standard. Draft pull requests only. Ship waits for Marcus. Implementation order is the list above, starting with display history on `main`.
