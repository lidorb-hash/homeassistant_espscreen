// What a board's file says of its speed, as the preview takes it (web/wasm/pace.cpp). One place for the names of the
// drawings and for the units: a board's file has microseconds, the firmware counts in nanoseconds and picoseconds.
// Proven by tests/test_simulator.py, which holds the names against components/speed_probe/draw_meter.h.

export const KINDS = ['fill', 'fill_round', 'fill_mix', 'fill_grad', 'border', 'shadow', 'label', 'image', 'image_mix',
  'image_turn', 'arc', 'line', 'triangle', 'layer', 'vector', 'other', 'border_round'];
export const COUNTS = ['styles', 'marks', 'texts', 'objects', 'layouts', 'events'];

/** Everything for nothing: for where things are, never for how fast. */
export const FREE = { kinds: Object.fromEntries(KINDS.map((kind) => [kind, [0, 0, 0, 0]])), flush: [0, 0], frame: [0, 0, 0, 0],
  counts: Object.fromEntries(COUNTS.map((count) => [count, 0])), round: 1 };

const row = (values, length, what) => {
  if (!Array.isArray(values) || values.length !== length || !values.every((v) => Number.isFinite(v) && v >= 0))
    throw new Error(`${what}: ${length} numbers of 0 or more are needed`);
  return values;
};

/** The message preview_pace() takes. `slower`: everything that many times as dear, to ask how much room there is. */
export function message(board, { slower = 1 } = {}) {
  const p = board.prices;
  if (!p) throw new Error(`${board.key} was never measured: name a measured board to borrow from (--speed-of)`);
  if (!(slower > 0)) throw new Error('slower: a number above 0');
  const ns = (us) => us * 1000 * slower, ps = (us) => us * 1e6 * slower;
  return {
    kinds: KINDS.map((kind) => {
      const [each, px, line, part] = row(p.kinds?.[kind], 4, `${board.key} ${kind}`);
      return [ns(each), ps(px), ns(line), ps(part)];
    }),
    flush: (([each, px]) => [ns(each), ps(px)])(row(p.flush, 2, `${board.key} flush`)),
    frame: row(p.frame, 4, `${board.key} frame`).map(ns),
    counts: COUNTS.map((count) => ns(row([p.counts?.[count]], 1, `${board.key} ${count}`)[0])),
    round: Math.round(ns(p.round ?? 0)),
    strip: board.strip, rounding: board.rounding ?? 2, loop_ms: board.loop_ms ?? 16,
  };
}
