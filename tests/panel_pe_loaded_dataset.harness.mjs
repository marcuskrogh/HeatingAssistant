/**
 * LOAD on the parameter-estimation page must make the next Open-loop and EKF
 * run send the dataset id and nothing else that selects history. USE only
 * marks a set for automatic estimation. A change event from writing the
 * datetime fields must not drop the loaded dataset.
 *
 * Run: node tests/panel_pe_loaded_dataset.harness.mjs
 */
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const WWW = join(ROOT, 'heatingassistant/app/static/js');

function textOf(el) {
  if (!el) return '';
  return `${el.textContent || ''} ${el.children.map(textOf).join(' ')}`;
}

function assert(cond, msg) {
  if (!cond) {
    console.error('FAIL:', msg);
    process.exit(1);
  }
}

class ClassList {
  constructor(el) { this._el = el; this._classes = new Set(); }
  _sync() { this._el.className = [...this._classes].join(' '); }
  add(...cls) { cls.forEach((c) => { if (c) this._classes.add(c); }); this._sync(); }
  remove(...cls) { cls.forEach((c) => this._classes.delete(c)); this._sync(); }
  contains(cls) { return this._classes.has(cls); }
  toggle(cls, on) {
    if (on === undefined) on = !this._classes.has(cls);
    if (on) this._classes.add(cls); else this._classes.delete(cls);
    this._sync();
    return on;
  }
}

const VOID = new Set(['br', 'hr', 'img', 'input', 'meta', 'link']);

function parseAttrs(raw) {
  const attrs = {};
  const re = /([:@\w-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'))?/g;
  let m;
  while ((m = re.exec(raw)) !== null) {
    attrs[m[1]] = m[2] ?? m[3] ?? '';
  }
  return attrs;
}

class DomNode {
  constructor(tag) {
    this.tagName = String(tag || 'div').toUpperCase();
    this.children = [];
    this.parentNode = null;
    this.classList = new ClassList(this);
    this.className = '';
    this.style = {};
    this.dataset = {};
    this.attrs = {};
    this.id = '';
    this.value = '';
    this.type = '';
    this.hidden = false;
    this.disabled = false;
    this.textContent = '';
    this.title = '';
    this.tabIndex = 0;
    this._listeners = {};
  }
  appendChild(child) {
    if (child.parentNode) child.remove();
    this.children.push(child);
    child.parentNode = this;
    return child;
  }
  insertBefore(child, ref) {
    if (child.parentNode) child.remove();
    const index = ref ? this.children.indexOf(ref) : -1;
    if (index < 0) this.children.push(child);
    else this.children.splice(index, 0, child);
    child.parentNode = this;
    return child;
  }
  remove() {
    if (!this.parentNode) return;
    this.parentNode.children = this.parentNode.children.filter((c) => c !== this);
    this.parentNode = null;
  }
  contains(other) {
    if (other === this) return true;
    return this.children.some((c) => c.contains(other));
  }
  replaceChildren(...nodes) {
    this.children.forEach((c) => { c.parentNode = null; });
    this.children = [];
    nodes.forEach((n) => this.appendChild(n));
  }
  setAttribute(name, value) { this._setAttr(name, String(value)); }
  getAttribute(name) {
    if (name === 'id') return this.id || null;
    if (name === 'class') return this.className || null;
    if (name.startsWith('data-')) return this.dataset[name.slice(5)] ?? null;
    return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null;
  }
  _setAttr(name, value) {
    this.attrs[name] = value;
    if (name === 'id') this.id = value;
    else if (name === 'class') {
      this.className = value;
      this.classList._classes = new Set(value.split(/\s+/).filter(Boolean));
    } else if (name === 'value') this.value = value;
    else if (name === 'type') this.type = value;
    else if (name === 'hidden') this.hidden = true;
    else if (name === 'disabled') this.disabled = true;
    else if (name.startsWith('data-')) this.dataset[name.slice(5)] = value;
  }
  addEventListener(type, fn) {
    (this._listeners[type] || (this._listeners[type] = [])).push(fn);
  }
  removeEventListener(type, fn) {
    this._listeners[type] = (this._listeners[type] || []).filter((f) => f !== fn);
  }
  dispatchEvent(event) {
    const ev = { target: this, currentTarget: this, ...event };
    for (const fn of this._listeners[ev.type] || []) fn(ev);
    return true;
  }
  click() { this.dispatchEvent({ type: 'click', isTrusted: true }); }
  getContext() { return {}; }
  closest(sel) {
    let node = this;
    while (node) {
      if (matches(node, sel)) return node;
      node = node.parentNode;
    }
    return null;
  }
  querySelector(sel) {
    const all = this.querySelectorAll(sel);
    return all[0] || null;
  }
  querySelectorAll(sel) {
    const out = [];
    const walk = (node) => {
      if (matches(node, sel)) out.push(node);
      node.children.forEach(walk);
    };
    this.children.forEach(walk);
    return out;
  }
  set innerHTML(html) {
    this.children = [];
    this._html = html;
    const re = /<!--[\s\S]*?-->|<(\/?)([A-Za-z][\w:-]*)([^>]*?)(\/?)>/g;
    const stack = [this];
    let last = 0;
    let m;
    while ((m = re.exec(html)) !== null) {
      const text = html.slice(last, m.index);
      if (text.trim() && stack.length) stack[stack.length - 1].textContent += text.trim();
      last = re.lastIndex;
      if (m[0].startsWith('<!--')) continue;
      const closing = Boolean(m[1]);
      const tag = m[2].toLowerCase();
      const selfClose = Boolean(m[4]) || VOID.has(tag);
      if (closing) {
        if (stack.length > 1) stack.pop();
        continue;
      }
      const el = new DomNode(tag);
      for (const [name, value] of Object.entries(parseAttrs(m[3] || ''))) el._setAttr(name, value);
      stack[stack.length - 1].appendChild(el);
      if (!selfClose) stack.push(el);
    }
  }
  get innerHTML() { return this._html || ''; }
  getRootNode() { return document; }
}

function matches(el, sel) {
  const parts = sel.trim().split(/\s+/);
  if (parts.length > 1) {
    const last = parts[parts.length - 1];
    if (!matches(el, last)) return false;
    const ancestorSel = parts.slice(0, -1).join(' ');
    let node = el.parentNode;
    while (node) {
      if (matches(node, ancestorSel)) return true;
      node = node.parentNode;
    }
    return false;
  }
  const compound = parts[0];
  if (!compound) return false;
  const bits = compound.match(/([#.]?[\w-]+|\[[^\]]+\])/g) || [compound];
  return bits.every((bit) => matchSimple(el, bit));
}

function matchSimple(el, bit) {
  if (bit.startsWith('#')) return el.id === bit.slice(1);
  if (bit.startsWith('.')) return el.classList.contains(bit.slice(1));
  const attr = bit.match(/^\[([\w-]+)(?:="([^"]*)")?\]$/);
  if (attr) {
    const got = el.getAttribute(attr[1]);
    if (attr[2] === undefined) return got != null && got !== '';
    return got === attr[2];
  }
  return el.tagName === bit.toUpperCase();
}

const store = new Map();
const localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
  removeItem: (k) => store.delete(k),
};

const document = {
  activeElement: null,
  createElement: (tag) => new DomNode(tag),
  addEventListener() {},
  removeEventListener() {},
  getElementById: () => null,
};

globalThis.document = document;
globalThis.localStorage = localStorage;
globalThis.sessionStorage = localStorage;
globalThis.CustomEvent = class CustomEvent { constructor(type, init = {}) { this.type = type; Object.assign(this, init); } };
globalThis.Event = class Event { constructor(type) { this.type = type; this.isTrusted = false; } };
globalThis.history = { state: null, pushState() {}, replaceState() {} };
globalThis.window = {
  document,
  localStorage,
  sessionStorage: localStorage,
  history: globalThis.history,
  location: { pathname: '/ha-industrial', search: '', hash: '', href: 'http://localhost/ha-industrial' },
  addEventListener() {},
  removeEventListener() {},
  setInterval,
  clearInterval,
  setTimeout,
  clearTimeout,
  confirm: () => true,
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  Chart: class Chart {
    constructor() { this.data = { datasets: [] }; this.options = {}; }
    update() {}
    resize() {}
    destroy() {}
  },
};
globalThis.location = globalThis.window.location;

const calls = [];
const hass = {
  states: {
    'sensor.heating_assistant_controller_config': { attributes: { parameter_history: [], pe_fit_results: [] } },
    'sensor.heating_assistant_living_room_temperature_filtered': {
      attributes: { thermal_mass: 2e8, r_external: 0.01, internal_gain: 80, solar_scale: 1 },
    },
  },
  callService: async (domain, service, data) => {
    calls.push({ domain, service, data: { ...data } });
    return {};
  },
  refresh: async () => {},
};

const start = Date.UTC(2026, 9, 2, 5, 12, 33) / 1000;
const end = Date.UTC(2026, 9, 12, 4, 57, 8) / 1000;
const dataset = {
  id: 'ds-10days',
  name: '10days',
  room_name: 'Living Room',
  room_slug: 'living_room',
  source: 'manual',
  data_start_ts: start,
  data_end_ts: end,
  duration_s: end - start,
  record_count: 962,
  coverage_categories: [
    { id: 'closed_window_envelope', status: 'checked' },
    { id: 'heater_excitation', status: 'checked' },
    { id: 'solar_variation', status: 'checked' },
    { id: 'open_contact', status: 'checked' },
  ],
};

const connection = {
  listDatasets: async () => [dataset],
  getPeInputs: async () => ({ heating_power: [{ time: '2026-10-03T00:00:00Z', value: 1 }], outdoor_temp: [], solar_gain: [] }),
  getPeCoverage: async () => ({ categories: [] }),
  getHistory: async () => ({}),
  getHistoryRange: async () => ({}),
};

const { renderIdentificationDetail } = await import(
  `${pathToFileURL(join(WWW, 'identification/sysid-detail.js')).href}?v=177`
);

const container = document.createElement('div');
const rooms = [{
  slug: 'living_room',
  name: 'Living Room',
  entities: { heating_power_measured: 'sensor.heating_assistant_living_room_heating_power_measured' },
}];
const page = renderIdentificationDetail(container, 'living_room', rooms, hass.states, connection, hass);
await new Promise((resolve) => setTimeout(resolve, 0));
await new Promise((resolve) => setTimeout(resolve, 0));

const runButtons = () => {
  container.querySelector('#btn-sysid').click();
  container.querySelector('#btn-open-loop').click();
};

runButtons();
await new Promise((resolve) => setTimeout(resolve, 0));
assert(calls.length === 2, `expected two default runs, got ${calls.length}`);
for (const call of calls) {
  assert(call.data.dataset_id == null, `default ${call.service} must not send a dataset id`);
  assert(call.data.horizon_hours === 6, `default ${call.service} must use the six-hour horizon, got ${call.data.horizon_hours}`);
  assert(call.data.window_start == null && call.data.window_end == null, `default ${call.service} must not send a custom window`);
}
calls.length = 0;

const useBtn = container.querySelector('[data-sel="ds-10days"]');
assert(useBtn, 'USE button missing');
useBtn.click();
runButtons();
await new Promise((resolve) => setTimeout(resolve, 0));
for (const call of calls) {
  assert(call.data.dataset_id == null, `USE must not load the dataset into ${call.service}`);
  assert(call.data.horizon_hours === 6, `USE leaves ${call.service} on the default horizon`);
}
calls.length = 0;

const loadBtn = container.querySelector('[data-load="ds-10days"]');
assert(loadBtn, 'LOAD button missing');
loadBtn.click();
const startInput = container.querySelector('#param-window-start');
const endInput = container.querySelector('#param-window-end');
assert(startInput.value.endsWith(':33'), `LOAD must keep seconds in the start field, got ${startInput.value}`);
assert(endInput.value.endsWith(':08'), `LOAD must keep seconds in the end field, got ${endInput.value}`);
startInput.dispatchEvent({ type: 'change', isTrusted: false });
endInput.dispatchEvent({ type: 'change', isTrusted: false });
assert(
  textOf(container.querySelector('#ds-selected-note')).includes('10days'),
  `an untrusted window change must keep the loaded dataset, note was: ${textOf(container.querySelector('#ds-selected-note'))}`,
);
assert(
  container.querySelector('.store-row--loaded'),
  'the loaded row must stay highlighted after a programmatic window change',
);

runButtons();
await new Promise((resolve) => setTimeout(resolve, 0));
assert(calls.length === 2, `expected EKF and open-loop after LOAD, got ${calls.length}`);
for (const call of calls) {
  assert(call.data.dataset_id === 'ds-10days', `${call.service} must run the loaded dataset`);
  assert(call.data.horizon_hours == null, `${call.service} must not send the page horizon after LOAD`);
  assert(call.data.window_start == null && call.data.window_end == null, `${call.service} must not send the page window after LOAD`);
}

calls.length = 0;
startInput.dispatchEvent({ type: 'change', isTrusted: true });
assert(
  !textOf(container.querySelector('#ds-selected-note')).includes('10days'),
  'a real edit of the window must clear the loaded dataset',
);
container.querySelector('#btn-open-loop').click();
await new Promise((resolve) => setTimeout(resolve, 0));
assert(calls.at(-1).data.dataset_id == null, 'after clearing the loaded dataset the run must not send it');

page.destroy();
console.log('panel_pe_loaded_dataset.harness.mjs: ok');
