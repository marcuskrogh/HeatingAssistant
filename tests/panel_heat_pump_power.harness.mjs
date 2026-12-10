/**
 * Heat-pump power plot: the original power chart design, with the shaded
 * infeasible regions following the time-varying max heating and max cooling
 * power from the per-step forecast fields (PR #736).  Electrical power and COP
 * appear only in the tooltip.  Rooms without those fields keep the rated corridor.
 *
 * Run: node tests/panel_heat_pump_power.harness.mjs
 */
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const charts = await import(
  pathToFileURL(join(ROOT, 'heatingassistant/app/static/js/charts/room-charts.js')).href
);

function assert(cond, msg) {
  if (!cond) {
    console.error('FAIL:', msg);
    process.exit(1);
  }
}

const T0 = Date.parse('2026-12-01T12:15:00+00:00');
const STEP = 900 * 1000;

/** Example step from the brief, scaled by outdoor temperature. */
function pumpStep(i, outdoor, canCool) {
  const qMax = 2592.8 + 75 * (outdoor - 2);
  const q = 2230.6 + 40 * (outdoor - 2);
  const cop = 4.361 + 0.09 * (outdoor - 2);
  return {
    time: new Date(T0 + i * STEP).toISOString(),
    outdoor_temp: outdoor,
    heating_power: q,
    heating_capacity: qMax,
    delivered_thermal_power_W: q,
    max_heating_power_W: qMax,
    max_cooling_power_W: canCool ? 1453.9 - 40 * (outdoor - 2) : 0,
    electrical_power_W: q / cop,
    cop: i === 3 ? null : cop,
  };
}

const outdoors = [2, -1, -4, 0, 5];
const coolRoom = {
  max_power: 4500, current_rated_max_power: 4500, max_cooling_power: 1800,
  forecast: outdoors.map((o, i) => pumpStep(i, o, true)),
};
const heatOnlyRoom = {
  max_power: 4500, current_rated_max_power: 4500,
  forecast: outdoors.map((o, i) => pumpStep(i, o, false)),
};
const heaterRoom = {
  max_power: 1500, current_rated_max_power: 1500,
  forecast: outdoors.map((o, i) => ({
    time: new Date(T0 + i * STEP).toISOString(), heating_power: 700, heating_capacity: 1500,
  })),
};

// ---- heatPumpTrace ----------------------------------------------------------
assert(charts.heatPumpTrace(heaterRoom) === null, 'no trace without max_heating_power_W');
assert(charts.heatPumpTrace(undefined) === null, 'no trace without a forecast');

const cool = charts.heatPumpTrace(coolRoom);
assert(cool.maxHeating.length === 5, 'max heating on every step');
assert(Math.abs(cool.maxHeating[0].y - 2.5928) < 1e-9, 'max heating in kW');
assert(cool.maxHeating[2].y < cool.maxHeating[4].y, 'max heating follows outdoor temperature');
assert(cool.maxCooling.length === 5 && cool.maxCooling.every((p) => p.y < 0), 'max cooling plotted below zero');
assert(Math.abs(cool.electricalKw.get(T0) - 2230.6 / 4.361 / 1000) < 1e-9, 'electrical power in kW');
assert(cool.cop.get(T0) === 4.361 && !cool.cop.has(T0 + 3 * STEP), 'null COP is left out');

const heatOnly = charts.heatPumpTrace(heatOnlyRoom);
assert(heatOnly.maxCooling.length === 0, 'max cooling dropped when the source cannot cool');

// ---- powerGaugeBounds -------------------------------------------------------
let g = charts.powerGaugeBounds(coolRoom);
assert(g.max === 2592.8 && Math.abs(g.min + 1453.9) < 1e-9, 'gauge uses the first step, not the rating');
g = charts.powerGaugeBounds(heatOnlyRoom);
assert(g.max === 2592.8 && g.min === 0, 'heat-only gauge bottoms at zero');
g = charts.powerGaugeBounds(heaterRoom);
assert(g.max === 1500 && g.min === null, 'electric heater keeps the rated capacity');

// ---- buildPowerChart --------------------------------------------------------
function fakeChart() {
  return {
    rendered: null,
    tooltip: undefined,
    render(datasets, limits) { this.rendered = { datasets, limits }; },
    setTooltipAfterBody(fn) { this.tooltip = fn; },
  };
}
const labels = (c) => c.rendered.datasets.map((d) => d.label);
const dsOf = (c, label) => c.rendered.datasets.find((d) => d.label === label);
const price = [{ x: T0, y: 1.5 }];
const planned = [{ x: T0, y: 2230.6 }];

let c = fakeChart();
charts.buildPowerChart(c, [], planned, [], price, coolRoom, T0, { forecastOnly: true });
assert(JSON.stringify(labels(c)) === JSON.stringify(['Planned Power', 'Price', 'Heating Capacity', 'Cooling Capacity']),
  `original series only: ${labels(c)}`);
for (const label of ['Heating Capacity', 'Cooling Capacity']) {
  const d = dsOf(c, label);
  assert(d.pointRadius === 0, `${label} draws no points`);
  assert(d.backgroundColor === 'rgba(229,115,115,0.12)', `${label} is shaded with the original colour`);
}
assert(dsOf(c, 'Heating Capacity').fill === 'end' && dsOf(c, 'Cooling Capacity').fill === 'start', 'shading fills toward the axis edges');
for (const label of ['Heating Capacity', 'Cooling Capacity']) {
  const d = dsOf(c, label);
  assert(d.borderWidth === 0 && d.borderColor === 'transparent' && !(d.borderDash?.length),
    `${label} is shade only, with no boundary line`);
}
const heatPts = dsOf(c, 'Heating Capacity').data;
assert(heatPts.length === 5 && heatPts[2].y < heatPts[4].y, 'heating shade follows the time-varying max heating');
assert(dsOf(c, 'Cooling Capacity').data.every((p) => p.y < 0), 'cooling shade is below zero');
const yMaxCool = c.rendered.limits.yMax;
assert(yMaxCool < 4.0, `axis follows the trace, not the 4.5 kW rating (yMax ${yMaxCool})`);
assert(c.rendered.limits.yMin < -1.4, 'axis reaches max cooling');
let lines = c.tooltip([{ parsed: { x: T0 } }]);
assert(lines.length === 4 && lines[0].startsWith('Electrical power: 0.5 kW')
  && lines[1] === 'Coefficient of performance: 4.36'
  && lines[2] === 'Max heating (thermal): 2.6 kW' && lines[3] === 'Max cooling (thermal): -1.5 kW',
`tooltip lines: ${lines}`);
lines = c.tooltip([{ parsed: { x: T0 + 3 * STEP } }]);
assert(lines.length === 3 && lines[0].startsWith('Electrical power')
  && !lines.some((l) => l.startsWith('Coefficient')), 'no COP line when COP is null');

// History window: the shading holds the first step's limits flat before the forecast.
c = fakeChart();
charts.buildPowerChart(c, [{ x: T0 - STEP, y: 600 }], planned, [], price, coolRoom, T0 - 12 * STEP);
const withHistory = dsOf(c, 'Heating Capacity').data;
assert(withHistory.length === 6 && withHistory[0].x === T0 - 12 * STEP && withHistory[0].y === withHistory[1].y,
  'history window holds the first step flat');

c = fakeChart();
charts.buildPowerChart(c, [], planned, [], price, heatOnlyRoom, T0, { forecastOnly: true });
assert(labels(c).includes('Heating Capacity') && !labels(c).includes('Cooling Capacity'), 'heat-only room shades no cooling');
assert(c.rendered.limits.yMin < 0.01, 'heat-only axis still includes zero');

c = fakeChart();
charts.buildPowerChart(c, [], [{ x: T0, y: 700 }], [], price, heaterRoom, T0, { forecastOnly: true });
assert(labels(c).includes('Planned Power') && labels(c).includes('Heating Capacity'), 'fallback keeps the corridor');
assert(dsOf(c, 'Heating Capacity').data[0].y === 1.5, 'fallback shades from heating_capacity');
assert(c.tooltip === null, 'fallback has no extra tooltip lines');

// ---- updatePowerChartBounds: a fallback chart follows the trace on refresh ---
c = fakeChart();
charts.buildPowerChart(c, [{ x: T0 - STEP, y: 600 }], [{ x: T0, y: 700 }], [], price, heaterRoom, T0 - 12 * STEP);
c._chart = {
  data: { datasets: c.rendered.datasets },
  options: { scales: { y: {} } },
  update() { this.updated = true; },
};
charts.updatePowerChartBounds(c, coolRoom, T0 - 12 * STEP);
const after = c._chart.data.datasets;
assert(after.some((d) => d.label === 'Planned Power'), 'refresh keeps the Planned Power line');
assert(after.find((d) => d.label === 'Heating Capacity').data[1].y === 2.5928, 'refresh moves the heating shade to the trace');
assert(after.some((d) => d.label === 'Cooling Capacity'), 'refresh adds the cooling shade');
assert(c._chart.options.scales.y.max < 4.0, 'refresh rescales to the trace');
assert(typeof c.tooltip === 'function', 'refresh sets the tooltip lines');

charts.updatePowerChartBounds(c, heaterRoom, T0 - 12 * STEP);
assert(c._chart.data.datasets.find((d) => d.label === 'Heating Capacity').data.at(-1).y === 1.5, 'refresh falls back cleanly');
assert(c.tooltip === null, 'fallback refresh clears the tooltip lines');

// ---- power_bounds_history: reachable bounds over the history window --------
// Collect every failure in this block so a run on the base branch lists all of them.
const failures = [];
const check = (cond, msg) => { if (!cond) failures.push(msg); };
const near = (a, b, tol = 1e-9) => a != null && b != null && Math.abs(a - b) < tol;
const { SHADING_DATASET_LABELS } = await import(
  pathToFileURL(join(ROOT, 'heatingassistant/app/static/js/components/time-series-chart.js')).href
);

const H0 = T0 - 12 * STEP;
const historyRows = Array.from({ length: 12 }, (_, i) => ({
  time: new Date(H0 + i * STEP).toISOString(),
  max_heating_power_W: 2900 + 250 * Math.sin(i / 2),
  max_cooling_power_W: 1150 + 30 * i,
}));
const histRoom = { ...coolRoom, power_bounds_history: historyRows };
const measured = [{ x: T0 - 2 * STEP, y: 600 }];

c = fakeChart();
charts.buildPowerChart(c, measured, planned, [], price, histRoom, H0);
const hHeat = dsOf(c, 'Heating Capacity')?.data ?? [];
const hCool = dsOf(c, 'Cooling Capacity')?.data ?? [];
const pastHeat = hHeat.filter((p) => p.x < T0);
const pastCool = hCool.filter((p) => p.x < T0);
check(pastHeat.length === 12 && pastHeat.every((p, i) => p.x === H0 + i * STEP
  && near(p.y, historyRows[i].max_heating_power_W / 1000)),
`heating history follows power_bounds_history (got ${JSON.stringify(pastHeat.map((p) => p.y))})`);
check(new Set(pastHeat.map((p) => p.y)).size > 1, 'heating history is not flat');
check(pastCool.length === 12 && pastCool.every((p, i) => p.y < 0
  && near(p.y, -historyRows[i].max_cooling_power_W / 1000)),
`cooling history is below zero and follows the array (got ${JSON.stringify(pastCool.map((p) => p.y))})`);
check(hHeat.filter((p) => p.x >= T0).length === 5 && near(hHeat.find((p) => p.x === T0)?.y, 2.5928),
  'heating joins the forecast at NOW');
check(hCool.filter((p) => p.x >= T0).length === 5, 'cooling joins the forecast at NOW');
check(hHeat.every((p, i) => i === 0 || p.x > hHeat[i - 1].x), 'heating bound is ordered in time with no duplicate x');

for (const [label, fill] of [['Heating Capacity', 'end'], ['Cooling Capacity', 'start']]) {
  const d = dsOf(c, label);
  check(d && d.borderWidth === 0 && d.borderColor === 'transparent' && !(d.borderDash?.length),
    `${label} is shade only, with no boundary line (${d?.borderColor}, ${d?.borderWidth})`);
  check(d && d.stepped === 'before' && d.fill === fill && d.backgroundColor === 'rgba(229,115,115,0.12)',
    `${label} keeps the stepped shading`);
  check(SHADING_DATASET_LABELS.has(label), `${label} has no legend entry`);
}

const boundYs = [...hHeat, ...hCool].map((p) => p.y);
const hi = Math.max(...boundYs);
const lo = Math.min(...boundYs);
const span = hi - lo;
const { yMin, yMax } = c.rendered.limits;
check(yMax >= hi && yMax - hi <= 0.03 * span, `yMax is just above the highest bound (${yMax} vs ${hi})`);
check(yMin <= lo && lo - yMin <= 0.03 * span, `yMin is just below the lowest bound (${yMin} vs ${lo})`);
check(!labels(c).some((l) => l.startsWith('Datasheet')), 'no datasheet line without datasheet fields');

let tip = c.tooltip?.([{ parsed: { x: T0 - 5 * STEP } }]) ?? [];
check(tip.some((l) => l.startsWith('Max heating (thermal):'))
  && tip.some((l) => l.startsWith('Max cooling (thermal):')),
`tooltip labels the bounds as thermal power (got ${JSON.stringify(tip)})`);

// Tuning preview (forecast only) shades the same bounds, with no edge.
c = fakeChart();
charts.buildPowerChart(c, [], planned, [], price, histRoom, T0, { forecastOnly: true });
for (const label of ['Heating Capacity', 'Cooling Capacity']) {
  const d = dsOf(c, label);
  check(d && d.borderWidth === 0 && d.borderColor === 'transparent' && d.backgroundColor === 'rgba(229,115,115,0.12)',
    `Tuning preview ${label} is shade only`);
  check(d && d.data.every((p) => p.x >= T0), `Tuning preview ${label} has no history`);
}

// Datasheet values stay off the plot. The axis and tooltip still use them.
const sheetRoom = {
  ...histRoom,
  power_bounds_history: historyRows.map((r) => ({
    ...r, datasheet_max_heating_power_W: 3600, datasheet_max_cooling_power_W: 1700,
  })),
  forecast: histRoom.forecast.map((e) => ({
    ...e, datasheet_max_heating_power_W: 3500, datasheet_max_cooling_power_W: 1650,
  })),
};
c = fakeChart();
charts.buildPowerChart(c, measured, planned, [], price, sheetRoom, H0);
check(!dsOf(c, 'Datasheet Max Heating') && !dsOf(c, 'Datasheet Max Cooling'),
  'datasheet bounds are not drawn as line series');
check(c.rendered.limits.yMax >= 3.6 && c.rendered.limits.yMin <= -1.7, 'a nearby datasheet value still fits on the axis');

// A datasheet line far outside the reachable range does not squash the data.
const farRoom = {
  ...histRoom,
  forecast: histRoom.forecast.map((e) => ({ ...e, datasheet_max_heating_power_W: 6300 })),
};
c = fakeChart();
charts.buildPowerChart(c, measured, planned, [], price, farRoom, H0);
check(!dsOf(c, 'Datasheet Max Heating') && c.rendered.limits.yMax - hi <= 0.03 * span,
  `a far datasheet value leaves the axis tight and is not drawn (yMax ${c.rendered.limits.yMax})`);
tip = c.tooltip?.([{ parsed: { x: T0 } }]) ?? [];
check(tip.includes('Datasheet max heating (thermal): 6.3 kW'), 'tooltip still gives the far datasheet value');

// Refresh follows the history as well.
c = fakeChart();
charts.buildPowerChart(c, measured, planned, [], price, coolRoom, H0);
c._chart = { data: { datasets: c.rendered.datasets }, options: { scales: { y: {} } }, update() {} };
charts.updatePowerChartBounds(c, histRoom, H0);
const refreshed = c._chart.data.datasets.find((d) => d.label === 'Heating Capacity').data;
check(near(refreshed[0].y, historyRows[0].max_heating_power_W / 1000) && refreshed.length === 17,
  'refresh draws the history from power_bounds_history');
check(c._chart.options.scales.y.max - hi <= 0.03 * span, 'refresh uses the tight axis');

// Without the array the history stays flat with the old 5 % axis.
c = fakeChart();
charts.buildPowerChart(c, measured, planned, [], price, { ...coolRoom, power_bounds_history: [] }, H0);
const flat = dsOf(c, 'Heating Capacity').data;
check(flat.length === 6 && flat[0].x === H0 && flat[0].y === flat[1].y, 'empty array keeps the flat history');
const fHi = Math.max(...coolRoom.forecast.map((e) => e.max_heating_power_W)) / 1000;
const fLo = -Math.max(...coolRoom.forecast.map((e) => e.max_cooling_power_W)) / 1000;
check(near(c.rendered.limits.yMax, fHi + 0.05 * (fHi - fLo), 1e-9), 'empty array keeps the 5 % axis margin');

// Electric heaters keep the rated corridor even when the backend sends the array.
c = fakeChart();
const heaterHist = {
  ...heaterRoom,
  power_bounds_history: historyRows.map((r) => ({ time: r.time, max_heating_power_W: 1500, max_cooling_power_W: 0 })),
};
charts.buildPowerChart(c, measured, [{ x: T0, y: 700 }], [], price, heaterHist, H0);
const hc = dsOf(c, 'Heating Capacity').data;
check(hc[0].x === H0 && hc[0].y === 1.5 && hc.length === 6 && !labels(c).includes('Cooling Capacity'),
  'electric heater keeps the rated corridor');
check(near(c.rendered.limits.yMax, 1.5 + 0.05 * 1.5) && near(c.rendered.limits.yMin, -0.05 * 1.5),
  `electric heater keeps the 5 % axis (${c.rendered.limits.yMin}, ${c.rendered.limits.yMax})`);
check(c.tooltip === null, 'electric heater has no extra tooltip lines');

// A refresh drops a datasheet line left on the chart and keeps the shade.
c = fakeChart();
charts.buildPowerChart(c, measured, planned, [], price, sheetRoom, H0);
c._chart = { data: { datasets: c.rendered.datasets }, options: { scales: { y: {} } }, update() {} };
c._chart.data.datasets.push({
  label: 'Datasheet Max Heating',
  data: [{ x: T0, y: 3.6 }],
  borderWidth: 1,
  borderDash: [4, 4],
  borderColor: 'red',
});
charts.updatePowerChartBounds(c, sheetRoom, H0);
check(!c._chart.data.datasets.some((d) => String(d.label).startsWith('Datasheet')),
  'refresh removes a datasheet limit line');
const shaded = c._chart.data.datasets.find((d) => d.label === 'Heating Capacity');
check(shaded && shaded.borderWidth === 0 && shaded.backgroundColor === 'rgba(229,115,115,0.12)'
  && shaded.fill === 'end',
  'refresh keeps the heating shade and no stroke');

// Comfort-band limits on the temperature chart are shade only.
c = fakeChart();
const band = [{ x: T0, y: 22 }, { x: T0 + STEP, y: 23 }];
const bandLo = [{ x: T0, y: 18 }, { x: T0 + STEP, y: 19 }];
charts.buildTemperatureChart(
  c, [], [], [], [], [{ x: T0, y: 21 }], [], [], band, [], bandLo, null,
  { forecastOnly: true },
);
for (const [label, side] of [['Constraint Upper', 'below'], ['Constraint Lower', 'above']]) {
  const d = dsOf(c, label);
  check(d && d.borderWidth === 0 && d.borderColor === 'transparent' && !(d.borderDash?.length),
    `${label} is shade only (${d?.borderColor}, ${d?.borderWidth})`);
  check(d && d.fill && d.fill[side] === 'rgba(229,115,115,0.12)', `${label} keeps its shade`);
}

if (failures.length > 0) {
  for (const f of failures) console.error('FAIL:', f);
  process.exit(1);
}

console.log('panel_heat_pump_power harness: ok');
