// What a board recorded is read back as it was, and laid beside the simulator by the same sums (compare.mjs).
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { numbers, recorded } from './compare.mjs';

const folder = mkdtempSync(join(tmpdir(), 'simulator-')), file = join(folder, 'board.jsonl');
writeFileSync(file, [{ what: 'drawings', lines: ['begin', 's fill_1 f 0 1 1 1 1 1 1 1 0 0 0 0 0 0', 'end'] },
  { what: 'pages', lines: ['watch turn_home 2 0', 'w 0 f 210 3000 2 1000 9000 500 1 400 0 0 0 0 0 0', 'w 0 k 0 1 400 20 0 90', 'w 1 f 240 100 1 0 4000 500 1 100 0 0 0 0 0 0', 'watched turn_home'] },
].map((row) => JSON.stringify(row)).join('\n') + '\n');
const real = recorded(file);
rmSync(folder, { recursive: true });
assert.deepEqual(real, { turn_home: [{ at: 210000, step: 3000, layout: 1000, render: 9000, pixels: 400 }, { at: 240000, step: 100, layout: 0, render: 4000, pixels: 100 }] });
assert.deepEqual(numbers(real.turn_home), { frames: 2, draw_ms: { middle: 10, p95: 10, sum: 14 }, gap_ms: { middle: 30, p95: 30 }, pixels: 500 });
assert.deepEqual(numbers([]), { frames: 0, draw_ms: { middle: 0, p95: 0, sum: 0 }, gap_ms: { middle: 0, p95: 0 }, pixels: 0 });
console.log('simulator beside a board: ok');
