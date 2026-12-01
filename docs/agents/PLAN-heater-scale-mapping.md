# Implementation plan: map fitted heater scales by room

## Summary
- The packaged November fit stores heat-pump `power_scale` 0.15 under the name "Heat pump".
- The live living-room source is "Living Room Heater". With Office and Erik's room also configured, `apply_heater_scales` keeps the pump at 1.0.
- Map a fitted scale by heater entity or by unique room and kind, keep the old "Heat pump" key on that fit's heat pump, and warn when a fitted scale matches nothing.

## Scope / Decisions / Constraints
- In: `parameter_lifecycle` scale restore and the snapshots it writes. Tests on the real heat-pump curve and `restore_estimated_parameters`. App package sync.
- Out: version bump, tag, release, install, merge, Heating Lab, live Home Assistant, new config options.
- The invoking report settled the probes and said to proceed without a readiness stop unless blocked. Nothing was blocked.
- Backward compatible: an exact display-name hit still wins. A snapshot that only has `{"Heat pump": {"power_scale": 0.15}}` still reaches the living-room heat pump. New snapshots also store `room`, `kind`, and `heater_entity`.

## Classification
- Class: bug
- Confidence: high
- Why: modelled heat follows scale 1.0 because a known fitted scale is not applied.

## Workflow
- Template: fix-fast
- Parameters:
  - implement.mode: single
  - implement.verify: tests
  - implement.iteration: one-shot
  - test.mode: dedicated
  - harden.mode: dedicated
  - review.mode: single
  - review.depth: focused
  - review.lasers: sequential
  - side_paths: none
  - sandbox: none
- Chain: architect → implement → test → restructure → review → ship
- Rationale: one function in the parameter lifecycle. Test and restructure stay in the chain. Review stays focused. Ship is not run: this delivery is review-only.

## Inputs
- Research: none
- Model: none
- Sandbox: none

## Pass criteria
- Restoring the packaged snapshot onto a house whose living-room pump is named "Living Room Heater", with an Office heat pump and an Erik's-room heater, sets the living-room `power_scale` to 0.15.
- At `u = 0.214` and `T_out = 1.35 °C`, that pump's `thermal_power` matches scale 0.15. Scale 1.0 is the logged 1204.7 W.
- Office and Erik's room keep their own fitted scales when those scales are stored by room and kind or by heater entity, and they do not receive the living-room 0.15.
- A fitted key that matches no live source logs a WARNING and does not change a source.
- A snapshot written with room and kind still applies after the display names change.
- `heating_assistant/heatingassistant` and `heating_assistant/custom_components` match the root tree after sync.

## Work packages
1. Characterise the multi-source restore on the real heat pump, then map scales by identity.

## Open items
- None.

## Tracker
- Provider: jira
- Story: none
- Task: SWD-675
- Sub-tasks: none (single package)
- Branch: cursor/heater-scale-mapping-654b
- PR: https://github.com/marcuskrogh/HeatingAssistant/pull/730
- Classification: bug
- Workflow: fix-fast

## Next
`/ship SWD-675` — review-only delivery; do not merge, tag, release, or install.
