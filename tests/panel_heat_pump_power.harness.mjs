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
  assert(d.borderColor === 'transparent' && d.pointRadius === 0, `${label} draws no line`);
  assert(d.backgroundColor === 'rgba(229,115,115,0.12)', `${label} is shaded with the original colour`);
}
assert(dsOf(c, 'Heating Capacity').fill === 'end' && dsOf(c, 'Cooling Capacity').fill === 'start', 'shading fills toward the axis edges');
const heatPts = dsOf(c, 'Heating Capacity').data;
assert(heatPts.length === 5 && heatPts[2].y < heatPts[4].y, 'heating shade follows the time-varying max heating');
assert(dsOf(c, 'Cooling Capacity').data.every((p) => p.y < 0), 'cooling shade is below zero');
const yMaxCool = c.rendered.limits.yMax;
assert(yMaxCool < 4.0, `axis follows the trace, not the 4.5 kW rating (yMax ${yMaxCool})`);
assert(c.rendered.limits.yMin < -1.4, 'axis reaches max cooling');
let lines = c.tooltip([{ parsed: { x: T0 } }]);
assert(lines.length === 2 && lines[0].startsWith('Electrical power: 0.5 kW')
  && lines[1] === 'Coefficient of performance: 4.36', `tooltip lines: ${lines}`);
lines = c.tooltip([{ parsed: { x: T0 + 3 * STEP } }]);
assert(lines.length === 1 && lines[0].startsWith('Electrical power'), 'no COP line when COP is null');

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

console.log('panel_heat_pump_power harness: ok');
