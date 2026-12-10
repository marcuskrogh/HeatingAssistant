// Mocked forecast payloads for the power-chart screenshots.  No live data.
const STEP = 15 * 60 * 1000;
export const NOW = Math.floor(Date.now() / STEP) * STEP;
export const WINDOW_START = NOW - 12 * 3600 * 1000;

const iso = (t) => new Date(t).toISOString();
const hours = (t) => (t - NOW) / 3600000;
const outdoor = (t) => 1.5 + 3.5 * Math.sin((2 * Math.PI * (hours(t) + 4)) / 24);
const price = (t) => 1.9 + 0.8 * Math.sin((2 * Math.PI * (hours(t) + 2)) / 24);
const maxHeat = (t) => 3100 + 90 * (outdoor(t) - 2);
const maxCool = (t) => 1160 - 30 * (outdoor(t) - 2);
const planned = (t) => Math.max(0, 1500 + 700 * Math.sin((2 * Math.PI * (hours(t) - 3)) / 10));

const range = (from, to) => {
  const out = [];
  for (let t = from; t < to; t += STEP) out.push(t);
  return out;
};
const pastTimes = range(WINDOW_START, NOW);
const futureTimes = range(NOW, NOW + 24 * 3600 * 1000);

export const priceHistory = pastTimes.map((t) => ({ x: t, y: price(t) }));
export const priceForecast = futureTimes.map((t) => ({ x: t, y: price(t) }));

export const livingRoom = {
  label: 'Living Room (heat pump, heat_cool)',
  powerHistory: pastTimes.map((t, i) => ({ x: t, y: Math.max(0, planned(t) + 180 * Math.sin(i * 1.7)) })),
  powerForecast: futureTimes.map((t) => ({ x: t, y: planned(t) })),
  forecast: {
    max_power: 6300,
    current_rated_max_power: maxHeat(NOW),
    max_cooling_power: maxCool(NOW),
    power_bounds_history: pastTimes.map((t) => ({
      time: iso(t), max_heating_power_W: maxHeat(t), max_cooling_power_W: maxCool(t),
    })),
    forecast: futureTimes.map((t) => {
      const cop = 3.6 + 0.08 * (outdoor(t) - 2);
      return {
        time: iso(t),
        outdoor_temp: outdoor(t),
        heating_power: planned(t),
        heating_capacity: maxHeat(t),
        delivered_thermal_power_W: planned(t),
        max_heating_power_W: maxHeat(t),
        max_cooling_power_W: maxCool(t),
        electrical_power_W: planned(t) / cop,
        cop,
      };
    }),
  },
};

// Datasheet fields as the later envelope PR may send them (6.3 kW heating, 3.5 kW cooling).
const sheet = { datasheet_max_heating_power_W: 6300, datasheet_max_cooling_power_W: 3500 };
export const livingRoomDatasheet = {
  ...livingRoom,
  label: 'Living Room with datasheet fields (6.3 kW / 3.5 kW)',
  forecast: {
    ...livingRoom.forecast,
    power_bounds_history: livingRoom.forecast.power_bounds_history.map((r) => ({ ...r, ...sheet })),
    forecast: livingRoom.forecast.forecast.map((e) => ({ ...e, ...sheet })),
  },
};

// Datasheet fields close to the reachable bounds, to show the dashed line itself.
const nearSheet = { datasheet_max_heating_power_W: 3700, datasheet_max_cooling_power_W: 1500 };
export const livingRoomDatasheetNear = {
  ...livingRoom,
  label: 'Living Room with nearby datasheet fields (3.7 kW / 1.5 kW, illustrative)',
  forecast: {
    ...livingRoom.forecast,
    power_bounds_history: livingRoom.forecast.power_bounds_history.map((r) => ({ ...r, ...nearSheet })),
    forecast: livingRoom.forecast.forecast.map((e) => ({ ...e, ...nearSheet })),
  },
};

const officePlanned = (t) => Math.max(0, 700 + 500 * Math.sin((2 * Math.PI * hours(t)) / 8));
export const office = {
  label: 'Office (electric heater, 1.5 kW)',
  powerHistory: pastTimes.map((t) => ({ x: t, y: officePlanned(t) })),
  powerForecast: futureTimes.map((t) => ({ x: t, y: officePlanned(t) })),
  forecast: {
    max_power: 1500,
    current_rated_max_power: 1500,
    power_bounds_history: pastTimes.map((t) => ({
      time: iso(t), max_heating_power_W: 1500, max_cooling_power_W: 0,
    })),
    forecast: futureTimes.map((t) => ({
      time: iso(t), outdoor_temp: outdoor(t), heating_power: officePlanned(t), heating_capacity: 1500,
    })),
  },
};
