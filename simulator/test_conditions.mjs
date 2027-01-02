// The connection and the house of a simulated screen, without the firmware.
import assert from 'node:assert/strict';
import { becomes, line, CONDITIONS } from './conditions.mjs';
import { KINDS, COUNTS, message } from './prices.mjs';

const times = (setup, seed = 1) => { const l = line(setup, seed); return Array.from({ length: 40 }, (_, i) => l.send(i * 100, 400)); };
for (const [key, setup] of Object.entries(CONDITIONS)) {
  const came = times(setup);
  assert.deepEqual(came, times(setup), `${key}: the same seed, the same times`);
  came.forEach((ms, i) => { assert.ok(ms >= i * 100 + setup.latency_ms, `${key}: never early`); assert.ok(!i || ms >= came[i - 1], `${key}: in order`); });
}
const thin = line({ kbytes_s: 10 });
assert.equal(thin.send(0, 1000), 100); assert.equal(thin.send(0, 1000), 200, 'what follows waits for the line');
const gone = line({ away: { every_ms: 1000, for_ms: 400 } });
assert.equal(gone.send(500, 0), 500); assert.equal(gone.send(700, 0), 1000, 'sent while it is away, there when it is back');

assert.equal(becomes('light.toggle', {}, { state: 'on' }).state, 'off');
assert.equal(becomes('light.turn_on', { brightness: '90' }, { state: 'off', a: {} }).a.brightness, 90);
assert.equal(becomes('cover.set_cover_position', { position: 0 }, { state: 'open' }).state, 'closed');
assert.equal(becomes('script.turn_on', {}, { state: 'off' }), null);

const prices = { kinds: Object.fromEntries(KINDS.map((k) => [k, [1, 0.01, 0.1, 0]])), flush: [5, 0.02], frame: [100, 10, 1, 0.5], counts: Object.fromEntries(COUNTS.map((c) => [c, 0.5])), round: 50 };
const said = message({ key: 'x', strip: 8, prices });
assert.deepEqual(said.kinds[0], [1000, 10000, 100, 0]); assert.equal(said.counts.length, COUNTS.length);
assert.equal(message({ key: 'x', strip: 8, prices }, { slower: 2 }).flush[0], 10000);
assert.throws(() => message({ key: 'x' }), /never measured/);
assert.throws(() => message({ key: 'x', prices: { ...prices, kinds: {} } }), /4 numbers/);
console.log('simulator conditions: ok');
