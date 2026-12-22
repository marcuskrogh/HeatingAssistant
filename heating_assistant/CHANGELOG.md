# Changelog

User-facing notes for the HeatingAssistant Home Assistant App. Supervisor
shows the section whose heading matches the version being installed. Headings
must be the exact calendar version on its own line.

# 2026.12.17

- The control log records heat-pump energy, climate read-back, wind, and who is in charge of each step. Planner records keep the forecast the solver actually used, plus how long the solve took. Older log files still export. The controller is unchanged.

# 2026.12.16

- Comfort schedule changes apply at the predicted sample time, not one sample later. Preheat and precool start in time for the new band instead of waiting until after the first violation.

# 2026.12.15

- Between planner samples, a climate unit keeps the offset from the last sample. When its own temperature reading changes, the target is rewritten as that reading plus the offset, on the 0.5 °C step, at most once a minute per zone, and never past the offset the planner commanded. This is the default (`climate_offset_hold`). Turning it off leaves the sample as the only write. A step test and a watch-only room are left alone (PR #715).

# 2026.12.14

- Living Room heat pump: full heating now asks for the configured maximum setpoint offset (5 K above the unit's own reading) instead of a hidden 3 K. The offset rises in a straight line with the command, so 100 % asks for more than 75 %. The setpoint is kept inside the range the climate entity reports itself (its own min_temp and max_temp); there is no built-in temperature limit.
- The planner no longer counts on the datasheet maximum (about 5.2 kW) at full command. It uses the measured offset map from the 6–7 Dec step test (0.129 of the maximum electrical power at 0 K, 0.233 at +3 K), extended in a straight line to the 5 K ceiling (0.302). That is about 0.86 kW electrical and 3.7 kW heat at 0 °C. This is an extrapolation, not a new fit, and runs once on App start (marker living_offset_ceiling_2026-12-12; one Revert undoes it).
- Comfort band: the nonlinear planner now applies both comfort penalties to band violations, linear and quadratic. Before, it ignored the linear one. Each solve sizes the linear penalty at 1.5 times the most the electricity can cost to correct 1 K at one step at the horizon's highest price, so the planner no longer stays slightly outside the band to save money. The quadratic penalty is sized to match the linear one at 0.5 K and takes over for larger violations. Inside the band only the price acts. A configured value that is already larger is kept.

# 2026.12.13

- Per-room tuning is now a room picker that shows one room at a time. Each penalty has a House / Room toggle, and "Use house values" resets the room. Fixes room values that could not be switched back on or off reliably on a phone (PR #770).

# 2026.12.12

- Fixes Daily Energy reading 0.0 kWh. Since 2026.11 the nonlinear planner no longer added up the room energy totals, so every energy total stayed frozen and today's energy came out as zero. The totals now grow on every control tick. Today's value counts from this update; whole days are correct from the next midnight (PR #768).

# 2026.12.11

- The controller's cooling and heating capacity now follow the outdoor-temperature forecast step by step. The cooling slope uses the same envelope as the plant (nothing below −10 °C, 3.5 kW until 21 °C, then the taper), instead of a constant 3.3 kW (PR #766).

# 2026.12.10

- Constraint limits on the room page and the Tuning preview are shown only as shading. The heating and cooling power limits still follow outdoor temperature over the history window and the forecast, and the comfort band is unchanged. The boundary lines on those limits, and the dashed datasheet limit lines, are no longer drawn (PR #764).

# 2026.12.9

- Fixes the artificially low heat-pump limits in the Living Room. Since 2026.12.5 the planner and the plots used the meter-fitted pump: heating capped by a 2340 W fitted value (about 2.3 kW at 7 °C, rising to about 3.5 kW only as it got colder) and cooling fixed at 1.16 kW. A one-time update now puts the Mitsubishi MSZ-LN25 on its datasheet limits: heating follows the datasheet capacity curve (6.3 kW at 7 °C, 5.3 kW at 0 °C, 3.2 kW at −15 °C) with a coefficient of performance that depends on outdoor temperature and load, and cooling follows the datasheet envelope (3.5 kW between −10 °C and 21 °C, tapering above, none below −10 °C). The previous pump is kept as one Revert entry in the parameter history (PRs #750, #757, #762).
- Command 0 now means off: the heat pump no longer delivers a minimum load at zero command, and a zero command switches the climate entity to `off`. Switching back on waits 15 minutes after the last mode change. There is no dead band and no hysteresis band (PR #759).
- The tooltip and API show the cooling efficiency (EER) on cooling steps; the planner's electricity cost is unchanged (PR #760).
- The room power plot draws the heating and cooling limits over the history window as well as the forecast, with visible edge lines on the shaded limits and a tighter power axis (PRs #756, #761).

# 2026.12.8

- A room can run a step test from Home Assistant (`heating_assistant.start_step_test` and `stop_step_test`). You set a start, a hard end, and blocks that are either a temperature offset or an absolute setpoint, plus a duration. The offset is taken once from the heater's own room-temperature reading and that same target is written again every five minutes, so a later reading does not move the setpoint. If the heater is unavailable, the schedule stays on the clock and writing resumes when it returns. The room returns to normal control at the hard end, when you stop the test, if the heater stays unavailable for 30 minutes, or if a room temperature sensor leaves 17–26 °C. Samples and a metadata file are written under `/config/heating_assistant/experiments/<room>/`. Restart Home Assistant Core once after this update so the new actions and the step-test sensor load.

# 2026.12.7

- Each forecast step now includes the planned delivered heat (`delivered_thermal_power_W`), in addition to the heat limits, electrical power and coefficient of performance already published in 2026.12.5 (PR #736).
- Solar-forecast timestamps that have a timezone are converted to UTC before the sun position is calculated, so a Copenhagen-local time is no longer treated as UTC (PR #738).
- The power plots on the room page and the Tuning preview keep their original design. The heat pump's time-varying heating and cooling limits are shown only as light red shading, with electrical power and the coefficient of performance in the tooltip (PR #739). The living-room heat limit in those plots stays the meter-fitted value from 2026.12.5 until the datasheet re-fit in PR #750.

# 2026.12.6

- On the Parameter estimation page, loading a stored dataset and then running Open loop, Open loop simulation, or EKF reconstruction uses that dataset. The plots already followed the loaded set; the run had kept the live window.

# 2026.12.5

- Heaters have no scaling term any more (`power_scale` is removed for every heat source). A stored value is dropped on load. Parameter estimation no longer fits a heater scale; a mismatch is carried by the room parameters.
- The Living Room heat pump is re-fitted to the electricity meter (8 Nov to 1 Dec): 2340 W heat cap, COP 5.86 at 7 °C, minimum load 0.72, draw rising 8.1 % per degree colder. The room is re-balanced to match: 146.45 W/K loss, 82.7 W internal gain, solar scale 2.207, capacity 200 MJ/K. The pump mode is not changed.
- Erik's Room drops its 0.806 panel scale. The room carries it instead: capacity 1.450 MJ/K, 8.88 W/K to outdoors and 150.3 W/K to the Living Room, with the same fit error. The Office was already unscaled and is unchanged.
- One Revert entry in the parameter history holds the previous Living Room, pump and Erik's Room values.
- The planner's energy cost uses the heat pump's draw at the forecast outdoor temperature. The heat-pump editor shows the draw coefficient.
- The forecast reports per-step heat capacity, electrical power and COP for the heat pump.

# 2026.12.4

- The Living Room one-node migration now recognises the stock Large-room configuration (capacity 9 MJ/K, resistance 0.05 K/W) and runs while the heat pump is in heat-and-cool, without changing that mode. The minimum load and the outdoor-temperature coefficient of performance apply whenever the pump is heating. The previous values go to the parameter history so the change can be reverted (PR #747).
- Health: `/api/health` no longer keeps a stale Supervisor MQTT discovery error after the broker is connected (PR #747).

# 2026.12.3

- Health: a Supervisor MQTT discovery error that happened at start-up is no longer kept as a warning after the broker has connected (PR #744).
- Heat pumps in heat mode can have a minimum load (`min_load_fraction`). The Living Room is moved once onto the fitted one-node model (capacity 200 MJ/K, loss 42.11 W/K, heat fraction 0.6851, solar scale 2.207, internal gain −944.4 W, minimum load 0.5). The previous values go to the parameter history so the change can be reverted (PR #745).

# 2026.12.2

- The Office and Erik's Room get the one-node models fitted in Mirra, in place of the old placeholder (capacity 2.5 MJ/K, resistance 0.05 K/W). The Office is 8.0 MJ/K and 32.5 W/K with 511 W of unexplained heat; Erik's Room is 1.169 MJ/K, 7.15 W/K to outdoors and 121.1 W/K to the Living Room, with a 1300 W panel at scale 0.806. Erik's room also gets its own controller penalties (input rate of movement 200, comfort-band 250 and 100, setpoint 0). A room already changed or identified is left alone; the previous values go to the parameter history (PR #742).

# 2026.12.1

- Each room can set its own input rate of movement penalty, comfort-band violation penalty and its linear term, and setpoint deviation penalty. The input rate of movement penalty is the old smoothing weight (the Tuning label was "Output smoothing"); a stored smoothing_weight is copied to the new name automatically. A room with no value keeps the house value, so behaviour is unchanged until a room value is set (PR #740).

# 2026.12.0

- A fitted heater scale is now matched to the right heater by its entity, or by its room and heat-source type, instead of only by its saved name. The Living Room heater gets its fitted scale (0.15) again; since the Office and Erik's room heaters were added it had silently used 1.0 (SWD-675, PR #730). A scale that matches no heater logs a warning and is not used.
- The Tuning preview no longer holds the live control lock while it solves. If the live controller is busy, the preview says so at once instead of hanging, and it never changes the live room state (PR #727).
- The Tuning preview runs as a background job. The button shows a running timer and the real failure reason when a preview fails (PRs #728 and #731).

# 2026.11.14

- Reconstruction on the Parameter Estimation page now replays a loaded dataset over its saved window instead of only the last 6 hours (PR #725).

# 2026.11.13

- A near-zero climate-heater fraction now uses the same idle command as no heat, so the panel is not told to hold its own reading (SWD-628).

# 2026.11.12

- A non-heat-pump climate heater is commanded as a pure offset from its own sensor. A positive fraction is no longer floored at the room setpoint (SWD-627).

# 2026.11.11

- The NMPC solver reuses the forward plant roll between the cost and the gradient (SWD-624). Finished plans are unchanged, and solves are about 1.5–2× faster.
- The two-room solve profile is in docs/perf/2room-solve-profile.md.

# 2026.11.10

- A room can be set to watch-only. It stays in the plan, log, and export, and no heat, off, or temperature command is published for it (SWD-622).

# 2026.11.9

- The price day latch now receives Energi Data Service tariffs from the Home Assistant bridge. A load from that source with missing or empty tariffs is ignored. Until the first valid load, the planner runs without an electricity price. A Nord Pool series still passes through.

# 2026.11.8

- After the price forecast refreshes, the planner still follows today's quarter-hour prices and then tomorrow's forecast. A time before the first stamp keeps the supplied price instead of the last forecast hour. Starting the App writes one control-log row.
- Energi Data Service prices are stored per Copenhagen day once they check out: 24 hourly tariffs above zero, the fixed additions above zero, and a price that matches spot plus those tariffs. A stored day is never replaced, so a tariff-less load after a restart is ignored. A forecast past tomorrow is not stored as an actual price. The tick price comes from the stored series. Until the first valid load, the planner omits the electricity price. The stored days survive an App restart.

# 2026.11.6

- A room-temperature update between samples no longer replaces the solved outdoor and price series with the current sensor. The hourly weather list and the quarter-hour price list (today's `raw_today`, then tomorrow's `forecast`) stay on the plan. A forecast stored as a map, or a price time without a timezone, still reaches the planner. The first sample after start, and the sample after a parameter restore, log planned heating power with the fitted power scale. The bridge reads its manifest off the Home Assistant event loop.

# 2026.11.5

- The planner again follows the weather, solar, and price forecasts across the horizon. A later reading of only the current outdoor temperature no longer flattens that forecast. Each control sample is written to the control log with the estimator values. Planned heating power uses the same scaled heat-pump model as the planner.

# 2026.11.4

- A control sample and a configuration save fill outdoor temperature, forecasts, prices, and the schedule before the planner solves. 2026.11.2 and 2026.11.3 started that solve without those inputs, so every solve failed and the heaters were left for the watchdog.

# 2026.11.3

- On the next start, if the Living Room is still using the 26 Sep parameter set, the App replaces it with the 8-12 Nov fit. The 26 Sep set stays in parameter history. Restore it by promoting that history entry (history index 0).

# 2026.11.2

- The controller solves once per 15-minute sample and writes the heater command once. A room-temperature reading between samples updates the estimate by the real time since the last update and does not start another solve. Saving configuration or a schedule does the same: one estimate step for the real elapsed time, one solve, and one write.

# 2026.11.1

- Room temperature filtered is the estimator air temperature. Heat loss is the outdoor model loss, including extra loss while a window override is active. Heating power measured is labelled as commanded model power, and heating power model publishes the same value. Parameter confidence shows the mass, resistance, and time-constant parts.

# 2026.11.0

- The App stores a control log of each control step, each planner solve, and each parameter change. Ingress can download it with `/api/export` and read the columns from `/api/export/schema`. The heat pump energy meter and internal temperature are included when those sensors are available. The controller is unchanged.

# 2026.10.1

- Parameter estimation Heating Input uses the configured model power map.
  A partial command stays at that fraction of heating or cooling capacity,
  and a full command is the configured capacity. An identified heater scale
  no longer lifts the historical trace above the heat pump maximum.

# 2026.09.36

- Overview MPC Load shows the true percent when the last planner solve
  overruns its budget, including values above 100%. The bar still fills
  completely when load is over 100%.

# 2026.09.35

- The parameter estimation progress window stays where you scrolled. It no
  longer jumps back to the top while the fit is updating.

# 2026.09.34

- A finished parameter estimation is saved under Identification Results even
  when the optimiser stops with a message other than the usual convergence
  reasons. Cancelled runs are still not saved.

# 2026.09.33

- On a phone, the Estimating pill, health pill, and start/stop button stay
  inside the navigation bar. The title shortens instead of pushing the bar
  wider than the screen.

# 2026.09.32

- The parameter estimation progress window scrolls on a phone when the fit
  charts are taller than the screen.

# 2026.09.31

- Finished parameter estimation is stored under Identification Results on the
  Identification page, even if you are not watching the overlay. Each result
  shows why it stopped, RMSE, and R². Load it into the form when you want to
  review, then Apply Parameters to write it to the live model.

# 2026.09.30

- Parameter estimation keeps running if you close the progress window. Overview,
  Controller Tuning, and Parameter Estimation show that a fit is in progress and
  reopen it. The page nav shows Estimating while a job is running. The progress
  window plots fit error and optimiser convergence, each with a title. Start
  another fit only after you stop the one that is already going.

# 2026.09.29

- Identification and room plots show air temperature only. Parameter
  estimation fits the one-node room model without a wall split or a wall
  start temperature.

# 2026.09.28

- The live house model is one air node per room. Room plots no longer
  show a wall-temperature series. Identification fits air mass, outdoor
  resistance, and internal gain — not a hidden wall start temperature.

# 2026.09.27

- The room wall temperature estimate no longer dives toward freezing when
  the heater pulses. Process noise on the slow mass node matches the air
  node in watts, not in kelvin, so leftover heat stays in a physical range.

# 2026.09.26

- Parameter estimation places N-step origins on the same sample grid as the
  planner. It still stops when the data fit stops improving, shows the best
  RMS so far, and the Identification wait follows the configured PE max
  compute time.

# 2026.09.25

- Parameter estimation launches N-step origins every two hours on a 15-minute
  grid, stops when the data fit stops improving, and shows the best RMS so
  far — not the last line-search spike. The Identification wait follows the
  configured PE max compute time and cancels the job if that wait ends.

# 2026.09.24

- Room temperature plots show the estimated wall/mass temperature as a
  transparent gray line (history and forecast). There is no wall
  measurement — only the filter and the planned roll.
- Room view Temperature, Heating Power & Price, and Disturbances plots share
  one time axis. Vertical grid lines and the now marker line up on desktop
  and on a phone-width screen.

# 2026.09.23

- Scheduled comfort and off periods apply across the NMPC look-ahead. Off
  periods keep the heater at zero unless a later comfort window needs
  preheat or precool. Comfort-to-comfort changes preheat or precool into
  the next band instead of waiting until it starts.
- Controller Tuning **Max compute time** (default 60 s) is a shared
  planner knob for Linear and Nonlinear. Nonlinear previously hard-capped
  every solve at one minute.

# 2026.09.22

- Controller Tuning planner cards use one even outline on all sides. The
  live planner is still the filled card; switching still needs Apply
  Changes.

# 2026.09.21

- Overview and room KPIs show one Next Compute ring and one MPC Load
  gauge for both Linear and Nonlinear. The extra Next NMPC ring is gone.

# 2026.09.20

- Nonlinear model predictive control uses the same sample interval and
  look-ahead as Linear. The old two-hour plan period and held-command
  grid are gone; a new nonlinear plan is solved each sample (typically
  tens of seconds of compute inside a 15 minute sample).

# 2026.09.19

- Controller Tuning planner cards show Linear or Nonlinear, then model
  predictive control, with a distinct in-use vs selected state. Switching
  the live solver still requires Apply Changes. Nonlinear timing uses a
  sample interval instead of a substep count. Linear-only cost weights
  (setpoint pull, heater-effort, linear band penalty, end-of-horizon)
  are hidden when Nonlinear is selected.

# 2026.09.18

- Controller Tuning lets you choose linear or nonlinear model predictive
  control. Shared weights stay in place when you switch, and each planner
  keeps its own timing settings.
- Nonlinear control holds the planned heater command between NMPC solves.
  The extra tracking loop on the planned temperature is gone, and the room
  Regulator Load card is removed. Heating units still map that command to a
  climate setpoint from the unit's internal temperature. The old heater
  P-gain field for the two-layer tracker is gone.

# 2026.09.17

- Next Control and Next NMPC rings stay in the computing overlay for the
  whole solver run, and load values, optimal trajectories, and plots refresh
  as soon as that solver finishes instead of waiting for the next dashboard
  cycle.

# 2026.09.16

- Next Control and Next NMPC rings no longer flash a computing overlay when
  the solver is idle after a countdown wrap. The spin still appears as soon
  as a compute starts, including in the first seconds after the timer resets.

# 2026.09.15

- Overview health now reflects only the sensors currently configured. Removed
  sensors no longer keep a leftover warning after they are taken out of the
  setup.

# 2026.09.14

- Config pages show the device and entity name on each sensor chip, so sensors
  that share a short name like TempPV can be told apart.

# 2026.09.13

- The Heating Assistant panel loads again after the last progress-popup
  change. A JavaScript syntax error had blocked the whole UI.

# 2026.09.12

- After automatic parameter estimation finishes, the progress popup stays
  open with a short reason the fit stopped (for example maximum iterations
  reached). An X in the upper right closes it, and stops a running fit
  without applying new parameters.

# 2026.09.11

- Automatic parameter estimation now runs one model fit from your current
  settings instead of several restarts. The progress plot no longer jumps
  back to a poor error every few dozen evaluations. Fit quality is unchanged.

# 2026.09.10

- Ingress type and shared chrome now follow one scale across pages and
  popups. Room-view plots stay the visual guide; other plots, including the
  parameter-estimation progress canvas, match those line widths and ticks.
- While automatic parameter estimation runs, a popup stays on screen (including
  on a phone) with RMS error against a 1 °C tolerance and a log plot of
  normalised fit quality. Time left sits in a thin footer. If the popup is
  taller than the screen, scroll inside it.

# 2026.09.9

- Next Control and Next NMPC rings show a spinning overlay and a computing
  label while that solver is running, including right after the countdown
  wraps, instead of staying idle until the next dashboard refresh.

# 2026.09.8

- Room schedule pages show each configured comfort period as a card you
  can open and edit. The inactive list stays hidden when it is empty.

# 2026.09.7

- Parameter estimation now shows a live popup while a fit is running: remaining
  time against the configured maximum, fit error, and a plot of that error
  moving toward zero. If the time limit is reached, previous parameters stay
  in place.

# 2026.09.6

- Solar-gain smoothing now continues after an App restart. The lag no
  longer reseeds to a sudden sky jump on the first sample.

# 2026.09.5

- Solar gain no longer jumps in one sample when cloud cover or a solar
  irradiance forecast steps. The watt trace after the usual sky model is
  low-pass filtered (default 30 min; set under Environment → Solar model)
  so history, NOW, and the forecast change gradually. Set the time
  constant to 0 to disable smoothing.

# 2026.09.4

- Parameter estimation now scores how well the model predicts indoor air over
  the same look-ahead the controller uses, instead of a long tiled open-loop
  window. If a run exceeds the time limit (default one minute), the previous
  parameters stay in place. Raise that limit under Configuration → Advanced,
  or use a shorter dataset.

# 2026.09.3

- Parameter Estimation open-loop and EKF reconstruction start the wall
  node from the fitted initial temperature of the current parameter set
  when you load a dataset that was used to estimate those parameters.
  Otherwise the wall initial temperature is fitted on the plotted window.
  The wall field says which of those two sources was used.

# 2026.09.2

- KPI cards at a glance are the original compact gauges again. The
  description sentence appears only after you open a card.

# 2026.09.1

- Expanding a KPI card moves that same card to the top of the section and
  grows it open. The page stays on the open card. Overview SYSTEM STATUS
  shows NMPC Load as last NMPC solve versus 10% of the NMPC period. The
  room view shows Regulator Load as last P-cycle versus 2 seconds. Open
  cards put the meaning under a Description heading and separate values
  with light row dividers.

# 2026.09.0

- Overview and room KPI cards include a short sentence saying what each
  figure is, both at a glance and when the card is open. The open card still
  lists the absolute values. First September App version.

# 2026.08.41

- Overview and room KPI cards stay the same at a glance. Click one to move
  it to the top of that section and open a larger card: the live value and
  animation on top, and a darker panel below with what the number means and
  the absolute figures. MPC LOAD still shows a percent; the open card lists
  last P-cycle time and last NMPC solve time in seconds.

# 2026.08.40

- Room Forecast shows the last NMPC temperature trajectory — the air
  path under two-hour heater holds, including the solver's fast-grid
  substeps, not a single constant. Weather updates no longer redraw a
  free-response that looks like the house is leaving the comfort zone.
  The fast loop tracks that same trajectory. Planned Power stays leftover
  planner power, which still steps only every two hours.

# 2026.08.39

- Solar gain on a cloudy day follows the weather cloud cover again, including
  the historical trace left of NOW. Missing current cloud percent no longer
  leaves that sample on an unattenuated clear-sky path while the forecast is
  scaled. An unused solar-irradiance tag is ignored.

# 2026.08.38

- Parameter Estimation Heating Input now plots cooling at the configured
  cooling capacity. Full cool no longer shows as minus the heating max
  (for example −7000 W when cooling is about −3500 W).

# 2026.08.37

- Room plots show the accepted heating plan again, and heaters step to
  that plan. A missing import had been discarding every new two-hour
  plan, so Forecast looked like the heater was off, Planned Power stayed
  at 0 kW, and the heater never received a command.

# 2026.08.36

- Running recommended parameter estimation on a week of stored data no
  longer fails with Load failed. The fit now runs in the background
  while the page waits for the result.

# 2026.08.35

- Room plots keep the planned temperature and heating trajectories, energy
  price forecast, and outdoor forecast after Home Assistant refreshes its
  entity list. Those series no longer go missing or flatten to a single value.

# 2026.08.34

- The Heating Assistant panel loads again. A missing room-chart helper had
  stopped the app on a load error after the last update.

# 2026.08.33

- During night or other planner-off intervals, heaters stay off unless room
  air drifts more than 1 °C from the planned temperature. Small preheat
  commands are still followed. Both the off-threshold and the 1 °C band are
  on Controller Tuning.

# 2026.08.32

- Room DISTURBANCES plots historical outdoor temperature and solar gain as
  solid lines again, so the chart is easier to read than the previous point
  cloud. Forecasts stay dashed. Grey outdoor and yellow solar colours are
  unchanged.

# 2026.08.31

- When a new two-hour heating plan is accepted, heaters step to that plan
  immediately instead of waiting for the next 15-minute tick, so commanded
  power no longer looks like a slow lag on each planner update.

# 2026.08.30

- Room-view Forecast no longer reuses current sunlight when a future solar
  irradiance step is missing; it uses the sky and cloud model instead.

# 2026.08.29

- Room-view Forecast re-simulates leftover planner power from the current
  estimator using the same implicit-Euler substeps as the optimiser, so
  updated weather still moves the plot, at the same accuracy the planner
  used. Controller Tuning preview with matching weights uses that series.

# 2026.08.28

- While a plan or control tick is computing, the matching countdown ring
  (next two-hour plan or next 15-minute control) shows a loading animation.
  Live values such as heating power stay as they are.

# 2026.08.27

- The 15-minute control countdown and the two-hour planner countdown now
  stay on the same Start clock, so they meet at every planner slot. While
  a new plan is being computed, heaters keep following the previous plan
  until the next 15-minute tick, and the compute KPI cards show a loading
  animation until the new values arrive. Room Forecast and Planned Power
  refresh when that plan lands, even if heaters wait for the next tick.

# 2026.08.26

- Room-view Forecast and Planned Power now follow the remaining two-hour
  plan from the current temperature: power still holds for two hours, and
  the temperature path is a resimulation of that leftover plan rather than
  a replay of the first interval or a frozen copy of the planner's air path.

# 2026.08.25

- The two-hour planner countdown now stays on the clock from when you press
  Start. Finishing a plan no longer restarts that timer, so heating cycles
  do not drift later and later.
- Room view Forecast and Planned Power now stay on the two-hour planner
  path after each 15-minute control tick, matching Controller Tuning
  preview: power holds for two hours, and the temperature forecast is
  the planner trajectory rather than a jittery short-step re-rollout.

# 2026.08.24

- Room view now plots the two-hour planner's path (Forecast and Planned
  Power) when that plan is better than leaving the heater off. A useful
  cooling plan is no longer dropped, so the next-day heat spike is not
  shown as if it were the optimum.

# 2026.08.23

- Heating Assistant now has its own icon in the App store and in
  Home Assistant Settings.

# 2026.08.22

- Heaters and heat pumps now heat or cool on the 15-minute loop when the
  room is already outside the comfort band, instead of waiting for the
  two-hour planner and holding the current temperature.
- After the two-hour planner accepts a path, climate and number commands
  update immediately instead of waiting for the next 15-minute tick.

# 2026.08.21

- Heat/cool planned power now shows cooling (negative kW) as soon as the
  two-hour planner finishes, instead of staying at zero through a heat spike.

# 2026.08.20

- When a heat pump can cool, the two-hour planner now uses negative power
  instead of sitting at zero.
- Overview and room pages now show two countdowns: the 15-minute control
  cycle and the two-hour planner cycle.

# 2026.08.11

- Heating now uses a two-rate planner: a slow nonlinear plan every two hours
  and a fast tracker every 15 minutes. Heaters stay at the last good plan if a
  solve fails, and switch off with a Home Assistant notice after five hours
  without a usable plan.

# 2026.08.10

- Parameter estimation now says one day can cover every recommended category,
  but several days usually give a more reliable model.

# 2026.08.9

- System Status no longer keeps a sensor warning when Home Assistant already
  has valid measurements for the configured tags.

# 2026.08.8

- Restart required is a Settings repair (same section as other apps), not a
  HeatingAssistant update. This release also removes a leftover update card.
  After you restart Home Assistant, it goes away.

# 2026.08.7

- Changelog text on the App update dialog.
- After a thin-bridge sync, Settings shows Restart required until you restart
  Home Assistant Core.

# 2026.08.6

- Parameter estimation keeps thermal mass near the selected room size.
