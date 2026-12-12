/**
 * Per-room penalties on the Tuning page: one room at a time.
 *
 * Each room penalty either uses the house value or the room's own value.
 * The choice lives in a small state model (not in the DOM), so a repaint of
 * the house values can never flip a room back. Payload shape for Apply:
 * ``{slug: {key: number | null}}`` where null means "use the house value".
 */

export const ROOM_WEIGHT_DEFS = [
  { key: 'input_rate_of_movement_penalty', label: 'Input rate of movement penalty', step: 0.05 },
  { key: 'soft_constraint_weight', label: 'Comfort-band violation penalty', step: 1 },
  { key: 'soft_constraint_linear_weight', label: 'Comfort-band violation linear penalty', step: 1 },
  { key: 'tracking_weight', label: 'Setpoint deviation penalty', step: 0.1 },
];

// Selected room survives a re-render of the Tuning page while the panel lives.
let rememberedRoom = null;

export function formatWeight(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return '';
  return String(Math.round(number * 1e6) / 1e6);
}

/** Stored room penalty from a controller config snapshot, or null (house value). */
export function storedRoomWeight(config, slug, key) {
  const entry = config?.room_controller_weights?.[slug];
  if (!entry || entry[key] === undefined || entry[key] === null || entry[key] === '') {
    return null;
  }
  const number = Number(entry[key]);
  return Number.isFinite(number) ? number : null;
}

function sameWeight(a, b) {
  if (a === null || b === null) return a === b;
  return Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(a), Math.abs(b));
}

/**
 * Draft state for every room penalty. ``value`` is kept when a penalty goes
 * back to the house value, so switching to Room again restores it.
 */
export function createRoomWeightModel(rooms, defs = ROOM_WEIGHT_DEFS) {
  const state = {};
  for (const room of rooms) {
    state[room.slug] = {};
    for (const def of defs) state[room.slug][def.key] = { override: false, value: null };
  }

  function cell(slug, key) {
    const found = state[slug]?.[key];
    if (!found) throw new Error(`unknown room penalty ${slug}.${key}`);
    return found;
  }

  return {
    get(slug, key) {
      return { ...cell(slug, key) };
    },
    load(config) {
      for (const room of rooms) {
        for (const def of defs) {
          const stored = storedRoomWeight(config, room.slug, def.key);
          state[room.slug][def.key] = { override: stored !== null, value: stored };
        }
      }
    },
    clear() {
      for (const room of rooms) {
        for (const def of defs) state[room.slug][def.key] = { override: false, value: null };
      }
    },
    setOverride(slug, key, on, houseValue) {
      const c = cell(slug, key);
      c.override = Boolean(on);
      if (c.override && !Number.isFinite(c.value)) {
        const house = Number(houseValue);
        c.value = Number.isFinite(house) ? house : null;
      }
    },
    setValue(slug, key, raw) {
      const c = cell(slug, key);
      const number = typeof raw === 'number' ? raw : parseFloat(raw);
      c.value = Number.isFinite(number) ? number : null;
    },
    resetRoom(slug) {
      for (const def of defs) cell(slug, def.key).override = false;
    },
    effective(slug, key) {
      const c = cell(slug, key);
      return c.override && Number.isFinite(c.value) ? c.value : null;
    },
    overrideCount(slug) {
      return defs.filter((def) => cell(slug, def.key).override).length;
    },
    collect() {
      const out = {};
      for (const room of rooms) {
        out[room.slug] = {};
        for (const def of defs) out[room.slug][def.key] = this.effective(room.slug, def.key);
      }
      return out;
    },
    changedFrom(applied, slug, key) {
      return !sameWeight(this.effective(slug, key), storedRoomWeight(applied, slug, key));
    },
  };
}

function el(tag, className, attrs = {}) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  for (const [name, value] of Object.entries(attrs)) {
    if (name === 'text') node.textContent = value;
    else node.setAttribute(name, value);
  }
  return node;
}

/**
 * Build the room picker and the single-room panel inside ``section``.
 *
 * ``houseValue(key)`` returns the current house draft for a penalty.
 * ``onChange()`` runs after every user edit (pending indicators, polling guard).
 */
export function mountRoomTuning(section, { rooms, houseValue, onChange = () => {}, defs = ROOM_WEIGHT_DEFS }) {
  const model = createRoomWeightModel(rooms, defs);
  let applied = null;
  let pending = false;
  let selected = rooms.some((r) => r.slug === rememberedRoom) ? rememberedRoom : rooms[0]?.slug ?? null;

  if (!rooms.length) {
    section.appendChild(el('p', 'tuning-section__desc', { text: 'No rooms are configured yet.' }));
    return {
      model, load() {}, clear() {}, collect: () => ({}), refresh() {},
      setIndicators() {}, inputs: () => [], select() {},
    };
  }

  const picker = el('div', 'room-tuning__rooms', { role: 'tablist', 'aria-label': 'Room' });
  const pills = {};
  for (const room of rooms) {
    const pill = el('button', 'room-tuning__room', {
      type: 'button', role: 'tab', id: `room-tuning-tab-${room.slug}`, 'data-slug': room.slug,
    });
    const name = el('span', 'room-tuning__room-name', { text: room.name });
    const badge = el('span', 'room-tuning__room-badge', { 'aria-hidden': 'true' });
    const srCount = el('span', 'room-tuning__sr');
    pill.append(name, badge, srCount);
    pill.addEventListener('click', () => select(room.slug, { focus: false }));
    pill.addEventListener('keydown', (event) => {
      const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
      if (!step) return;
      event.preventDefault();
      const index = rooms.findIndex((r) => r.slug === selected);
      const next = rooms[(index + step + rooms.length) % rooms.length];
      select(next.slug, { focus: true });
    });
    pills[room.slug] = { pill, badge, srCount };
    picker.appendChild(pill);
  }
  section.appendChild(picker);

  const panel = el('div', 'room-tuning__panel', { role: 'tabpanel' });
  const grid = el('div', 'room-tuning__grid');
  panel.appendChild(grid);
  const fields = {};
  for (const def of defs) {
    const field = el('div', 'room-tuning__field');
    const head = el('div', 'room-tuning__head');
    const label = el('label', 'form-label room-tuning__label', { for: `room-tuning-${def.key}`, text: def.label });
    const house = el('span', 'room-tuning__house');
    head.append(label, house);

    const controls = el('div', 'room-tuning__controls');
    const source = el('div', 'room-tuning__source', { role: 'group', 'aria-label': `${def.label} source` });
    const houseBtn = el('button', 'room-tuning__source-btn', { type: 'button', 'data-source': 'house', text: 'House' });
    const roomBtn = el('button', 'room-tuning__source-btn', { type: 'button', 'data-source': 'room', text: 'Room' });
    source.append(houseBtn, roomBtn);
    const input = el('input', 'form-input room-tuning__value', {
      type: 'number', id: `room-tuning-${def.key}`, min: '0', step: String(def.step), inputmode: 'decimal',
    });
    controls.append(source, input);
    field.append(head, controls);
    grid.appendChild(field);

    houseBtn.addEventListener('click', () => setSource(def.key, false));
    roomBtn.addEventListener('click', () => setSource(def.key, true));
    input.addEventListener('input', () => {
      if (!model.get(selected, def.key).override) return;
      model.setValue(selected, def.key, input.value);
      paintBadges();
      onChange();
    });
    fields[def.key] = { field, house, houseBtn, roomBtn, input };
  }

  const footer = el('div', 'room-tuning__footer');
  const resetBtn = el('button', 'btn btn--ghost room-tuning__reset', { type: 'button', text: 'Use house values' });
  resetBtn.addEventListener('click', () => {
    model.resetRoom(selected);
    paintPanel();
    paintBadges();
    onChange();
  });
  footer.appendChild(resetBtn);
  panel.appendChild(footer);
  section.appendChild(panel);

  function setSource(key, override) {
    if (!selected) return;
    model.setOverride(selected, key, override, houseValue(key));
    paintField(key);
    paintBadges();
    resetBtn.hidden = model.overrideCount(selected) === 0;
    onChange();
  }

  function paintField(key) {
    const f = fields[key];
    const c = model.get(selected, key);
    const houseText = formatWeight(houseValue(key));
    f.field.classList.toggle('room-tuning__field--override', c.override);
    f.houseBtn.setAttribute('aria-pressed', String(!c.override));
    f.roomBtn.setAttribute('aria-pressed', String(c.override));
    f.house.textContent = c.override ? `House ${houseText}` : '';
    f.input.readOnly = !c.override;
    f.input.tabIndex = c.override ? 0 : -1;
    f.input.classList.toggle('form-input--readonly', !c.override);
    const shown = c.override ? formatWeight(c.value) : houseText;
    // Keep what the user is typing (e.g. "1.") while the field has focus.
    if (!(c.override && f.input === f.input.getRootNode()?.activeElement)) f.input.value = shown;
    f.input.classList.toggle(
      'form-input--modified',
      Boolean(pending && applied && model.changedFrom(applied, selected, key)),
    );
  }

  function paintPanel() {
    for (const def of defs) paintField(def.key);
    resetBtn.hidden = model.overrideCount(selected) === 0;
    panel.setAttribute('aria-labelledby', `room-tuning-tab-${selected}`);
  }

  function paintBadges() {
    for (const room of rooms) {
      const { pill, badge, srCount } = pills[room.slug];
      const count = model.overrideCount(room.slug);
      const active = room.slug === selected;
      pill.classList.toggle('room-tuning__room--active', active);
      pill.setAttribute('aria-selected', String(active));
      pill.tabIndex = active ? 0 : -1;
      badge.textContent = count ? String(count) : '';
      badge.hidden = count === 0;
      srCount.textContent = count ? `, ${count} room ${count === 1 ? 'value' : 'values'}` : '';
      const modified = Boolean(pending && applied && defs.some((def) => model.changedFrom(applied, room.slug, def.key)));
      pill.classList.toggle('room-tuning__room--modified', modified);
    }
  }

  function select(slug, { focus = false } = {}) {
    if (!pills[slug]) return;
    selected = slug;
    rememberedRoom = slug;
    paintBadges();
    paintPanel();
    const { pill } = pills[slug];
    if (focus) pill.focus();
    pill.scrollIntoView?.({ block: 'nearest', inline: 'nearest' });
  }

  function repaint() {
    paintBadges();
    paintPanel();
  }

  repaint();

  return {
    model,
    select,
    /** Replace the draft with a stored config snapshot. */
    load(config) {
      model.load(config);
      repaint();
    },
    /** Every room back to the house values (Reset to Defaults). */
    clear() {
      model.clear();
      repaint();
    },
    collect: () => model.collect(),
    /** Repaint after a house value changed; never changes House/Room choices. */
    refresh: repaint,
    setIndicators(appliedConfig, isPending) {
      applied = appliedConfig;
      pending = Boolean(isPending);
      repaint();
    },
    inputs: () => Object.values(fields).map((f) => f.input),
  };
}
