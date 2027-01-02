// A screen that runs as its board does: the real firmware in WebAssembly, its clock moved by what every drawing costs on
// that board (web/wasm/pace.h), a finger, a connection and a Home Assistant around it (docs/SIMULATOR.md).
//
// It runs in Node (cli.mjs, the tests) and in a browser (ui/), so it loads nothing itself: the caller hands it the
// firmware's module. Time here is always the board's own, in milliseconds since its start. Proven by simulator/test_engine.mjs.
import { message, KINDS } from './prices.mjs';
import { becomes, line } from './conditions.mjs';
import { messages } from './pages.mjs';

const hex = (number) => number.toString(16).padStart(16, '0');
const EPOCH = 1789401840;  // a fixed moment, so a run gives the same picture every day

/** Where a finger goes to turn the page: from the edge of the glass to past its middle. Also for a real board (cli.mjs pages). */
export function swipe(way, width, height) {
  const y = Math.round(height / 2), far = Math.round(width * 0.6);
  return way === 'left' ? [[width - 3, y], [width - 3 - far, y]] : [[2, y], [2 + far, y]];
}

export function startScreen(module, { board, glass = {}, condition = {}, slower = 1, touch = {}, seed = 1 }) {
  const { width, height, dpi, columns, rows } = { ...board, ...glass };
  const call = (name, type, types = [], values = []) => module.ccall(`preview_${name}`, type, types, values);
  if (!call('pace', 'number', ['string'], [JSON.stringify(message(board, { slower }))])) throw new Error('The firmware did not take the prices');
  call('time', null, ['number', 'number', 'number'], [0, EPOCH, 0]);
  if (!module._preview_init(width, height, dpi, columns, rows)) throw new Error(`No picture for ${board.key} at ${width}x${height}, ${dpi} dpi, ${columns}x${rows}`);

  // A board without PSRAM builds a page as it is shown; one with it has them ready (docs/KEPT_PAGES.md).
  module._preview_keep_pages(board.keeps_pages ? 64 : 0);

  const finger = { every_ms: 16, ...board.touch, ...touch };
  const down = line(condition, seed), up = line(condition, seed + 1);
  const frames = [], log = [], tiles = new Map();
  let queue = [], order = 0, session, seq = 0, revision = 0;
  const now = () => module._preview_now() / 1000;
  const note = (what, more = {}) => { log.push({ at: Math.round(now() * 10) / 10, what, ...more }); };
  const at = (ms, act) => { queue.push({ ms, order: order++, act }); };
  const raw = (packet) => call('receive', 'string', ['string'], [JSON.stringify({ ...packet, v: 2 })]);
  const packed = (packet) => ({ ...packet, session, seq: 0, rev: hex(revision) });
  // A message over the connection: the firmware gets it once its loop is free after it came in.
  const send = (packet, from = now()) => {
    const whole = packed(packet), there = down.send(from, JSON.stringify(whole).length + 60);
    at(there, () => {
      const answer = raw({ ...whole, seq: ++seq });
      if (answer !== 'Synced' && answer !== 'Loading tiles') throw new Error(`${packet.op}: ${answer}`);
      note('message', { op: packet.op });
    });
    return there;
  };

  function house(action) {
    const { service, data = {}, call_id } = action, asked = up.send(now(), JSON.stringify(action).length + 60);
    note('asked', { service });
    if (condition.answers_ms === null) return;
    at(asked + (condition.answers_ms ?? 0), () => {
      const said = now();
      if (call_id !== undefined) at(down.send(said, 80), () => {
        call('action_response', null, ['number', 'number', 'string'], [call_id, condition.refuses ? 0 : 1, condition.refuses ? 'Refused' : '']);
        note('answered', { service });
      });
      const tile = tiles.get(data.entity_id), next = tile && !condition.refuses && becomes(service, data, tile);
      if (next) { Object.assign(tile, next); send({ op: 'state', i: tile.i, entity: tile.entity, name: tile.name, state: tile.state, a: tile.a, ...(tile.x ? { x: tile.x } : {}) }, said); }
    });
  }

  function take() {
    for (let said = call('next_action', 'string'); said; said = call('next_action', 'string')) {
      const action = JSON.parse(said);
      if (action.event) note('event', { event: action.event }); else house(action);
    }
    frames.push(...JSON.parse(call('frames', 'string')));
  }

  const screen = {
    module, board, width, height, frames, log, now,
    /** The firmware runs until `ms` from now, with everything that comes in on the way. */
    run(ms) {
      for (const end = now() + ms; now() < end;) {
        queue.sort((a, b) => a.ms - b.ms || a.order - b.order);
        while (queue.length && queue[0].ms <= now()) queue.shift().act();
        const next = Math.min(end, now() + 20, ...queue.slice(0, 1).map((event) => event.ms));
        module._preview_run(Math.max(Math.ceil(next), Math.floor(now()) + 1));
        take();
      }
      return screen;
    },
    /** The pages as the app sends them: a list of pages, each a list of tiles with their `slot` on that page. */
    show(pages, { title = 'Simulator', settings } = {}) {
      if (settings) call('settings', null, ['string'], [JSON.stringify({ name: title, firmware: '', online: true, values: settings })]);
      if (!session) {
        const granted = raw({ op: 'hello', request: hex(seed) });
        if (!/^Session:[0-9a-f]{16}$/.test(granted)) throw new Error(`hello: ${granted}`);
        session = granted.slice(8);
      }
      ++revision;
      tiles.clear();
      for (const packet of messages(pages, { columns, rows, title })) {
        const { op, ...tile } = packet;
        if (op === 'tile') tiles.set(tile.entity, tile);
        screen.shown = send(packet);
      }
      return screen;
    },
    /** A finger along `points`, `ms` in all, seen as often as the touch chip is read. It moves as the screen runs on. */
    finger(points, ms = 60) {
      const from = now(), steps = Math.max(1, Math.round(ms / finger.every_ms));
      note('finger down', { x: points[0][0], y: points[0][1] });
      for (let i = 0; i <= steps; ++i) {
        const along = points.length < 2 ? 0 : i / steps * (points.length - 1), k = Math.min(Math.floor(along), Math.max(0, points.length - 2));
        const [x0, y0] = points[k], [x1, y1] = points[k + 1] ?? points[k];
        const x = Math.round(x0 + (x1 - x0) * (along - k)), y = Math.round(y0 + (y1 - y0) * (along - k)), last = i === steps;
        at(from + i * finger.every_ms, () => { module._preview_touch(x, y, last ? 0 : 1); if (last) note('finger up'); });
      }
      return steps * finger.every_ms + 1;
    },
    /** The same, and the screen runs until it is up. */
    touch: (points, ms) => screen.run(screen.finger(points, ms)),
    tap: (x, y) => screen.touch([[x, y]], 60),
    /** To the page after (`left`) or before: in from the very edge, where the firmware listens for it. */
    swipe: (way = 'left', ms = 180) => screen.touch(swipe(way, width, height), ms),
    page: () => module._preview_page(),
    /** The middles of the two page buttons in the bottom corners, [back, on], as the firmware laid them out. */
    arrows() {
      const corner = screen.layout().objects.filter((o) => o.clickable && o.y2 >= height - 1 && o.y1 > height / 2);
      return [corner.find((o) => o.x1 <= 0), corner.find((o) => o.x2 >= width - 1)].map((o) => {
        if (!o) throw new Error('This screen shows no page buttons');
        return [Math.round((o.x1 + o.x2) / 2), Math.round((o.y1 + o.y2) / 2)];
      });
    },
    layout: () => JSON.parse(call('layout', 'string')),
    /** The glass as it stands, RGBA. */
    glass: () => new Uint8ClampedArray(module.HEAPU8.slice(module._preview_frame(), module._preview_frame() + width * height * 4)),
  };
  return screen;
}

const part = (sorted, share) => sorted.length ? sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * share))] : 0;
/** What a stretch of frames comes to. `work`: what a frame had to wait for and took itself, in ms;
 * `gap`: how long the one before it stood. */
export function summary(frames, { from = 0, until = Infinity, fast = 20 } = {}) {
  const seen = frames.filter((f) => f.at / 1000 >= from && f.at / 1000 < until);
  const work = seen.map((f) => (f.own + f.layout + f.render) / 1000).sort((a, b) => a - b);
  const gaps = seen.slice(1).map((f, i) => (f.at - seen[i].at) / 1000).sort((a, b) => a - b);
  const kinds = {};
  for (const f of seen) for (const [kind, , , , , us] of f.kinds) kinds[KINDS[kind]] = (kinds[KINDS[kind]] ?? 0) + us / 1000;
  const round = (v) => Math.round(v * 10) / 10;
  return {
    frames: seen.length, work_ms: { middle: round(part(work, 0.5)), p95: round(part(work, 0.95)), worst: round(work.at(-1) ?? 0) },
    gap_ms: { middle: round(part(gaps, 0.5)), p95: round(part(gaps, 0.95)), worst: round(gaps.at(-1) ?? 0) },
    late: gaps.filter((gap) => gap > fast).length,
    flush_ms: round(seen.reduce((sum, f) => sum + f.flush, 0) / 1000),
    dearest: Object.entries(kinds).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([kind, ms]) => ({ kind, ms: round(ms) })),
  };
}
