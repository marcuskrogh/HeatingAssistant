# Parameter Estimation & Controller Tuning

How to estimate thermal parameters (thermal mass, external resistance, inter-room
resistance, window geometry), run automatic ML identification from the panel, and
tune the MPC regulator to eliminate oscillation and short-cycling.

For the theory behind these models, see [Physics, Models & Control Theory](THEORY.md).

**Contents**

- [Thermal model parameters](#thermal-model-parameters)
- [Automatic parameter estimation](#automatic-parameter-estimation)
- [MPC controller tuning](#mpc-controller-tuning)

---

## Thermal model parameters

Accurate parameters lead to accurate predictions and better control. Use the tables
below as starting points, then refine with the **Parameter estimation** page or
manual overrides in **Configuration → Rooms**.

### Thermal mass `thermal_mass`

The effective thermal mass captures how much energy must be added (or removed) to
change the room's temperature by 1 K. It includes:

- **Air mass:** $\rho_{\text{air}} \times V_{\text{room}} \times c_{p,\text{air}} \approx 1.2\;\text{kg/m}^3 \times V \times 1005\;\text{J/(kg·K)} \approx 1200 \times V\;\text{J/K}$
- **Furniture and contents:** roughly 0.5–1 × air mass for a furnished room
- **Interior wall surface layers:** the inner few centimetres of plasterboard, brick, or timber absorb/release heat on the timescale of hours
- **Floor and ceiling finishes**

**Typical values:**

| Room type | Thermal mass (J/K) |
|-----------|:-----------------:|
| Small bedroom (15 m², light furnishing) | 2 – 4 × 10⁶ |
| Medium living room (25 m², typical furnishing) | 5 – 8 × 10⁶ |
| Large open-plan kitchen/living (40 m²) | 8 – 15 × 10⁶ |
| Brick-built room with tiled floor | add 20–50 % to above |

**Quick estimate:** start with `thermal_mass ≈ 4000 × floor_area_m2` (in J/K) and
adjust based on construction type and observation.

### External thermal resistance `r_external`

The external thermal resistance describes the overall thermal barrier between the
room and the outdoors: $R = 1 / (U \times A_{\text{total}})$.

You can also measure it empirically: run the room at a steady temperature with no
solar gain (night, overcast) and observe the steady-state heater power $Q$ [W] and
the indoor–outdoor temperature difference $\Delta T$ [K]. Then
$R_{\text{ext}} \approx \Delta T / Q$ [K/W].

**Typical values:**

| Building type | r_external (K/W) per room |
|---------------|:-------------------------:|
| Modern well-insulated house (2020s build) | 0.02 – 0.04 |
| Post-1980s double-glazed house | 0.04 – 0.07 |
| Pre-1970 poorly insulated house | 0.07 – 0.15 |
| Modern flat / apartment (interior rooms) | 0.1 – 0.3 |

### Inter-room thermal resistance `r_value`

This represents the thermal conductance of the wall, floor, ceiling, or doorway
between two adjacent rooms. Higher `r_value` means less heat exchange.

| Boundary type | r_value (K/W) |
|---------------|:-------------:|
| Open doorway / archway | 0.05 – 0.15 |
| Interior door (often open) | 0.1 – 0.2 |
| Interior door (usually closed) | 0.2 – 0.5 |
| Lightweight plasterboard partition | 0.15 – 0.3 |
| Brick or concrete interior wall | 0.3 – 0.6 |
| Insulated floor/ceiling between flats | 0.5 – 1.5 |

### Window orientation and tilt

The `orientation` key is the compass bearing of the **outward-facing normal** of
the window, measured clockwise from North.

| Direction | Value |
|-----------|:-----:|
| North | 0 |
| North-East | 45 |
| East | 90 |
| South-East | 135 |
| South | 180 |
| South-West | 225 |
| West | 270 |
| North-West | 315 |

For a roof window pitched towards the South at 30° from horizontal, use
`orientation: 180` and `tilt: 30`.

---

### Fitted Office and Erik's Room models (December 2026)

On first start after this change, an Office or Erik's Room that still has the old placeholder (capacity 2.5 MJ/K, resistance 0.05 K/W) gets the one-node model fitted in Mirra; the code and the derivation are in `heatingassistant/engine/room_fits.py`. It runs once per room (marker `room_fit_migrations`), skips a room that was changed or already identified, and writes the previous values to the parameter history so the Tuning page can revert them.

| Room | Capacity | Loss to outdoors | Other | Heater |
|---|---:|---:|---|---|
| Office | 8.0 MJ/K | 32.5 W/K | unexplained heat 511 W, solar 0 | 1300 W, scale 1.0 |
| Erik's Room | 1.169 MJ/K | 7.15 W/K | 121.1 W/K to the Living Room, no solar, no gain | 1300 W, scale 0.806 |

Erik's panel gives no heat below command 0.1 and 1300 (u - 0.1) / 0.9 W above it. The planner is linear in the command, so the scale 0.806 is the least-squares linear gain of that curve over the recorded commands; the actuation layer already idles the panel below 0.1. Erik's per-room penalties become 200 (input rate of movement), 250 and 100 (comfort band), 0 (setpoint). The plan length is the house horizon, not a per-room value.

## Automatic parameter estimation

Open **Parameter estimation** in the Ingress panel, select a room, and run ML
identification when you have enough heating history.
One day of data can cover every recommended category.
Several days of normal operation usually give a more reliable model.
The page also supports one-step EKF reconstruction, open-loop simulation,
and model-fit validation before you apply results.

The App service `estimate_parameters_ml` performs the same joint optimisation if
you call it programmatically; the panel is the supported workflow.

### What gets estimated

| Parameter | Physical meaning |
|-----------|------------------|
| `thermal_mass` | Energy required to heat the room by 1 K [J/K] |
| `r_external` | Thermal resistance to the outdoors [K/W] |
| `internal_gain` | Steady background heat not from the controllable source [W] |
| `power_scale` | Multiplier on the nominal heat-source rating (per source) |

Lock individual parameters on the room detail page if you want the estimator to
hold them fixed. **Parameter confidence** on each room tile summarises whether the
active values pass physical range checks.

### Persistence and reset

Successful ML runs are saved in the App configuration and reloaded on restart, so
you do not need to re-estimate after every reboot. Use **Reset to Defaults** on
the room's parameter page to discard stored estimates and revert to configured
presets.

Re-estimate when the physical setup changes (new radiator, insulation work, etc.)
or when confidence warnings persist after a week of normal heating.

### Interpreting confidence warnings

| Warning | Likely cause |
|---------|-------------|
| `thermal_mass out of range` | Value below ~50 000 J/K or above ~200 000 000 J/K — too little data or a bad run |
| `r_external out of range` | Below 0.001 K/W (implausibly good insulation) or above 1.0 K/W (implausibly leaky) |
| `time_constant out of range` | $\tau = R \times C$ outside 1–500 hours — unrealistic parameter combination |

A score below 100 % does not mean control will fail, but inspect the values and
consider more history or a re-run with problematic parameters locked.

---

## MPC controller tuning

Open **Tuning** and choose **linear** or **nonlinear** model predictive control.
Shared knobs keep their values when you switch. Both planners use the
same sample interval, look-ahead, and max compute time. Linear solves a quadratic program each
sample. Nonlinear solves the same receding-horizon problem on the nonlinear
house model (heavier compute). Use **Preview** before **Apply Changes**.

Live penalty weights take effect on the next planning cycle. Changing **Sample
interval** or **Look-ahead** rebuilds the planner. **Max compute time**
caps one planner solve (default 60 s); raise it if the solver is hitting the cap
every cycle.

### Tunable parameters

| Parameter | Config key | Default | Effect |
|-----------|-----------|---------|--------|
| **Planner** | `mpc_mode` | `nmpc` | `linear` (QP, lower compute, linearisation error) or `nmpc` (nonlinear program, same sample grid) |
| **Comfort offset** | `comfort_offset` | `2.0 °C` | Half-width of the soft comfort band around the setpoint |
| **Setpoint deviation penalty** | `tracking_weight` | `0` | Linear planner only — quadratic penalty on the gap between room temperature and the setpoint, including inside the band; `0` = stay inside the band only. Per room; a room with no value uses the house number |
| **Heater-effort penalty** | `energy_weight` | `0.01` | Linear planner only — penalises heater output. One house-wide number |
| **Price sensitivity** | `energy_price_weight` | `1.0` | Scales electricity-price cost when a price sensor is configured |
| **Input rate of movement penalty** | `input_rate_of_movement_penalty` | `0.1` | Quadratic penalty on how much a heater command changes from one step to the next. Per room; a room with no value uses the house number. A stored `smoothing_weight` is copied to this key on startup |
| **Comfort-band violation penalty** | `soft_constraint_weight` | `1000` | Quadratic penalty for leaving the comfort band. Per room; a room with no value uses the house number |
| **Comfort-band violation linear penalty** | `soft_constraint_linear_weight` | `0` | Extra penalty that grows in proportion to how far the room is outside the band (`0` = off). The nonlinear planner does not use this term. Per room; a room with no value uses the house number |
| **End-of-horizon weight** | `terminal_weight` | `100` | Linear only — end-of-plan tracking multiplier |
| **Sample interval** | `update_interval` | `900 s` | How often heater commands are applied (both planners) |
| **Look-ahead** | `horizon` / `nmpc_horizon_h` | `36 h` | How far the plan covers |
| **Max compute time** | `nmpc_max_compute_s` | `60 s` | Wall-clock cap for one Linear or Nonlinear planner solve |
| **EKF process noise** | `sigma_w` | `0.1` | Air-node intensity on **Parameter estimation**. The live plant is 1R1C (no wall-node process noise). |
| **EKF measurement noise** | `sigma_v` | `0.5` | On **Parameter estimation** — higher trusts sensors less |

### Diagnosing oscillations

Oscillations appear as repeated undershoot/overshoot around the setpoint. Common
causes and fixes:

**Look-ahead too short** — With only 30–60 minutes of look-ahead, the controller
overshoots then cuts off, repeating the cycle. Increase **Look-ahead** if you have
shortened it below roughly 2 h.

**Input rate of movement penalty too low** — The controller can swing a heater
command between 0 and 1 each step. Increase `input_rate_of_movement_penalty`
(try `0.5` → `1.0` → `2.0`). Set it on one room when only that room's heater
should move more slowly.

**Energy weight too high** — Minimum heating causes cool-down, then full-power bursts
and overshoot. Reduce `energy_weight` (e.g. toward `0.005`).

**Incorrect thermal parameters** — Underestimated `thermal_mass` makes the model
heat/cool too fast in simulation. Re-estimate on **Parameter estimation** or correct
manual values from the tables above.

### Step-by-step detuning procedure

1. On **Room detail**, compare measured temperature with the MPC forecast. If the
   forecast tracks the oscillation, tune controller weights; if the forecast is
   smooth but the room oscillates, fix thermal parameters first.

2. Increase `input_rate_of_movement_penalty` in steps (`0.5`, `1.0`, `2.0`).
   Allow one to two hours per change. Use the room row on Tuning when only one
   room should change.

3. If needed, increase `horizon` (when it was shortened).

4. Check `energy_weight` if the heater makes abrupt on/off transitions.

5. Re-run parameter estimation if predictions do not match actual temperatures.

### Heat pump short-cycling

Heat pumps suffer from rapid on/off commands. Increase the input rate of movement
penalty (starting around `0.5`) and ensure `horizon` is long enough that the planner
does not need aggressive last-minute corrections.

### Quick reference

| Symptom | Primary fix | Secondary fix |
|---------|-------------|---------------|
| MPC trajectory does not reach setpoint | ↑ `terminal_weight` (200 → 500) | ↑ `horizon` |
| Oscillating temperature | ↑ input rate of movement penalty (0.5 → 2.0) | ↑ `horizon` |
| Heater runs at 100 % then cuts off | ↓ `energy_weight` | ↑ `horizon` |
| Room never quite reaches setpoint | ↑ `terminal_weight` | ↓ `energy_weight` |
| Heat pump compressor short-cycling | ↑ input rate of movement penalty | ↑ `horizon` |
| Sluggish response | ↓ `energy_weight` or ↓ input rate of movement penalty | — |
| Slow drift despite smooth tracking | Correct `r_external` / `thermal_mass` | Re-estimate |

### Monitoring performance

The **Tuning** preview chart overlays measured temperature, MPC prediction,
setpoint, and planned power while you iterate. **Overview** and **System status**
show solve times and mean tracking error from the MPC performance sensor.
Linear solves are typically a fraction of a second. Nonlinear often uses most
of **Max compute time** (default 60 s) on a 15 min sample. If solves hit the cap
every cycle, raise `nmpc_max_compute_s` on Tuning, or shorten look-ahead if CPU
is constrained.

## Heat pump minimum load and the Living Room fit (3 Dec 2026)

**Minimum load.** Some heat pumps cannot switch off in heat mode: the lowest
compressor speed still delivers heat. The heat-source setting
`min_load_fraction` (m, 0 to 0.95, default 0 = unchanged behaviour) describes
that. With the command u between 0 and 1 the unit delivers the share
`m + (1 - m) u` of its full-load heat, and draws the same share of its full
electric power:

    heat   = (m + (1 - m) u) * electric_max * COP(outdoor temperature) * power_scale
    power  = (m + (1 - m) u) * electric_max            (no outdoor-temperature term)

`electric_max` is `max_power / cop_rated`, and the COP falls as it gets colder
(Carnot ratio at a 35 degC supply). The setting applies whenever the pump is heating, including in `heat_cool` mode, so the living-room unit can keep heat-and-cool. In `cool` mode there is no heating and the setting is ignored. Both
planners use it: the heat at command 0 is an offset in the model, the gain is
the slope `(1 - m) * electric_max * COP`, and the outdoor-temperature forecast
changes both over the planning horizon. The linear planner needs the
`thermal_power(0)` offset to find the steady-state command; the energy term
includes the draw at command 0. Actuation is unchanged: the unit's own
controller decides compressor speed, and the planner's command still goes out as
a setpoint offset.

**Living Room one-node migration.** Mirra's fit (SWD-692, capacity fixed at
200 MJ/K) is applied once, by the marker `living_room_one_node_2026-12-03`, to a
Living Room still on the placeholder, the 26 September set or the November set,
when its heat pump is in heat or heat-and-cool mode (the mode is left unchanged):

| Quantity | Value |
|---|---|
| Thermal mass | 200 MJ/K (fixed; the data only fix ratios) |
| Loss conductance | 42.11 W/K (`r_external` 0.02375 K/W) |
| Heat fraction eta (`power_scale`) | 0.6851 |
| Solar scale | 2.207 |
| Internal gain | -944.4 W |
| Pump | `min_load_fraction` 0.5, 3589 W rated heat and COP 8.5 at 15.7 degC (422 W electric at full load) |

The per-room weights (200 / 250 / 100 / 0) are not touched. The previous active
set, including the pump's earlier model, goes to the front of the parameter
history, so **Revert** on the Tuning page brings back the room and the pump. A
room someone has changed since is left alone and marked done.

Caveats: the capacity is not identified, so the room responds very slowly
(time constant about 1300 h); the negative internal gain and the solar scale
above 1 compensate each other and the heat fraction, and are not physical
values. Against held-out data the model improves on persistence by about 1 %.
