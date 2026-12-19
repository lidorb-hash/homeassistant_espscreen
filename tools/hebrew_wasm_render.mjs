// Run the rebuilt firmware's actual WebAssembly renderer for both confirmed board profiles, without Vue or HA.
import assert from 'node:assert/strict';
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import createModule from '../web/src/wasm/firmware_preview.js';
import { connection, configure } from '../web/wasm/test_protocol.mjs';
const boards = JSON.parse(readFileSync(new URL('../screen_manager/app/boards.json', import.meta.url)));
const wasmBinary = readFileSync(new URL('../web/src/wasm/firmware_preview.wasm', import.meta.url));
const output = 'hebrew-firmware-frames';
mkdirSync(output, { recursive: true });
const examples = ['שלום', 'מזגן AC 2', 'דוד (12:30)', '24.5°C', 'מחיר 120 ₪', 'טמפרטורה'];
async function draw(board, names) {
  const { width, height, columns, rows, dpi } = board;
  const mod = await createModule({ wasmBinary });
  assert.equal(mod._preview_init(width, height, dpi, columns, rows), 1);
  assert.equal(mod.ccall('preview_language', 'number', ['string'], ['he']), 1, 'the compiled renderer has a Hebrew table');
  configure(connection(mod), 'מסך בדיקה', 1, names.map((name, slot) => ({
    entity: 'switch.bench_' + slot, name, state: 'on', a: {}, o: { name_scroll: 'off' }, slot
  })));
  for (let i = 1; i <= 12; i++) { mod._preview_time(i * 64, 1789401840, 7200); mod._preview_render(); }
  const layout = JSON.parse(mod.ccall('preview_layout', 'string', [], []));
  const ptr = mod._preview_frame();
  return { layout, frame: Buffer.from(mod.HEAPU8.slice(ptr, ptr + width * height * 4)) };
}
for (const key of ['guition', 'jc8012p4a1v3']) {
  const board = boards[key];
  const { width, height } = board;
  const result = await draw(board, examples);
  const objects = result.layout.objects.filter(o => o.type === 'label' && !o.icon);
  writeFileSync(output + '/' + key + '.rgba', result.frame);
  writeFileSync(output + '/' + key + '.json', JSON.stringify({ width, height, labels: objects }, null, 2));
  const plain = objects.find(o => o.text === 'שלום');
  assert.ok(plain, key + ': Hebrew label retains its logical Unicode string');
  assert.ok(objects.some(o => o.text === 'מזגן AC 2'), key + ': a short mixed label is preserved intact');
  assert.ok(plain.x1 >= 0 && plain.x2 < width && plain.y1 >= 0 && plain.y2 < height, 'Hebrew label lies inside the framebuffer');
  const missing = await draw(board, [String.fromCodePoint(0xFFFFE).repeat(4), ...examples.slice(1)]);
  // Compare the same label area, not the entire frame, against four unmapped characters.
  let changed = 0;
  for (let y = plain.y1; y <= plain.y2; y++) for (let x = plain.x1; x <= plain.x2; x++) {
    const p = (y * width + x) * 4;
    if (result.frame[p] !== missing.frame[p] || result.frame[p+1] !== missing.frame[p+1] || result.frame[p+2] !== missing.frame[p+2]) changed++;
  }
  assert.ok(changed > 10, key + ': Hebrew glyph ink differs from missing-glyph boxes');
  writeFileSync(output + '/' + key + '.rgba', result.frame);
  writeFileSync(output + '/' + key + '.json', JSON.stringify({ width, height, changed, labels: objects }, null, 2));
  console.log('PASS', key, width + 'x' + height, changed + ' distinct Hebrew label pixels');
}
