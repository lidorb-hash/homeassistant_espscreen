// The preview at a board's pace (pace.h, docs/SIMULATOR.md): the clock goes by what was drawn and by nothing else, and
// without prices the preview is the editor's as it always was.
import assert from 'node:assert/strict';
import createFirmware from './firmware.mjs';
import { connection, configure } from './test_protocol.mjs';
import { KINDS, COUNTS, message } from '../../simulator/prices.mjs';

const board = (each) => ({ key: 'x', strip: 8, prices: { kinds: Object.fromEntries(KINDS.map((k) => [k, [each, 0, 0, 0]])), flush: [0, 0], frame: [0, 0, 0, 0], counts: Object.fromEntries(COUNTS.map((c) => [c, 0])), round: 0 } });
const pace = (m, prices) => m.ccall('preview_pace', 'number', ['string'], [prices]);
const tiles = [{ entity: 'light.desk', name: 'Desk', state: 'on', slot: 0, a: { supported_color_modes: ['brightness'], brightness: 90 } }];

const m = await createFirmware({ board: 'sensecapd1' });
for (const wrong of ['', '{}', 'nonsense', JSON.stringify({ ...message(board(1)), strip: 0 }), JSON.stringify({ ...message(board(1)), kinds: [] })]) assert.equal(pace(m, wrong), 0, wrong.slice(0, 30));
assert.equal(pace(m, JSON.stringify(message(board(100)))), 1);
m._preview_time(0, 1789401840, 0);
assert.equal(m._preview_init(480, 480, 172, 2, 3), 1);
assert.equal(pace(m, JSON.stringify(message(board(1)))), 0, 'not once the display is there');
configure(connection(m), 'Pace', 1, tiles);
m._preview_run(500);
const frames = JSON.parse(m.ccall('preview_frames', 'string', [], []));
assert.ok(frames.length > 0);
for (const f of frames) {
  const drawn = f.kinds.reduce((sum, k) => sum + k[1], 0);
  assert.ok(Math.abs(f.render - drawn * 100) <= 1, `${drawn} drawings of 100 us: ${f.render}`);
  assert.equal(f.flush, 0);
}
assert.ok(m._preview_now() >= 500000);
assert.deepEqual(JSON.parse(m.ccall('preview_frames', 'string', [], [])), [], 'told once');

const plain = await createFirmware({ board: 'sensecapd1' });
assert.equal(plain._preview_init(480, 480, 172, 2, 3), 1);
configure(connection(plain), 'Plain', 1, tiles);
for (let ms = 20; ms < 1500; ms += 20) { plain._preview_time(ms, 1789401840, 0); plain._preview_render(); }
assert.equal(plain._preview_now(), 0, 'the editor knows no pace');
assert.ok(new Set(plain.HEAPU8.slice(plain._preview_frame(), plain._preview_frame() + 480 * 480 * 4)).size > 8, 'and draws');
console.log('a board\'s pace: ok');
