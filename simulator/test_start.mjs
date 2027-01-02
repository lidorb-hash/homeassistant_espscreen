// The way from a screen that was just switched on to its first page, step by step (scenarios.mjs, "start"). Needs the
// built preview (web/wasm/build.sh).
import assert from 'node:assert/strict';
import createFirmware from '../web/wasm/firmware.mjs';
import { CONDITIONS } from './conditions.mjs';
import { COUNTS, KINDS } from './prices.mjs';
import { play, startAt } from './scenarios.mjs';

const prices = (px) => ({ kinds: Object.fromEntries(KINDS.map((k) => [k, [10, px, 0.5, px]])), flush: [20, px / 2], frame: [200, 20, 5, 1], counts: Object.fromEntries(COUNTS.map((c) => [c, 1])), round: 300 });
const go = async (scenario, px = 0.02) => play(await createFirmware({ board: 'sensecapd1' }), { scenario, condition: CONDITIONS.good,
  board: { key: 'sensecapd1', width: 480, height: 480, dpi: 172, columns: 2, rows: 3, strip: 8, keeps_pages: true, prices: prices(px) } });

const { screen, result } = await go('start');
assert.deepEqual(Object.keys(result.steps), ['network', 'address', 'home_assistant', 'tessera', 'tiles', 'pages']);
for (const [name, step] of Object.entries(result.steps)) assert.ok(step.frames > 0, `${name}: something is drawn`);
assert.ok(screen.layout().cards.length === 6, 'the first page stands at the end');

// A start that stops at a step says another thing than the next one does: each is on the glass for itself.
const seen = new Set();
for (let step = 0; step < 4; ++step) {
  const { startScreen } = await import('./engine.mjs');
  const one = startScreen(await createFirmware({ board: 'sensecapd1' }), { board: screen.board });
  startAt(one.module, { step });
  one.run(700);
  seen.add(Buffer.from(one.glass()).toString('base64'));
}
assert.equal(seen.size, 4, 'four steps, four pictures');

const dear = (await go('start', 0.2)).result;
assert.ok(dear.steps.tiles.work_ms.worst > result.steps.tiles.work_ms.worst * 2, 'dearer drawing, longer frames');
// Any other scenario begins with its pages there, as it did.
assert.ok((await go('rest')).screen.log.some((line) => line.op === 'commit'));
console.log('simulated start ok');
