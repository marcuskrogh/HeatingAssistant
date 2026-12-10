# Living Room step test: abort and restore (Mon 7 Dec 2026, Copenhagen time)

The script stalled after the pump went unavailable at 02:56-03:11. I followed the plan's abort and restore path. I did not resume the remaining steps.

## State at 04:13:30, before the abort
- script.lr_step_test: on (current 1). Last climate write from the script was 02:55 (setpoint 27, +2 K), then a 15-minute delay that never finished. Climate last_updated was 03:11:30 (when the pump came back).
- Pump: heat_cool, setpoint 27.0, unit current temperature 25.0, unit sensor 25.0.
- Room sensors: 24.16 and 23.84 C. Garden door off, window off. Backstop on, never triggered.
- Office heater already unavailable (I did not touch it). Erik's Room heater: heat at 22.7. X1C chamber light on.
- watch_only still true on Living Room only.

## What I changed
- 04:13:52: stopped script.lr_step_test (script.turn_off / run stop). It went off.
- 04:13:57: logbook line: "ABORT: script stalled after climate unavailable 02:56-03:11. Unit set to 0 K."
- 04:14:01: set the pump to heat_cool at 25.0 (0 K: the unit sensor was 25.0).
- About 04:14: POST /api/config with the complete rooms list, watch_only removed on Living Room only. Diff against app_config_before.json: no remaining differences. App health: ok, healthy, no issues.
- 04:14:56: the App wrote the Living Room pump to heat_cool, setpoint 28.0 (unit current 25.0). That is 55 seconds after the 0 K write, well inside the 20-minute window. The mode stayed heat_cool.
- About 04:16: deleted script.lr_step_test and automation.lr_step_test_backstop_temporary. Both now unknown (removed). X1C chamber light still on. Erik's Room heater still heat at 22.7. Office heater still unavailable; I did not change it.

## Valid data windows
- 0 K: 22:09:41 to 00:09:58 (Sun 6 Dec to Mon 7 Dec). Setpoint followed the unit sensor, one cycle late at times (26.0, then 25.5, 25.0, 24.0).
- +1 K: 00:09:58 to 02:10:16. Setpoint 25.0, then 25.5, then 26.0.
- +2 K: 02:10:16 to the abort. Setpoint 27.0 from 02:10:20. The pump and unit sensor were unavailable 02:56:31 to 03:11:30; after that the setpoint was still 27.0 until 04:14:01.
- +3 K block and the final 0 K block were not run.
- Energy counter (kWh): 2925.5 just before 22:09 (next 2925.8 at 22:24); 2926.2 just before 00:09 (next 2926.3 at 00:25); 2926.7 just before 02:10 (next 2926.9 at 02:25); unavailable at 02:56:31; 2927.1 at 03:11:30; 2927.5 at 03:56:30 (last reading before the abort).

## Files exported
Folder: /workspace/heating/rooms/step-test-2026-12-06/
History 6 Dec 21:00 to about 04:16 for every entity in plan section 6.3, as <entity_id>.json, plus logbook.json and 5-minute mean statistics for the two living-room sensors and the outdoor sensor (*.stats.5minute.json). Also app_config_after_restore.json. The climate file includes the 04:14:01 abort write and the 04:14:56 App write.

## Routine
The hourly routine lr-step-test-monday-stages has nothing left to do (no 07:00 restore). It should be deleted.

## Problems
- The script froze after the 02:56-03:11 unavailable gap and did not abort itself.
- The Office electric heater was already unavailable when I checked at 04:13. I left it alone. This is separate from the step test.
- Home Assistant was briefly hard to reach at the start of this run; a retry worked. No other failed steps.
