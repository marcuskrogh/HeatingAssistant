# Step test

A step test holds one room's heater at a sequence of setpoints so you can
record how the room responds. Heating Assistant runs the clock, writes the
heater, and stores the samples. You do not need a Home Assistant script.

Normal planning for that room keeps running, but it publishes no heater
command while the test is in its window. When the test finishes or you stop
it, that room returns to normal control. The same happens if the test aborts.

## What you define

Each room has its own test:

- A start time. Leave it out to start immediately.
- A hard end time. At this time the room returns to normal control, even if a
  block has time left.
- An ordered list of blocks. Each block is either
  - an offset in degrees from the heater's own room-temperature reading, or
  - an absolute setpoint in degrees Celsius,
  plus a duration.

The offset is measured **once**, from the first good reading of the heater's
own room-temperature sensor after the test has started. Later readings do not
move the target. The same target is written again every 5 minutes (change
this with `reapply_s`) so a missed write is repeated without chasing the sensor.

Times need a timezone offset, for example `2026-12-07T21:00:00+01:00`.

## How to start, stop, and read status

In Home Assistant, open **Developer tools → Actions** and run:

- `heating_assistant.start_step_test`
- `heating_assistant.stop_step_test`
- `heating_assistant.export_step_test`

The App must be running. After you install an update that adds these actions,
restart Home Assistant Core once so it loads them. Settings shows **Restart
required** when that restart is still outstanding.

Each room that has a test gets a sensor named `<room> step test`, for example
`sensor.heating_assistant_step_test_living_room`. Its state is one of:

| State | Meaning |
| --- | --- |
| `scheduled` | Waiting for the start time. Normal control is still in charge. |
| `running` | Inside the window and writing the heater. |
| `paused` | Inside the window, but the heater is unavailable or its room-temperature reading is missing. The schedule does not wait. |
| `finished` | The hard end was reached. Normal control is restored. |
| `aborted` | You stopped it, or a safety check stopped it. Normal control is restored. |

Attributes include the current block, the commanded setpoint, and the seconds
left until the hard end. The sensor also shows the data-file path.

## If the heater drops offline

The schedule stays on the wall clock. The gap is marked in the data file.
Writing starts again when the heater is available, at whatever block the clock
says, using the same locked target.

The test aborts and restores normal control if:

- the heater stays unavailable for more than 30 minutes (`unavailable_limit_s`, default 1800), or
- a room temperature sensor configured for that room goes outside 17–26 °C
  (`min_temp_c` and `max_temp_c`).

The heater's own sensor is recorded, but it does not trip that bound while a
room temperature sensor is available. If no room sensor is available, the
heater's own reading is used.

A Home Assistant restart does not reset the schedule. The App keeps the test
and continues at the block the clock has reached. The test state is also saved
on the App disk, so an App restart resumes the same block or, if the hard end
has already passed, restores normal control.

## Where the data goes

Samples are written at the control interval (default 15 minutes) and on every
heater write. Each row has the time, the block, the commanded setpoint and
offset, the locked baseline, the heater's own reading, the room temperature
sensors used by the model, outdoor temperature, electrical power, the energy
counter, and whether the heater was available.

Files are under the Home Assistant config directory:

```text
/config/heating_assistant/experiments/<room>/<start>.csv
/config/heating_assistant/experiments/<room>/<start>.json
```

The JSON file is the metadata (the definition, the locked baseline, and the
final state). `export_step_test` returns these paths. The comma-separated
file is the sample log.

On the first start, the App also bridges the power and energy sensors you
name, if they were not bridged already, so those values can be recorded.
That bridge stays in place after the test.

## Example: short daytime check

This starts immediately, holds the current heater reading for 20 minutes,
then one degree above it for 20 minutes, and stops at 15:00 even if you
forget. Replace the end time with today's date.

```yaml
action: heating_assistant.start_step_test
data:
  room: Living Room
  end: "2026-12-07T15:00:00+01:00"
  power_entity: sensor.living_room_heatpump_powerpv
  energy_entity: sensor.heat_pump_energi
  blocks:
    - offset_k: 0
      duration: "00:20:00"
    - offset_k: 1
      duration: "00:20:00"
```

Stop it early with:

```yaml
action: heating_assistant.stop_step_test
data:
  room: Living Room
```

## Example: overnight living-room test

0 degrees from 21:00 to 24:00, +1 degree from 00:00 to 02:00, +3 degrees from
02:00 to 05:00, and 0 degrees from 05:00 to 07:00. Hard end 07:00.
Offsets are from the heater reading locked at 21:00.

```yaml
action: heating_assistant.start_step_test
data:
  room: Living Room
  start: "2026-12-07T21:00:00+01:00"
  end: "2026-12-08T07:00:00+01:00"
  reapply_s: 300
  unavailable_limit_s: 1800
  min_temp_c: 17
  max_temp_c: 26
  power_entity: sensor.living_room_heatpump_powerpv
  energy_entity: sensor.heat_pump_energi
  blocks:
    - offset_k: 0
      duration: "03:00:00"
    - offset_k: 1
      duration: "02:00:00"
    - offset_k: 3
      duration: "03:00:00"
    - offset_k: 0
      duration: "02:00:00"
```

Call this before 21:00. The state stays `scheduled` until 21:00, and normal
control continues until then. At 21:00 the room's heater is taken over by the
test. At 07:00 it returns to normal control.

The data file for this start time is:

```text
/config/heating_assistant/experiments/living_room/20261207T210000+0100.csv
```
