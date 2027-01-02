// The simulated screen on the real firmware, with a board whose prices we chose: what it says of time has to follow from
// them. Needs the built preview (web/wasm/build.sh).
import assert from 'node:assert/strict';
import createFirmware from '../web/wasm/firmware.mjs';
import { CONDITIONS } from './conditions.mjs';
import { PAGES } from './pages.mjs';
import { COUNTS, KINDS } from './prices.mjs';
import { SCENARIOS, play } from './scenarios.mjs';

const prices = (px) => ({ kinds: Object.fromEntries(KINDS.map((k) => [k, [10, px, 0.5, px]])), flush: [20, px / 2], frame: [200, 20, 5], counts: Object.fromEntries(COUNTS.map((c) => [c, 1])), round: 300 });
const board = (px = 0.02) => ({ key: 'sensecapd1', width: 480, height: 480, dpi: 172, columns: 2, rows: 3, strip: 8, prices: prices(px) });
const go = async (setup) => play(await createFirmware({ board: 'sensecapd1' }), { board: board(), condition: CONDITIONS.good, ...setup });

const fast = await go({ scenario: 'swipe' }), slow = await go({ scenario: 'swipe', slower: 4 });
assert.ok(fast.result.frames > 10, 'a swipe moves');
assert.ok(slow.result.work_ms.worst > fast.result.work_ms.worst * 2.5, 'dearer drawing, longer frames');
assert.ok(slow.result.frames < fast.result.frames, 'and fewer of them in the same time');
for (const f of fast.screen.frames) {
  const drawn = f.kinds.reduce((sum, k) => sum + k[5], 0);
  assert.ok(f.render + 2 >= drawn + f.flush, 'a frame holds its drawings and its way to the glass');
  assert.ok(f.pixels >= 1 && f.flushes >= 1);
}
fast.screen.frames.slice(1).forEach((f, i) => assert.ok(f.at >= fast.screen.frames[i].at, 'time goes on'));
// A strip is an eighth of the glass: a whole page takes eight of them or more.
assert.ok(fast.screen.frames.some((f) => f.flushes >= 8));

const again = await go({ scenario: 'swipe' });
assert.deepEqual(again.screen.frames, fast.screen.frames, 'the same run twice is the same to the microsecond');
assert.deepEqual(again.screen.glass(), fast.screen.glass());
assert.ok(new Set(fast.screen.glass()).size > 8, 'there is a picture');

const good = (await go({ scenario: 'tap' })).result, late = (await go({ scenario: 'tap', condition: CONDITIONS.busy })).result;
assert.ok(good.asked_ms !== null && good.answered_ms < 400, 'Home Assistant is asked and answers');
assert.ok(late.answered_ms >= 3000, 'late is late');
assert.ok(late.seen_ms < 300, 'the tile answers the finger all the same');
assert.equal((await go({ scenario: 'tap', condition: CONDITIONS.silent })).result.answered_ms, null);

for (const pages of Object.keys(PAGES)) for (const scenario of Object.keys(SCENARIOS)) {
  const { screen, result } = await go({ pages, scenario, condition: CONDITIONS.slow });
  assert.ok(screen.log.some((line) => line.op === 'commit'), `${pages}, ${scenario}: the pages came in`);
  assert.ok(Number.isFinite(result.work_ms.worst));
}
await assert.rejects(go({ glass: { columns: 0 } }));
console.log('simulator engine: ok');
