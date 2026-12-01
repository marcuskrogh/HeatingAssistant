import { makeDataset } from '../components/time-series-chart.js?v=159';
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
    datasets.push(
      makeDataset('Constraint Upper', combinedUpper, 'transparent', {
        borderWidth: 0, pointRadius: 0, stepped: 'before', spanGaps: false,
        fill: { target: 'end', above: 'transparent', below: 'rgba(229,115,115,0.12)' },
      })
    );
  }
  if (combinedLower.length > 0) {
    datasets.push(
      makeDataset('Constraint Lower', combinedLower, 'transparent', {
        borderWidth: 0, pointRadius: 0, stepped: 'before', spanGaps: false,
        fill: { target: 'start', above: 'rgba(229,115,115,0.12)', below: 'transparent' },
      })
    );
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

/** Plot labels for the heat-pump power trace published on each forecast step. */
const DELIVERED_LABEL = 'Delivered heat';
const PLANNED_LABEL = 'Planned Power';
const MAX_HEATING_LABEL = 'Max heating';
const MAX_COOLING_LABEL = 'Max cooling';
const ELECTRICAL_LABEL = 'Electrical power';
const COP_LABEL = 'Coefficient of performance';

/** Datasets rebuilt from the room forecast on every refresh (bounds and extras). */
const POWER_OVERLAY_LABELS = new Set([
  'Heating Capacity',
  'Cooling Capacity',
  MAX_HEATING_LABEL,
  MAX_COOLING_LABEL,
  ELECTRICAL_LABEL,
]);

/** Shade for power the source cannot deliver (above max heating, below max cooling). */
const INFEASIBLE_FILL = 'rgba(229,115,115,0.12)';

/**
 * Heat-pump power trace from the per-step forecast fields, in kW.
 *
 * Returns ``null`` when no step carries ``max_heating_power_W`` (an older
 * backend or an electric-heater room); callers then keep the capacity corridor.
 * Max cooling is negated so it plots below zero, and is dropped when no step
 * can cool.  ``cop`` maps a step time [ms] to its coefficient of performance.
 */
export function heatPumpTrace(roomForecast) {
  const delivered = [];
  const maxHeating = [];
  const maxCooling = [];
  const electrical = [];
  const cop = new Map();
  for (const entry of (roomForecast?.forecast ?? [])) {
    const t = new Date(entry.time).getTime();
    const q = entry.delivered_thermal_power_W ?? entry.heating_power;
    if (q != null) delivered.push({ x: t, y: wattsToKw(q) });
    if (entry.max_heating_power_W != null) {
      maxHeating.push({ x: t, y: wattsToKw(entry.max_heating_power_W) });
    }
    if (entry.max_cooling_power_W != null) {
      maxCooling.push({ x: t, y: -wattsToKw(entry.max_cooling_power_W) });
    }
    if (entry.electrical_power_W != null) {
      electrical.push({ x: t, y: wattsToKw(entry.electrical_power_W) });
    }
    if (entry.cop != null) cop.set(t, entry.cop);
  }
  if (maxHeating.length === 0) return null;
  const canCool = maxCooling.some((p) => p.y < 0);
  return {
    delivered,
    maxHeating,
    maxCooling: canCool ? maxCooling : [],
    electrical,
    cop,
  };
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

/** Tooltip lines with the coefficient of performance at the hovered forecast step. */
function copTooltipLines(trace) {
  if (!trace || trace.cop.size === 0) return null;
  return (items) => {
    for (const item of items || []) {
      const value = trace.cop.get(item?.parsed?.x);
      if (value != null) return [`${COP_LABEL}: ${Number(value).toFixed(2)}`];
    }
    return [];
  };
}

/**
 * Build time-series points for the dynamic capacity corridor (fallback when the
 * forecast has no heat-pump power trace).
 *
 * Returns two arrays of {x, y} points:
 *   heating — per-step COP-limited rated heating capacity (no power_scale)
 *   cooling — per-step rated cooling capacity, negated to a negative y value
 *
 * The historical window (from `windowStart` to the first forecast entry) is held
 * flat at the current-snapshot capacity; the forecast window uses per-step values
 * computed from the outdoor-temperature forecast so the corridor visibly moves
 * with outdoor temperature.
 */
function buildCapacityPoints(roomForecast, windowStart, forecastOnly = false) {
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
 * Heating-side Y-axis anchor for the power chart [kW] (fallback path).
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

/** Y limits [kW] for the power axis from the plotted series and the capacity bounds. */
function powerYLimits(powerSeries, roomForecast, trace) {
  if (trace) {
    // Heat-pump rooms: the axis follows the time-varying limits, not a static rating.
    return computeYLimits(
      [...powerSeries, trace.maxHeating, trace.maxCooling, trace.electrical],
      [0],
    );
  }
  const maxPower = resolveHeatingPlotMaxKw(roomForecast);
  const maxCoolingPower = wattsToKw(roomForecast?.max_cooling_power ?? null);
  const minPower = maxCoolingPower !== null ? -maxCoolingPower : 0;
  return computeYLimits(powerSeries, [maxPower, minPower, 0]);
}

/**
 * Bound and extra power datasets rebuilt from each forecast.
 *
 * Heat-pump trace present: visible max heating (and max cooling when the source
 * can cool) edges with the infeasible side shaded, plus electrical power.
 * Otherwise: the invisible capacity corridor whose fill extends to the axis edge.
 */
function powerOverlayDatasets(roomForecast, trace, windowStart, forecastOnly) {
  const datasets = [];
  if (trace) {
    datasets.push(makeDataset(MAX_HEATING_LABEL, trace.maxHeating, '#e57373', {
      borderWidth: 1, stepped: 'before',
      fill: 'end', backgroundColor: INFEASIBLE_FILL, order: 10,
    }));
    if (trace.maxCooling.length > 0) {
      datasets.push(makeDataset(MAX_COOLING_LABEL, trace.maxCooling, '#64b5f6', {
        borderWidth: 1, stepped: 'before',
        fill: 'start', backgroundColor: INFEASIBLE_FILL, order: 10,
        tooltipMagnitude: true,
      }));
    }
    if (trace.electrical.length > 0) {
      datasets.push(makeDataset(ELECTRICAL_LABEL, trace.electrical, '#ba68c8', {
        dashed: !forecastOnly, borderWidth: 1.5, stepped: 'before',
      }));
    }
    return datasets;
  }

  const { heating: heatingCapPts, cooling: coolingCapPts } = buildCapacityPoints(
    roomForecast, windowStart, forecastOnly,
  );
  if (heatingCapPts.length > 0) {
    datasets.push(makeDataset('Heating Capacity', heatingCapPts, 'transparent', {
      fill: 'end',
      backgroundColor: INFEASIBLE_FILL,
      borderWidth: 0,
      pointRadius: 0,
      tension: 0,
      stepped: 'before',
      order: 10,
    }));
  }
  // Only shade the cooling bound when the room has cooling capacity.
  if (coolingCapPts.length > 0) {
    datasets.push(makeDataset('Cooling Capacity', coolingCapPts, 'transparent', {
      fill: 'start',
      backgroundColor: INFEASIBLE_FILL,
      borderWidth: 0,
      pointRadius: 0,
      tension: 0,
      stepped: 'before',
      order: 10,
    }));
  }
  return datasets;
}

/** Refresh the power-chart series, Y limits and bounds after a forecast update. */
export function updatePowerChartBounds(chart, roomForecast, windowStart) {
  if (!chart._chart || !roomForecast) return;

  const trace = heatPumpTrace(roomForecast);
  const ds = chart._chart.data.datasets;

  // The planned series is renamed when the trace appears or disappears.
  const plannedIdx = ds.findIndex((d) => d.label === PLANNED_LABEL || d.label === DELIVERED_LABEL);
  if (plannedIdx >= 0) {
    ds[plannedIdx].label = trace ? DELIVERED_LABEL : PLANNED_LABEL;
    ds[plannedIdx].data = trace ? trace.delivered : wattsToKwPoints(
      (roomForecast.forecast ?? [])
        .filter((e) => e.heating_power != null)
        .map((e) => ({ x: new Date(e.time).getTime(), y: Number(e.heating_power) })),
    );
  }

  const measuredIdx = ds.findIndex((d) => d.label === 'Measured Power');
  const powerSeries = [
    measuredIdx >= 0 ? ds[measuredIdx].data : [],
    plannedIdx >= 0 ? ds[plannedIdx].data : [],
  ];
  const { yMin, yMax } = powerYLimits(powerSeries, roomForecast, trace);

  if (chart._chart.options?.scales?.y) {
    chart._chart.options.scales.y.min = yMin;
    chart._chart.options.scales.y.max = yMax;
  }

  const historyStart = windowStart ?? chart._historyWindowStart ?? (Date.now() - 12 * 3600 * 1000);
  for (let i = ds.length - 1; i >= 0; i -= 1) {
    if (POWER_OVERLAY_LABELS.has(ds[i].label)) ds.splice(i, 1);
  }
  ds.push(...powerOverlayDatasets(roomForecast, trace, historyStart, chart._powerForecastOnly === true));
  if (chart.setTooltipAfterBody) chart.setTooltipAfterBody(copTooltipLines(trace));

  chart._chart.update('none');
}

export function buildPowerChart(
  chart, powerHistory, powerForecast, priceHistory, priceForecast, roomForecast, windowStart,
  options = {},
) {
  const forecastOnly = options.forecastOnly === true;
  const trace = heatPumpTrace(roomForecast);
  const plannedLabel = trace ? DELIVERED_LABEL : PLANNED_LABEL;

  const powerHistoryKw = wattsToKwPoints(powerHistory);
  const powerForecastKw = trace ? trace.delivered : wattsToKwPoints(powerForecast);
  const allPower = forecastOnly ? [powerForecastKw] : [powerHistoryKw, powerForecastKw];
  const { yMin, yMax } = powerYLimits(allPower, roomForecast, trace);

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
    makeDataset(plannedLabel, powerForecastKw, '#ffb74d', {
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

  const historyStart = windowStart ?? (Date.now() - 12 * 3600 * 1000);
  chart._historyWindowStart = historyStart;
  chart._powerForecastOnly = forecastOnly;
  datasets.push(...powerOverlayDatasets(roomForecast, trace, historyStart, forecastOnly));
  if (chart.setTooltipAfterBody) chart.setTooltipAfterBody(copTooltipLines(trace));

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
