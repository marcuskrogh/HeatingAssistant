# Implementation plan: metered living-room heat pump

## Summary
- The living-room Mitsubishi is modelled as 1550 W of internal gain plus `power_scale` 0.15 times the rated heat curve. The meter shows heat that rises when it is colder outside, and the room model drifts about 2 K cold over 24 h.
- Replace that fudge with a heat-pump curve fitted to the meter, feed that heat into the room model, expose it on the forecast payload, and re-identify the living room.

## Scope / Decisions / Constraints
- Shipped heating curve, daily least squares on 8 Nov–1 Dec 2026 meter hours: Q = 2085.31 + 724.44·u − 108.49·T_out W, P = 519.48 + 140.12·u − 39.03·T_out W. Marcus's rounded line (2312 + 344·u − 101·T) is within about 160 W; the least-squares line is the default because it is the meter fit (R² 0.82 on daily heat).
- `u = 0` is the lowest heating command and still delivers heat. Outdoor temperature is saturated to [−15, 12] °C. Heating COP stays in [1, 8].
- Cooling was not on this meter. Cooling power is −2.5 times the electrical curve at `|u|`.
- `estimate_metered_curve` refits the same line in-app. A fit that is not monotone in the command is rejected.
- Only the legacy living-room pair (internal gain 1550 W and power_scale 0.15) is migrated onto the curve. Other heat pumps keep the rated COP curve. Electric heaters keep `power_scale`. The Office and Erik's room do not hide a pump base in internal gain.
- Room parameters are re-identified with this heat as a known input. Train 8–24 Nov, test 25 Nov–1 Dec, and the other fold trains 8–17 Nov. Open-loop windows every hour, window-open periods skipped, exact 1R1C step.
- Forecast payload gains per-step delivered power, max heat, max cool, electrical power, and COP. Old `heating_power` and `heating_capacity` stay.
- No front-end change. No Heating Lab. No merge, release, tag, or install.
- Solar: the UTC sun position peaks near 12:00 CET. Logged solar peaks near 16:00 and is still large at 18:00, which the 30-minute filter cannot do. Aware local datetimes were not converted to UTC before the hour was read; that is a separate fix and does not by itself move the logged peak to 16:00.

## Classification
- Class: bug
- Confidence: high
- Why: the plant heat is the wrong function of outdoor temperature, and the correct meter relationship is known.

## Workflow
- Template: fix-fast
- Parameters:
  - implement.mode: single
  - implement.verify: tests
  - implement.iteration: one-shot
  - test.mode: dedicated
  - harden.mode: skip
  - review.mode: single
  - review.depth: focused
  - review.lasers: bundled
  - side_paths: none
  - sandbox: none
- Chain: implement → review → review-fix
- Rationale: Marcus asked for define, implement, review, and review-fix on draft PRs, and to skip merge. Test and harden stay inside implement (characterisation test, then the change, plus the replay test). One concern per stacked PR.

## Inputs
- Research: none
- Model: meter regression in the uploaded evidence (`living-room-model-2026-12-01.md`)
- Sandbox: none

## Pass criteria
- With the metered curve attached, `smooth_thermal_power` does not change when `power_scale` changes, heat rises as outdoor temperature falls, and COP stays in [1, 8].
- Restoring the packaged living-room snapshot logs a migration, drops the 1550 W base and the 0.15 scale, and uses the curve.
- An Office heat pump and an electric heater are unchanged by that migration.
- Forecast steps include delivered thermal power, max heating power, max cooling power, electrical power, and COP, and the old heating fields are still present.
- Held-out living-room replay beats the current 0.55 / 1.09 / 1.54 K and −1.99 K bias by a margin the test enforces, on the real room coefficients.
- `heating_assistant/heatingassistant` matches `heatingassistant` after `scripts/sync-ha-app-package.sh`.

## Work packages
1. Metered curve module and characterisation test.
2. Room input, migration, and removal of the scale on that path.
3. NMPC horizon powers on the forecast payload.
4. Re-identified living-room parameters, replay fixture, and validation test.
5. Solar clock: convert aware datetimes to UTC before the hour angle.

## Open items
- Cooling coefficients are not identified. They use the heating electrical fit and cooling COP 2.5.
- The 16:00 logged solar peak is not reproduced by the current UTC sun model.

## Tracker
- Provider: jira
- Story: none
- Task: SWD-676
- Sub-tasks: none (one bug, stacked draft PRs)
- Branch: cursor/heat-pump-metered-curve-2312
- PR: draft, opened with the branch
- Classification: bug
- Workflow: fix-fast
