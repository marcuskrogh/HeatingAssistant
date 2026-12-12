/**
 * Per-room penalties: the House/Room state model must switch both ways and
 * report null (house value) after a room value is turned off.
 *
 * Run: node tests/panel_room_tuning_model.harness.mjs
 */
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const MODULE = join(ROOT, 'heatingassistant/app/static/js/pages/room-tuning.js');
const { createRoomWeightModel, storedRoomWeight, ROOM_WEIGHT_DEFS } = await import(pathToFileURL(MODULE).href);

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const KEYS = ROOM_WEIGHT_DEFS.map((d) => d.key);
const rooms = [
  { name: 'Living Room', slug: 'living_room' },
  { name: "Erik's Room", slug: 'erik_s_room' },
  { name: 'Office', slug: 'office' },
];
const applied = {
  room_controller_weights: {
    living_room: Object.fromEntries(KEYS.map((k) => [k, null])),
    erik_s_room: {
      input_rate_of_movement_penalty: 200,
      soft_constraint_weight: 250,
      soft_constraint_linear_weight: 100,
      tracking_weight: 0,
    },
    office: {},
  },
};

assert(KEYS.length === 4, 'four room penalties');
assert(storedRoomWeight(applied, 'erik_s_room', 'tracking_weight') === 0, 'stored 0 is a room value');
assert(storedRoomWeight(applied, 'office', 'tracking_weight') === null, 'missing key uses the house value');

const model = createRoomWeightModel(rooms);
model.load(applied);
assert(model.overrideCount('erik_s_room') === 4, 'erik has four room values');
assert(model.overrideCount('office') === 0, 'office uses house values');

// Office: house -> room -> house -> room.
const key = 'input_rate_of_movement_penalty';
model.setOverride('office', key, true, 10);
assert(model.collect().office[key] === 10, 'a room value starts at the house value');
model.setValue('office', key, '42');
assert(model.collect().office[key] === 42, 'typed room value is collected');
assert(model.changedFrom(applied, 'office', key), 'pending change vs applied');
model.setOverride('office', key, false, 10);
assert(model.collect().office[key] === null, 'turning the room value off sends null');
assert(!model.changedFrom(applied, 'office', key), 'back to applied: no pending change');
model.setOverride('office', key, true, 10);
assert(model.collect().office[key] === 42, 'turning it on again restores the room value');

// Erik: off sends null; reset room clears all four in one step.
model.setOverride('erik_s_room', 'tracking_weight', false, 0);
assert(model.collect().erik_s_room.tracking_weight === null, 'erik tracking off -> null');
model.resetRoom('erik_s_room');
assert(KEYS.every((k) => model.collect().erik_s_room[k] === null), 'reset room -> all null');
assert(model.overrideCount('erik_s_room') === 0, 'no room values after reset');

// Payload shape: every room, every key, number or null.
const payload = model.collect();
assert(Object.keys(payload).length === 3, 'one entry per room');
for (const entry of Object.values(payload)) {
  assert(KEYS.every((k) => k in entry), 'every key present');
  assert(Object.values(entry).every((v) => v === null || Number.isFinite(v)), 'number or null');
}

// A reload from the snapshot replaces the draft; clear() is Reset to Defaults.
model.load(applied);
assert(model.collect().erik_s_room[key] === 200, 'reload restores stored value');
model.clear();
assert(
  Object.values(model.collect()).every((e) => Object.values(e).every((v) => v === null)),
  'clear -> all rooms use house values',
);

console.log('room tuning model OK');
