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

- One continuous map from `−Q_cool_max(T)` through 0 to `authority(T) · Q_max(T)`.
- `u = 0` is off: heat is 0. The main-line floor goes away (`min_load_fraction` 0.7201, about 1.7–2.5 kW at `u = 0`).
- `authority ≤ 1` is the share of the envelope the actuator can reach. `delta_sat = 3 K` is not full power. Measured electric power is about 0.27 kW at +1 K, 0.40 kW at +2 to +2.5 K, and 0.40–0.46 kW at +3 K, against about 2.2 kW at full power. The setpoint cap is 31 °C, so the most offset now is about +5 K. `u = 1` means the top of the reachable offset, and the plant heat there is that measured share, not 6.3 kW.
- Parameters span exploration will replace: `Δ_on`, `Δ_full` or a cap-limited flag, `authority = P(Δ_cap) / P_envelope`, shape exponent defaulting to 1. Provenance on each: DATASHEET, ESTIMATED, MEASURED or LEARNED.
- Actuation stays on the existing `heat_cool` offset path. The smallest safe change. Near zero, either write off or keep zero offset; see the questions. No second logistic.
- Panels use the same parameters. Floor is 0. `Δ_full − Δ_on` is the hysteresis band, and mean power is a duty cycle. 1,300 W stays the prior until a meter or a heat balance replaces it.

**Efficiencies.** Separate from the envelope.

- Heating COP stays #750: anchor COP 5.52 at 3.2 kW and 580 W, 7 °C (OBH768F p. 7); SCOP 5.2 average and 4.0 cold (Hero sheet).
- Cooling EER is a new fit to OBH768F: 2.5 kW at 485 W, EER 5.15; rated-frequency EER from about 7.5 at 21 °C to 4.0 at 46 °C. Tooltip and API show EER on cooling steps. The planner cost uses it only if Marcus says so.

**Learned store,** later, not in the bounds pull requests. `heater_models/<room>_<heater>.json` from the span-exploration design updates these parameters. It does not store a second curve.

## Order

1. **Display (c), first, on `main`.** `power_bounds_history` per room in the forecast payload. Read-only. Computed from stored outdoor-temperature history with the same capacity functions the forecast uses, and with the parameters configured now. Claude Code draws the plot on top of that payload, in its own change, with no JS, HTML or CSS in these pull requests. When the envelope later changes those functions, history follows. No controller path changes.
2. **Slim #750, still a draft.** Keep the datasheet heating curve, the heating COP, the optional `capacity_curve` switch (configs without it stay on the meter-fit model), and the 7 Dec measured shares as the first MEASURED authority defaults (`command_share_zero` 0.129, `command_share_full` 0.233). Take off the merge path: both proposed Living Room room sets, and any planner behaviour that treats `u = 1` as the full 6.3 kW. Those room sets were fitted to a plant that (b) will change.
3. **(a) Envelope,** stacked on the slimmed #750 branch. Heating maximum is #750’s curve, up to 6.3 kW. Cooling maximum goes down to −3.5 kW with the estimated shape. No minimum-modulation bounds.
4. **(b) Mapping,** stacked on (a). Continuous command-to-power through 0. Remove the heat floor. Authority and `Δ_on` / `Δ_full` are the parameters the experiment will learn. Settle off on `heat_cool`.
5. **EER,** stacked on (b). Cooling model only. Heating COP unchanged.
6. **Install 2026.12.8** is Marcus’s. That is what puts `heating_assistant.start_step_test` and `stop_step_test` in the house. Span exploration calls those services. It does not call `schedule_experiment`.
7. **Span exploration,** after (b), in its own pull requests per phase of the design note. It learns the mapping parameters. Phase 0 is Marcus’s short house check of the step test.
8. **Living Room room re-estimation** after the plant uses (b). It replaces both proposed room sets on #750 (5 Dec, and 7 Dec `c5e8bef`: C 9.24 MJ/K, UA 126.8 W/K).

(c) does not wait for 2–5. Steps 3–5 wait until Marcus accepts this split of #750.

## Pull requests

| Change | Base | Carries | Leaves out |
|---|---|---|---|
| Display history | `main` | `power_bounds_history` only | front end, new envelope numbers, control |
| Front end | that branch, or `main` with a mocked payload | the plot brief, in Claude Code | Python |
| #750, slimmed | `cursor/lr-datasheet-heat-pump` | heating curve, heating COP, measured shares as defaults | room migration; `u = 1` equals 6.3 kW |
| (a) Envelope | slim #750 | cooling envelope; no minimum-modulation bounds | mapping, EER, room fit |
| (b) Mapping | (a) | continuous `u` through 0; off; authority parameters | learning loop; room fit |
| EER | (b) | cooling EER; tooltip and API | heating COP |
| Span exploration | after (b) | the experiment loop on `start_step_test` | a second power formula |
| Room re-fit | after (b) is the plant | Living Room C, UA, gain | heat-pump formula |

#715, #722, #702 and #684 stay out of this stack.

## Drop, merge, or leave

- **#750 is kept and split, not replaced.** The library stays. The room re-fits and the “full datasheet power at `u = 1`” behaviour do not merge. The 7 Dec shares are measured points on the new mapping. They are not the mapping: `s0 = 0.129` is still heat at `u = 0`, which the 23:02 decision rejects.
- **#753 stays open until Marcus closes it.** `schedule_experiment` is still the no-op at the end of the app service handler (`runtime.py`, the `accepted: True` fall-through). 2026.12.8 did not wire it. It added `start_step_test` and `stop_step_test` instead, which is the offset schedule, abort and hand-back #753 asked for. Do not build a second runner.
- **Panel 1,300 W** is the envelope prior of this same abstraction, not a new heater scale. Erik’s old dead band (the room now carries what used to be scale 0.806) moves into the mapping in a later panel pull request, not inside (b), unless Marcus wants it there.
- **Minimum modulation** is neither a bound nor a mapping floor.

## Risks to live control

- This document: none.
- (c) and the front end: none, if existing forecast fields and controller paths stay as they are. The house is on 2026.12.6 until an install, so a merged display change is still not live.
- (a): planner limits change only when a `capacity_curve` is configured. Turning that on for the Living Room before (b) would tell the planner it has up to 6.3 kW. Do not enable it before (b).
- (b): the model heat at `u = 0` drops from about 1.7–2.5 kW to 0, and `u = 1` means reachable offset, not the datasheet maximum. Plans change. Writing `hvac_mode: off` would also change the climate entity. Draft only. No install.
- EER: plot and API only, unless the cost uses it. If the cost uses it, cooling plans change.
- Span exploration and the room re-fit are not in these pull requests. They actuate only after Marcus approves a run, and only after 2026.12.8 is installed.
- Using −25 °C as the heating cutoff stops the envelope in weather the Hero sheet still rates.

## Questions for Marcus

1. Slim #750 in place, rather than closing it and opening a replacement?
2. Leave the live Living Room on the meter-fit model until you install (a) and (b), with `capacity_curve` unset until then?
3. For off: write `hvac_mode: off` near `u = 0`, or keep `heat_cool` at zero offset and only make the model power zero? Zero offset is what `u = 0` already writes. The model floor is the part that is wrong.
4. Does cooling EER enter the planner cost, or only the tooltip and API?
5. Close #753 as superseded by `start_step_test`, or keep it until a house run of 2026.12.8 succeeds?
6. Is 1,300 W still the panel prior? Should Erik’s dead band join the shared mapping in (b), or in a later panel-only pull request?
7. Use #750’s measured shares (0.129 at 0 K, 0.233 at +3 K) as the MEASURED authority prior? A line through the later points (0.27 kW at +1 K, 0.40–0.46 kW at +3 K) still does not reach about 2.2 kW inside a +5 K cap.

## Workflow

Class: feature. Template: feature-standard. One implementer, tests on the real path, one review. Draft pull requests only. Ship waits for Marcus. No SWD ticket until these questions are answered. Next, after that, is the display-only history pull request on `main`.
