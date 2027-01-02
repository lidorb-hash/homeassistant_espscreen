// The world around a screen: the connection, and a Home Assistant that takes its time (docs/SIMULATOR.md, "Conditions").
// Everything is told in the board's own time and comes out the same for the same seed. Proven by simulator/test_conditions.mjs.

export const CONDITIONS = {
  good: { name: 'Good connection', latency_ms: 8, jitter_ms: 4, kbytes_s: 800, answers_ms: 40 },
  slow: { name: 'Slow connection', latency_ms: 250, jitter_ms: 150, kbytes_s: 20, answers_ms: 80 },
  drops: { name: 'Connection that drops out', latency_ms: 40, jitter_ms: 60, kbytes_s: 200, answers_ms: 60, away: { every_ms: 6000, for_ms: 2500 } },
  busy: { name: 'Home Assistant answers late', latency_ms: 10, jitter_ms: 5, kbytes_s: 800, answers_ms: 3000 },
  silent: { name: 'Home Assistant never answers', latency_ms: 10, jitter_ms: 5, kbytes_s: 800, answers_ms: null },
  refuses: { name: 'Home Assistant refuses', latency_ms: 10, jitter_ms: 5, kbytes_s: 800, answers_ms: 40, refuses: true },
};

export function random(seed) {
  let state = (seed * 2654435761 + 1) >>> 0;
  return () => (state = (Math.imul(state, 1664525) + 1013904223) >>> 0) / 4294967296;
}

/** One way of a connection: `send(now, bytes)` says when it is there. In order, as TCP has it: what is late holds up what follows. */
export function line({ latency_ms = 0, jitter_ms = 0, kbytes_s = Infinity, away } = {}, seed = 1) {
  const chance = random(seed);
  let free = 0, last = 0;
  // Out of reach at the end of every stretch of `every_ms`: what is sent then goes as it is back.
  const reachable = (at) => {
    if (!away) return at;
    const into = at % away.every_ms;
    return into >= away.every_ms - away.for_ms ? at - into + away.every_ms : at;
  };
  return {
    send(now, bytes) {
      const start = reachable(Math.max(now, free));
      free = start + bytes / kbytes_s;  // kB a second is bytes a millisecond
      last = Math.max(last, reachable(free + latency_ms + chance() * jitter_ms));
      return last;
    },
  };
}

const TOGGLES = new Set(['light', 'switch', 'input_boolean', 'fan']);
/** What an entity becomes of a service, or null when nothing of it changes. Plain on purpose: a house for a test. */
export function becomes(service, data, { state, a = {} }) {
  const [domain, name] = service.split('.'), on = (yes) => ({ state: yes ? 'on' : 'off', a });
  if (name === 'toggle') return on(state !== 'on');
  if (TOGGLES.has(domain) && name === 'turn_off') return on(false);
  if (TOGGLES.has(domain) && name === 'turn_on')
    return { state: 'on', a: data.brightness === undefined ? a : { ...a, brightness: Number(data.brightness) } };
  if (name === 'set_cover_position') return { state: Number(data.position) ? 'open' : 'closed', a: { ...a, current_position: Number(data.position) } };
  if (name === 'open_cover') return { state: 'open', a: { ...a, current_position: 100 } };
  if (name === 'close_cover') return { state: 'closed', a: { ...a, current_position: 0 } };
  if (name === 'set_temperature') return { state, a: { ...a, temperature: Number(data.temperature) } };
  if (name === 'media_play_pause') return { state: state === 'playing' ? 'paused' : 'playing', a };
  return null;
}
