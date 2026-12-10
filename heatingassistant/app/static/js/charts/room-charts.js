import { makeDataset } from '../components/time-series-chart.js?v=160';
import { wattsToKw, wattsToKwPoints } from '../utils.js?v=124';

export function extendDatasetToNow(pts, value, now = Date.now()) {
  if (value === null || value === undefined) return;
  if (pts.length === 0 || pts[pts.length - 1].x < now) {
    pts.push({ x: now, y: value });
  } else {
    pts[pts.length - 1] = { x: now, y: value };
  }
}

export function computeYLimits(allDataPoints, bounds, marginFraction = 0.05) {
  let minVal = Infinity;
  let maxVal = -Infinity;

  for (const points of allDataPoints) {
    for (const p of points) {
      if (p && p.y != null) {
        if (p.y < minVal) minVal = p.y;
        if (p.y > maxVal) maxVal = p.y;
      }
    }
  }

  for (const b of bounds) {
    if (b != null) {
      if (b < minVal) minVal = b;
      if (b > maxVal) maxVal = b;
    }
  }

  if (!isFinite(minVal) || !isFinite(maxVal)) return { yMin: undefined, yMax: undefined };

  const range = maxVal - minVal || 1;
  const margin = range * marginFraction;
  return {
    yMin: minVal - margin,
    yMax: maxVal + margin,
  };
}

export function buildTemperatureChart(
  chart,
  filteredHistory, measuredHistory,
  setpointHistory, setpointForecast,
  forecastNonlinear, forecastLinearised,
  constraintUpperHistory, constraintUpperForecast,
  constraintLowerHistory, constraintLowerForecast,
  sensorSpan,
  options = {},
) {
  const forecastOnly = options.forecastOnly === true;
  const combinedSetpoint = forecastOnly
    ? setpointForecast
    : [...setpointHistory, ...setpointForecast];
  const combinedUpper = forecastOnly
    ? constraintUpperForecast
    : [...constraintUpperHistory, ...constraintUpperForecast];
  const combinedLower = forecastOnly
    ? constraintLowerForecast
    : [...constraintLowerHistory, ...constraintLowerForecast];

  const spanPts = sensorSpan ? [sensorSpan.min, sensorSpan.max] : [];
  const allData = forecastOnly
    ? [combinedSetpoint, forecastNonlinear, forecastLinearised, combinedUpper, combinedLower]
    : [
      filteredHistory, measuredHistory,
      combinedSetpoint, forecastNonlinear, forecastLinearised,
      combinedUpper, combinedLower,
      ...spanPts,
    ];
  const { yMin, yMax } = computeYLimits(allData, []);

  const datasets = [];
  if (!forecastOnly) {
    datasets.push(
      makeDataset('Filtered', filteredHistory, '#4fc3f7', { borderWidth: 2 }),
      makeDataset('Measured', measuredHistory, '#e57373', {
        borderWidth: 0, pointRadius: 3, pointHoverRadius: 5,
        pointBackgroundColor: '#e57373', pointBorderColor: '#e57373',
        showLine: false,
      }),
    );
  }
  datasets.push(
    makeDataset('Forecast', forecastNonlinear, '#4fc3f7', {
      dashed: !forecastOnly, borderWidth: 2,
    }),
  );

  if (forecastLinearised.length > 0) {
    datasets.push(
      makeDataset('Linearised', forecastLinearised, '#ab47bc', {
        dashed: !forecastOnly, borderWidth: 1.5,
      }),
    );
  }

  if (combinedSetpoint.length > 0) {
    datasets.push(
      makeDataset('Setpoint', combinedSetpoint, '#e57373', {
        dashed: !forecastOnly, borderWidth: 1, pointRadius: 0, stepped: 'before', spanGaps: false,
      }),
    );
  }

  // Shade outside the comfort corridor without drawing visible boundary lines.
  // In Chart.js 4, fill.above/below refer to whether the DATASET is above/below
  // the TARGET — not the direction of the fill area. The upper constraint is
  // always below 'end' (chart top), so 'below' color applies; the lower
  // constraint is always above 'start' (chart bottom), so 'above' color applies.
  // spanGaps: false ensures that null points (off/disabled periods) create breaks
  // in the line and fill rather than bridging across them.
  if (combinedUpper.length > 0) {
    const upper = makeDataset('Constraint Upper', combinedUpper, 'transparent', {
      borderWidth: 0, pointRadius: 0, stepped: 'before', spanGaps: false,
      fill: { target: 'end', above: 'transparent', below: 'rgba(229,115,115,0.12)' },
    });
    // makeDataset treats a width of 0 as missing (`|| 1.5`); the band is shade only.
    upper.borderWidth = 0;
    upper.borderDash = [];
    datasets.push(upper);
  }
  if (combinedLower.length > 0) {
    const lower = makeDataset('Constraint Lower', combinedLower, 'transparent', {
      borderWidth: 0, pointRadius: 0, stepped: 'before', spanGaps: false,
      fill: { target: 'start', above: 'rgba(229,115,115,0.12)', below: 'transparent' },
    });
    lower.borderWidth = 0;
    lower.borderDash = [];
    datasets.push(lower);
  }

  if (sensorSpan && sensorSpan.min.length > 0 && sensorSpan.max.length > 0) {
    datasets.push(
      makeDataset('Sensor Min', sensorSpan.min, 'transparent', {
        borderWidth: 0, pointRadius: 0, tension: 0, order: 9,
      }),
      makeDataset('Sensor Range', sensorSpan.max, 'transparent', {
        borderWidth: 0,
        pointRadius: 0,
        tension: 0,
        fill: '-1',
        backgroundColor: 'rgba(79, 195, 247, 0.18)',
        order: 9,
      })
    );
  }

  chart.render(datasets, { yMin, yMax });
}

/**
 * Heat-pump power trace from the per-step forecast fields (kW).
 *
 * Returns ``null`` when no step carries ``max_heating_power_W`` (an older
 * backend or an electric-heater room); callers then keep the rated-capacity
 * corridor.  Max cooling is negated so it plots below zero and is dropped when
 * no step can cool.  ``cop`` and ``electricalKw`` map a step time [ms] to the
 * coefficient of performance and the electrical power [kW] shown in the tooltip.
 */
export function heatPumpTrace(roomForecast) {
  const maxHeating = [];
  const maxCooling = [];
  const electricalKw = new Map();
  const cop = new Map();
  for (const entry of (roomForecast?.forecast ?? [])) {
    const t = new Date(entry.time).getTime();
    if (entry.max_heating_power_W != null) {
      maxHeating.push({ x: t, y: wattsToKw(entry.max_heating_power_W) });
    }
    if (entry.max_cooling_power_W != null) {
      maxCooling.push({ x: t, y: -wattsToKw(entry.max_cooling_power_W) });
    }
    if (entry.electrical_power_W != null) electricalKw.set(t, wattsToKw(entry.electrical_power_W));
    if (entry.cop != null) cop.set(t, entry.cop);
  }
  if (maxHeating.length === 0) return null;
  const canCool = maxCooling.some((p) => p.y < 0);
  return { maxHeating, maxCooling: canCool ? maxCooling : [], electricalKw, cop };
}

/**
 * Power-gauge limits [W] for a room.  A heat-pump room uses the first forecast
 * step's maximum heating and cooling power; other rooms keep the rated capacity.
 * Returns ``null`` for a bound that is not known.
 */
export function powerGaugeBounds(roomForecast) {
  const step = (roomForecast?.forecast ?? []).find((e) => e.max_heating_power_W != null);
  if (step) {
    return {
      max: step.max_heating_power_W,
      min: -(step.max_cooling_power_W ?? 0),
    };
  }
  const cool = roomForecast?.max_cooling_power ?? roomForecast?.current_max_cooling_power;
  return {
    max: roomForecast?.current_rated_max_power ?? roomForecast?.max_power ?? null,
    min: cool != null ? -cool : null,
  };
}

/**
 * Reachable bounds over the history window [kW], from ``power_bounds_history``.
 *
 * Heating is the upper bound; cooling is negated so it plots below zero.  Only
 * rows before ``firstForecastMs`` are kept so the history joins the forecast at
 * NOW.  Returns ``null`` when the array is missing or holds no usable row; the
 * caller then keeps the flat history.
 */
export function historyBounds(roomForecast, firstForecastMs = Infinity) {
  const rows = roomForecast?.power_bounds_history;
  if (!Array.isArray(rows) || rows.length === 0) return null;
  const heating = [];
  const cooling = [];
  const sheetHeating = [];
  const sheetCooling = [];
  for (const row of rows) {
    const t = new Date(row?.time).getTime();
    if (!Number.isFinite(t) || t >= firstForecastMs || row.max_heating_power_W == null) continue;
    heating.push({ x: t, y: wattsToKw(row.max_heating_power_W) });
    cooling.push({ x: t, y: -wattsToKw(row.max_cooling_power_W ?? 0) });
    if (row.datasheet_max_heating_power_W != null) {
      sheetHeating.push({ x: t, y: wattsToKw(row.datasheet_max_heating_power_W) });
    }
    if (row.datasheet_max_cooling_power_W != null) {
      sheetCooling.push({ x: t, y: -wattsToKw(row.datasheet_max_cooling_power_W) });
    }
  }
  if (heating.length === 0) return null;
  const byTime = (a, b) => a.x - b.x;
  return {
    heating: heating.sort(byTime),
    cooling: cooling.some((p) => p.y < 0) ? cooling.sort(byTime) : [],
    sheetHeating: sheetHeating.sort(byTime),
    sheetCooling: sheetCooling.sort(byTime),
  };
}

/** First forecast step time [ms] of a heat-pump trace. */
function traceStartMs(trace) {
  return trace?.maxHeating?.[0]?.x ?? Infinity;
}

/**
 * Value of a ``stepped: 'before'`` series at time ``t``: the first point at or
 * after ``t``, as Chart.js draws it.
 */
function stepValueAt(points, t) {
  if (!points || points.length === 0 || t == null) return null;
  const hit = points.find((p) => p.x >= t);
  return hit ? hit.y : null;
}

/**
 * Datasheet bound values [kW] over history and forecast, only where the
 * optional ``datasheet_max_*_power_W`` fields exist.  Used for the tooltip and
 * the axis.  Empty arrays otherwise.  Not drawn.
 */
function datasheetPoints(roomForecast, history, forecastOnly) {
  const heating = forecastOnly ? [] : [...(history?.sheetHeating ?? [])];
  const cooling = forecastOnly ? [] : [...(history?.sheetCooling ?? [])];
  for (const entry of (roomForecast?.forecast ?? [])) {
    const t = new Date(entry.time).getTime();
    if (entry.datasheet_max_heating_power_W != null) {
      heating.push({ x: t, y: wattsToKw(entry.datasheet_max_heating_power_W) });
    }
    if (entry.datasheet_max_cooling_power_W != null) {
      cooling.push({ x: t, y: -wattsToKw(entry.datasheet_max_cooling_power_W) });
    }
  }
  return { heating, cooling: cooling.some((p) => p.y < 0) ? cooling : [] };
}

/**
 * Extra tooltip lines at the hovered time: electrical power and coefficient of
 * performance at forecast steps, and the reachable (and datasheet, when known)
 * bounds, labelled as thermal power.
 */
function heatPumpTooltipLines(trace, bounds = null, sheet = null) {
  if (!trace) return null;
  const fmt = (kw) => `${kw.toFixed(1)} kW`;
  return (items) => {
    for (const item of items || []) {
      const t = item?.parsed?.x;
      const lines = [];
      const kw = trace.electricalKw.get(t);
      if (kw != null) lines.push(`Electrical power: ${fmt(kw)}`);
      const cop = trace.cop.get(t);
      if (cop != null) lines.push(`Coefficient of performance: ${Number(cop).toFixed(2)}`);
      const heat = stepValueAt(bounds?.heating, t);
      if (heat != null) lines.push(`Max heating (thermal): ${fmt(heat)}`);
      const coolKw = stepValueAt(bounds?.cooling, t);
      if (coolKw != null) lines.push(`Max cooling (thermal): ${fmt(coolKw)}`);
      const sheetHeat = stepValueAt(sheet?.heating, t);
      if (sheetHeat != null) lines.push(`Datasheet max heating (thermal): ${fmt(sheetHeat)}`);
      const sheetCool = stepValueAt(sheet?.cooling, t);
      if (sheetCool != null) lines.push(`Datasheet max cooling (thermal): ${fmt(sheetCool)}`);
      if (lines.length > 0) return lines;
    }
    return [];
  };
}

/**
 * Build time-series points for the dynamic capacity corridor.
 *
 * Returns two arrays of {x, y} points:
 *   heating — per-step heating capacity at that step's outdoor temperature
 *   cooling — per-step rated cooling capacity, negated to a negative y value
 *
 * With a heat-pump trace the per-step values are the published max heating and
 * max cooling power.  The history window then follows ``power_bounds_history``
 * (the reachable bounds at each stored outdoor sample) and joins the forecast at
 * NOW; without that array it holds the first forecast step flat.
 *
 * Without a trace (older backend or electric heater) the historical window is
 * held flat at the current-snapshot capacity; the forecast window uses per-step
 * values computed from the outdoor-temperature forecast.
 */
function buildCapacityPoints(roomForecast, windowStart, forecastOnly = false, trace = null, history = null) {
  if (trace) {
    const heating = [...trace.maxHeating];
    const cooling = [...trace.maxCooling];
    if (forecastOnly) return { heating, cooling };
    if (history) {
      // Stepped 'before' draws each point's value over the interval that ends at
      // it, so the window start takes the oldest history value.
      const past = (pts) => (pts.length > 0 && pts[0].x > windowStart
        ? [{ x: windowStart, y: pts[0].y }, ...pts]
        : pts);
      const histCooling = history.cooling.length > 0 || cooling.length === 0
        ? history.cooling
        : history.heating.map((p) => ({ x: p.x, y: 0 }));
      return {
        heating: [...past(history.heating), ...heating],
        cooling: histCooling.length > 0 || cooling.length > 0 ? [...past(histCooling), ...cooling] : [],
      };
    }
    // No history array: hold the first step's limits flat, as the rated value was before.
    heating.unshift({ x: windowStart, y: heating[0].y });
    if (cooling.length > 0) cooling.unshift({ x: windowStart, y: cooling[0].y });
    return { heating, cooling };
  }

  const currentHeat = (
    roomForecast?.current_rated_max_power
    ?? roomForecast?.current_max_power
    ?? roomForecast?.max_power
    ?? null
  );
  const currentCool = (
    roomForecast?.max_cooling_power
    ?? roomForecast?.current_max_cooling_power
    ?? null
  );

  const heating = [];
  const cooling = [];

  if (!forecastOnly) {
    if (currentHeat != null) heating.push({ x: windowStart, y: wattsToKw(currentHeat) });
    if (currentCool != null) cooling.push({ x: windowStart, y: -wattsToKw(currentCool) });
  }

  for (const entry of (roomForecast?.forecast ?? [])) {
    const t = new Date(entry.time).getTime();
    if (entry.heating_capacity != null) heating.push({ x: t, y: wattsToKw(entry.heating_capacity) });
    if (entry.cooling_capacity != null) cooling.push({ x: t, y: -wattsToKw(entry.cooling_capacity) });
  }

  return { heating, cooling };
}

/**
 * Heating-side Y-axis anchor for the power chart [kW].
 *
 * Prefer the COP-limited rated capacity at the present outdoor temperature
 * (``current_rated_max_power``) so full command fills the scale.  Raw
 * ``max_power`` is the configured datasheet maximum at the rated COP point
 * and can be much higher than what a heat pump can deliver in cold weather,
 * which makes traces look capped around half the axis even at u = 1.
 */
function resolveHeatingPlotMaxKw(roomForecast) {
  return wattsToKw(
    roomForecast?.current_rated_max_power
    ?? roomForecast?.max_power
    ?? null,
  );
}

/** Power-axis padding when the reachable bounds over history are known. */
const TIGHT_POWER_MARGIN = 0.02;
/**
 * Largest stretch of the axis for a datasheet bound, as a fraction of the
 * reachable span.  A datasheet value further out is left off the axis rather
 * than squash the data.  The value is not drawn; it stays in the tooltip.
 */
const DATASHEET_AXIS_STRETCH = 0.15;

const BOUND_SHADE = 'rgba(229,115,115,0.12)';

/** Smallest and largest y over several point arrays, or ``null`` when there is none. */
function yExtent(series) {
  let lo = Infinity;
  let hi = -Infinity;
  for (const pts of series) {
    for (const p of pts ?? []) {
      if (p?.y == null) continue;
      if (p.y < lo) lo = p.y;
      if (p.y > hi) hi = p.y;
    }
  }
  return Number.isFinite(lo) ? { lo, hi } : null;
}

/**
 * Y limits [kW] for the power axis.
 *
 * A heat pump with ``power_bounds_history`` fits the reachable bounds over
 * history and forecast with a small margin; a datasheet value may stretch the
 * axis by at most ``DATASHEET_AXIS_STRETCH`` of the reachable span.  A heat pump
 * without the array keeps the forecast limits with the default margin; other
 * rooms keep the rated bounds.
 */
function powerYLimits(powerSeries, roomForecast, trace, capacity = null, sheet = null) {
  if (trace && capacity?.tight) {
    const reach = yExtent([capacity.heating, capacity.cooling, [{ y: 0 }], ...powerSeries]);
    const span = reach.hi - reach.lo || 1;
    const extra = yExtent([sheet?.heating, sheet?.cooling]);
    const cap = DATASHEET_AXIS_STRETCH * span;
    // A datasheet value within the stretch is fitted; one further out is left
    // off the axis (its value stays in the tooltip) so the axis stays tight.
    const hi = extra && extra.hi <= reach.hi + cap ? Math.max(reach.hi, extra.hi) : reach.hi;
    const lo = extra && extra.lo >= reach.lo - cap ? Math.min(reach.lo, extra.lo) : reach.lo;
    return computeYLimits([], [hi, lo], TIGHT_POWER_MARGIN);
  }
  if (trace) {
    const maxHeat = Math.max(...trace.maxHeating.map((p) => p.y));
    const minCool = trace.maxCooling.length > 0
      ? Math.min(...trace.maxCooling.map((p) => p.y))
      : 0;
    return computeYLimits(powerSeries, [maxHeat, minCool, 0]);
  }
  const maxPower = resolveHeatingPlotMaxKw(roomForecast);
  const maxCoolingPower = wattsToKw(roomForecast?.max_cooling_power ?? null);
  const minPower = maxCoolingPower !== null ? -maxCoolingPower : 0;
  return computeYLimits(powerSeries, [maxPower, minPower, 0]);
}

/**
 * Bound dataset: light shade from the bound to the axis edge (the infeasible
 * region), with no stroke.  Hidden from the legend and tooltip.
 *
 * ``makeDataset`` treats a width of 0 as missing (``|| 1.5``), so the width is
 * set again after the dataset is built.
 */
function capacityDataset(label, points, fill) {
  const dataset = makeDataset(label, points, 'transparent', {
    fill,
    backgroundColor: BOUND_SHADE,
    borderWidth: 0,
    pointRadius: 0,
    pointHoverRadius: 0,
    tension: 0,
    stepped: 'before',
    order: 10,
  });
  dataset.borderWidth = 0;
  dataset.borderDash = [];
  return dataset;
}

/** Drop a limit line series if an earlier render added one. */
function dropLimitLines(ds) {
  for (let i = ds.length - 1; i >= 0; i -= 1) {
    if (ds[i].label === 'Datasheet Max Heating' || ds[i].label === 'Datasheet Max Cooling') {
      ds.splice(i, 1);
    }
  }
}

/**
 * Everything the power chart draws for the bounds: the reachable bound points,
 * whether the axis is fitted tightly, the datasheet values (tooltip and axis
 * only), and the tooltip.
 */
function powerBounds(roomForecast, windowStart, forecastOnly) {
  const trace = heatPumpTrace(roomForecast);
  const history = trace && !forecastOnly ? historyBounds(roomForecast, traceStartMs(trace)) : null;
  const capacity = buildCapacityPoints(roomForecast, windowStart, forecastOnly, trace, history);
  capacity.tight = history != null;
  const sheet = trace
    ? datasheetPoints(roomForecast, history, forecastOnly)
    : { heating: [], cooling: [] };
  return { trace, capacity, sheet, tooltip: heatPumpTooltipLines(trace, capacity, sheet) };
}

/** Set a dataset's points by label, add it when missing, or empty it when there are none. */
function upsertDataset(ds, label, points, make) {
  const idx = ds.findIndex((d) => d.label === label);
  if (idx >= 0) ds[idx].data = points;
  else if (points.length > 0) ds.push(make(label, points));
}

/** Refresh the power-chart Y limits and dynamic capacity corridor after a forecast update. */
export function updatePowerChartBounds(chart, roomForecast, windowStart) {
  if (!chart._chart || !roomForecast) return;

  const historyStart = windowStart ?? chart._historyWindowStart ?? (Date.now() - 12 * 3600 * 1000);
  const {
    trace, capacity, sheet, tooltip,
  } = powerBounds(roomForecast, historyStart, false);

  const ds = chart._chart.data.datasets;
  const measuredIdx = ds.findIndex((d) => d.label === 'Measured Power');
  const plannedIdx = ds.findIndex((d) => d.label === 'Planned Power');
  const powerSeries = [
    measuredIdx >= 0 ? ds[measuredIdx].data : [],
    plannedIdx >= 0 ? ds[plannedIdx].data : [],
  ];
  const { yMin, yMax } = powerYLimits(powerSeries, roomForecast, trace, capacity, sheet);

  if (chart._chart.options?.scales?.y) {
    chart._chart.options.scales.y.min = yMin;
    chart._chart.options.scales.y.max = yMax;
  }

  upsertDataset(ds, 'Heating Capacity', capacity.heating, (l, p) => capacityDataset(l, p, 'end'));
  upsertDataset(ds, 'Cooling Capacity', capacity.cooling, (l, p) => capacityDataset(l, p, 'start'));
  dropLimitLines(ds);

  if (chart.setTooltipAfterBody) chart.setTooltipAfterBody(tooltip);

  chart._chart.update('none');
}

export function buildPowerChart(
  chart, powerHistory, powerForecast, priceHistory, priceForecast, roomForecast, windowStart,
  options = {},
) {
  const forecastOnly = options.forecastOnly === true;
  const historyStart = windowStart ?? (Date.now() - 12 * 3600 * 1000);
  chart._historyWindowStart = historyStart;
  const {
    trace, capacity, sheet, tooltip,
  } = powerBounds(roomForecast, historyStart, forecastOnly);

  const powerHistoryKw = wattsToKwPoints(powerHistory);
  const powerForecastKw = wattsToKwPoints(powerForecast);
  const allPower = forecastOnly ? [powerForecastKw] : [powerHistoryKw, powerForecastKw];
  const { yMin, yMax } = powerYLimits(allPower, roomForecast, trace, capacity, sheet);

  const allPrice = forecastOnly ? priceForecast : [...priceHistory, ...priceForecast];
  const { yMin: priceMin, yMax: priceMax } = computeYLimits([allPrice], [0]);

  const datasets = [];
  if (!forecastOnly) {
    datasets.push(
      makeDataset('Measured Power', powerHistoryKw, '#ffb74d', {
        borderWidth: 2, stepped: 'before',
        fill: true, backgroundColor: 'rgba(255,183,77,0.08)',
      }),
    );
  }
  datasets.push(
    makeDataset('Planned Power', powerForecastKw, '#ffb74d', {
      dashed: !forecastOnly, borderWidth: 2, stepped: 'before',
      ...(forecastOnly ? { fill: true, backgroundColor: 'rgba(255,183,77,0.08)' } : {}),
    }),
  );
  if (!forecastOnly) {
    datasets.push(
      makeDataset('Price', priceHistory, '#81c784', {
        borderWidth: 2, yAxisID: 'y2', stepped: 'before',
      }),
    );
  }
  datasets.push(
    makeDataset(forecastOnly ? 'Price' : 'Price Forecast', priceForecast, '#81c784', {
      dashed: !forecastOnly, borderWidth: forecastOnly ? 2 : 1.5, yAxisID: 'y2', stepped: 'before',
    }),
  );

  // Dynamic capacity corridor: invisible bounds whose fill extends to the
  // axis edge so infeasible regions are shaded, with no boundary line.  Only
  // shade the cooling bound when the room has cooling capacity.
  if (capacity.heating.length > 0) {
    datasets.push(capacityDataset('Heating Capacity', capacity.heating, 'end'));
  }
  if (capacity.cooling.length > 0) {
    datasets.push(capacityDataset('Cooling Capacity', capacity.cooling, 'start'));
  }
  if (chart.setTooltipAfterBody) chart.setTooltipAfterBody(tooltip);

  chart.render(datasets, { yMin, yMax, y2Min: priceMin, y2Max: priceMax });
}

export function buildDisturbanceChart(
  chart, outdoorHistory, outdoorForecast, solarHistory, solarForecast,
  options = {},
) {
  const forecastOnly = options.forecastOnly === true;
  const allOutdoor = forecastOnly ? outdoorForecast : [...outdoorHistory, ...outdoorForecast];
  const solarHistoryKw = wattsToKwPoints(solarHistory);
  const solarForecastKw = wattsToKwPoints(solarForecast);
  const allSolar = forecastOnly ? solarForecastKw : [...solarHistoryKw, ...solarForecastKw];

  const { yMin: outdoorMin, yMax: outdoorMax } = computeYLimits([allOutdoor], []);
  const { yMin: solarMin, yMax: solarMax } = computeYLimits([allSolar], [0]);

  const datasets = [];
  if (!forecastOnly) {
    datasets.push(
      makeDataset('Outdoor Temperature', outdoorHistory, '#90a4ae', { borderWidth: 2 }),
    );
  }
  datasets.push(
    makeDataset(forecastOnly ? 'Outdoor Temperature' : 'Outdoor Forecast', outdoorForecast, '#90a4ae', {
      dashed: !forecastOnly, borderWidth: 2,
    }),
  );
  if (!forecastOnly) {
    datasets.push(
      makeDataset('Solar Gain', solarHistoryKw, '#ffd54f', {
        borderWidth: 2, yAxisID: 'y2',
        fill: true, backgroundColor: 'rgba(255,213,79,0.08)',
      }),
    );
  }
  datasets.push(
    makeDataset(forecastOnly ? 'Solar Gain' : 'Solar Gain Forecast', solarForecastKw, '#ffd54f', {
      dashed: !forecastOnly, borderWidth: 2, yAxisID: 'y2',
      ...(forecastOnly ? { fill: true, backgroundColor: 'rgba(255,213,79,0.08)' } : {}),
    }),
  );

  chart.render(datasets, { yMin: outdoorMin, yMax: outdoorMax, y2Min: solarMin, y2Max: solarMax });
}
