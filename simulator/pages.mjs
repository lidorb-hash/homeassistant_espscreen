// Pages to try a screen with: made-up homes that fill any grid, from a few tiles to a glass full of moving parts. The
// tiles are as the app sends them (docs/PAGES.md, "The protocol"). Proven by simulator/test_engine.mjs.

const lamp = (i, on = i % 2 === 0) => ({ entity: `light.lamp_${i}`, name: ['Ceiling', 'Desk', 'Reading lamp', 'Kitchen', 'Hall', 'Garden'][i % 6], state: on ? 'on' : 'off',
  a: { supported_color_modes: ['brightness'], ...(on ? { color_mode: 'brightness', brightness: 90 + i * 23 % 160 } : {}) } });
const number = (i) => ({ entity: `sensor.number_${i}`, name: ['Temperature', 'Power', 'Humidity', 'Solar'][i % 4], state: ['21.4', '486', '52', '1830'][i % 4], a: { unit_of_measurement: ['°C', 'W', '%', 'W'][i % 4] } });
const plug = (i) => ({ entity: `switch.plug_${i}`, name: ['Coffee machine', 'Fan', 'Christmas tree'][i % 3], state: i % 3 ? 'off' : 'on', a: {} });
const wide = {
  slider: (i) => ({ ...lamp(i, true), entity: `light.slider_${i}`, o: { size: 'wide', controls: 'brightness' } }),
  cover: (i) => ({ entity: `cover.curtain_${i}`, name: 'Curtains', state: 'open', a: { current_position: 70, supported_features: 15, device_class: 'curtain' }, o: { size: 'wide' } }),
};

/** Tiles along the grid in reading order; a wide one that does not fit in its row is left for a small one. */
function filled(columns, rows, make) {
  const tiles = [];
  for (let slot = 0, i = 0; slot < columns * rows; ++i) {
    let tile = make(i);
    const size = tile.o?.size === 'wide' ? 2 : 1;
    if (slot % columns + size > columns) tile = lamp(100 + i);
    tiles.push({ ...tile, slot });
    slot += tile.o?.size === 'wide' ? 2 : 1;
  }
  return { tiles };
}

export const PAGES = {
  calm: { name: 'A few tiles', make: (c, r) => [{ tiles: [{ ...lamp(0), slot: 0 }, { ...number(0), slot: 1 }] }, filled(c, r, number)] },
  home: { name: 'A home as most have it', make: (c, r) => [0, 1, 2].map((p) => filled(c, r, (i) => [lamp, number, plug][(i + p) % 3](i + p * 40))) },
  heavy: { name: 'Every tile wide, with its slider', make: (c, r) => [0, 1].map((p) => filled(c, r, (i) => (i % 3 === 2 ? wide.cover : wide.slider)(i + p * 40))) },
};
export function pagesFor(key, { columns, rows }) {
  const page = PAGES[key];
  if (!page) throw new Error(`No pages called ${key}: ${Object.keys(PAGES).join(', ')}`);
  return page.make(columns, rows);
}

/** Pages as the messages of a layout, without their session: what a screen is sent, simulated or real (tools/measure_board.py). */
export function messages(pages, { columns, rows, title = 'Simulator' }) {
  const all = pages.flatMap((page, p) => page.tiles.map((tile) => ({ name: '', state: '', a: {}, o: {}, ...tile, slot: tile.slot + p * columns * rows })));
  return [
    { op: 'begin', title, pages: pages.length, tiles: all.length, home: 0, keepalive: 120 },
    ...pages.map((page, p) => ({ op: 'page', p, id: (p + 1).toString(16).padStart(16, '0'), title: page.title ?? '', home_control: false, excluded: false, items: [{ k: 'clock' }] })),
    ...all.map((tile, i) => ({ ...tile, i, op: 'tile' })),
    { op: 'commit' },
  ];
}
