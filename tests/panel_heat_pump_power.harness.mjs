/**
 * Heat-pump power plot: delivered heat, time-varying max heating and cooling,
 * electrical power and COP from the per-step forecast fields (PR #736), with
 * the old capacity corridor kept when those fields are missing.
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
assert(Math.abs(cool.delivered[0].y - 2.2306) < 1e-9, 'delivered heat in kW');
assert(Math.abs(cool.electrical[0].y - 2230.6 / 4.361 / 1000) < 1e-9, 'electrical power in kW');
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
const price = [{ x: T0, y: 1.5 }];

let c = fakeChart();
charts.buildPowerChart(c, [], [], [], price, coolRoom, T0, { forecastOnly: true });
for (const label of ['Delivered heat', 'Max heating', 'Max cooling', 'Electrical power']) {
  assert(labels(c).includes(label), `cooling room shows ${label}`);
}
assert(!labels(c).includes('Planned Power'), 'planned label replaced by delivered heat');
assert(!labels(c).includes('Heating Capacity'), 'no static capacity corridor with the trace');
const yMaxCool = c.rendered.limits.yMax;
assert(yMaxCool < 4.0, `axis follows the trace, not the 4.5 kW rating (yMax ${yMaxCool})`);
assert(c.rendered.limits.yMin < -1.4, 'axis reaches max cooling');
const maxCoolDs = c.rendered.datasets.find((d) => d.label === 'Max cooling');
assert(maxCoolDs.tooltipMagnitude === true, 'max cooling tooltip shows a magnitude');
const lines = c.tooltip([{ parsed: { x: T0 } }]);
assert(lines.length === 1 && lines[0] === 'Coefficient of performance: 4.36', `COP tooltip line: ${lines}`);
assert(c.tooltip([{ parsed: { x: T0 + 3 * STEP } }]).length === 0, 'no COP line when COP is null');

c = fakeChart();
charts.buildPowerChart(c, [], [], [], price, heatOnlyRoom, T0, { forecastOnly: true });
assert(labels(c).includes('Max heating') && !labels(c).includes('Max cooling'), 'heat-only room has no max cooling');
assert(c.rendered.limits.yMin < 0.01, 'heat-only axis still includes zero');

c = fakeChart();
charts.buildPowerChart(c, [], [{ x: T0, y: 700 }], [], price, heaterRoom, T0, { forecastOnly: true });
assert(labels(c).includes('Planned Power'), 'fallback keeps Planned Power');
assert(labels(c).includes('Heating Capacity'), 'fallback keeps the capacity corridor');
assert(!labels(c).includes('Max heating') && !labels(c).includes('Electrical power'), 'fallback adds no trace series');
assert(c.tooltip === null, 'fallback has no COP tooltip');

// ---- updatePowerChartBounds: fallback chart gains the trace on refresh ------
c = fakeChart();
charts.buildPowerChart(c, [{ x: T0 - STEP, y: 600 }], [{ x: T0, y: 700 }], [], price, heaterRoom, T0 - 12 * STEP);
c._chart = {
  data: { datasets: c.rendered.datasets },
  options: { scales: { y: {} } },
  update() { this.updated = true; },
};
charts.updatePowerChartBounds(c, coolRoom, T0 - 12 * STEP);
const after = c._chart.data.datasets.map((d) => d.label);
assert(after.includes('Delivered heat') && !after.includes('Planned Power'), 'refresh renames planned to delivered');
assert(after.includes('Max heating') && after.includes('Max cooling'), 'refresh adds the trace bounds');
assert(!after.includes('Heating Capacity'), 'refresh drops the static corridor');
assert(c._chart.options.scales.y.max < 4.0, 'refresh rescales to the trace');
assert(typeof c.tooltip === 'function', 'refresh sets the COP tooltip');

charts.updatePowerChartBounds(c, heaterRoom, T0 - 12 * STEP);
const back = c._chart.data.datasets.map((d) => d.label);
assert(back.includes('Planned Power') && back.includes('Heating Capacity'), 'refresh falls back cleanly');
assert(!back.includes('Max heating') && !back.includes('Electrical power'), 'fallback refresh removes trace series');
const planned = c._chart.data.datasets.find((d) => d.label === 'Planned Power');
assert(planned.data.length === 5 && planned.data[0].y === 0.7, 'fallback refresh reloads heating_power');

console.log('panel_heat_pump_power harness: ok');
