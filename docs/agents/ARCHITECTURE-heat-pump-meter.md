# Architecture: metered heat pump

The curve lives in `heatingassistant/engine/heat_sources/metered_curve.py`.
`HeatPump` uses it only when a curve is attached. The plant already calls
`smooth_thermal_power(u, T_out)` with the outdoor temperature of that horizon
step, so the activation stays in `[u_min, u_max]` and the watts follow the curve.

Migration runs at the end of `restore_estimated_parameters`. It recognises
internal gain 1550 W together with `power_scale` 0.15, attaches
`living_room_metered_curve()`, sets the stored scale aside, and clears that
internal gain. The scale is not applied on a pump that has a curve.

Forecast rows are filled from the same curve at each outdoor-forecast sample.
Room thermal mass, loss, internal gain, and solar scale are identified with
the curve's heat as a known input and stored in the living-room snapshot.
