# Architecture: map fitted heater scales by room

## Shape
- Lives: `heatingassistant/engine/parameter_lifecycle.py`, in the existing scale restore seam (`restore_estimated_parameters` → `apply_heater_scales`).
- Depends on: heat-source `name`, `room`, `heater_entity`, and class name. No new module and no solver change. `HeatPump.thermal_power` stays the plant curve the test asserts.
- Seams: `_bind_heater_scales` chooses the source; `_apply_scales_to_sources` writes `power_scale` and logs an unmapped key. Snapshots from `_source_snapshot` carry `room`, `kind`, and `heater_entity` beside `power_scale`.
- Will not add: a config flag, a second scale store, or a display-name alias table beyond the packaged "Heat pump" key.

## Neighbourhood
- Opened modules/boundaries: parameter snapshot restore. `store_identified_parameters` and `apply_estimated_parameters` call the same applicator so a renamed source is not a second matcher.
- Major refinement (or none): none. The public `apply_heater_scales` signature gains optional `fitted_rooms`.

## Tracker
- Task: SWD-675
- Branch: cursor/heater-scale-mapping-654b
