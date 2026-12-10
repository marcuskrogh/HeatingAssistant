# Power bounds history: screenshots

Mocked payloads only (`mock.js`). No Home Assistant, no live data.

- `serve.py <static_root> <port>` serves `page.html` against one static tree:
  the base branch (`git archive 078ed481 heatingassistant/app/static`) for the
  `before-*` shots, this branch's `heatingassistant/app/static` for `after-*`.
- Shots were taken with headless Edge:
  `msedge --headless=new --window-size=1280,620 --screenshot=<file> "http://127.0.0.1:<port>/?room=living-room&tag=after"`
  (phone: `--window-size=390,660 --force-device-scale-factor=2`).
- Rooms: `living-room` (heat pump, heat_cool), `office` (1.5 kW electric heater),
  `living-room-datasheet` (6.3 kW / 3.5 kW datasheet fields),
  `living-room-datasheet-near` (3.7 kW / 1.5 kW, illustrative).
