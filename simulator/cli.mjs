#!/usr/bin/env node
// The simulator from a terminal (docs/SIMULATOR.md):
//
//   node simulator/cli.mjs boards                                     what there is, and which were measured
//   node simulator/cli.mjs run --board sensecapd1 --scenario swipe    one run, as JSON
//   node simulator/cli.mjs run --board all --scenario swipe           every measured board
//   node simulator/cli.mjs compare --board cyd                         the simulator beside what that real board did
//   node simulator/cli.mjs ui                                         the page to try it by hand, on this computer alone
//
// --pages home  --condition slow  --size 800x480  --dpi 170  --grid 3x3  --speed-of sensecapd1  --slower 1.5
// --touch-ms 50  --seed 1  --frames (every frame too)  --picture glass.ppm  --most-ms 50 (fails when the worst frame takes longer)
import { readFileSync, writeFileSync } from 'node:fs';
import { parseArgs } from 'node:util';
import { CONDITIONS } from './conditions.mjs';
import { PAGES, messages, pagesFor } from './pages.mjs';
import { startScreen } from './engine.mjs';
import { FREE } from './prices.mjs';
import { SCENARIOS, play } from './scenarios.mjs';

const boards = JSON.parse(readFileSync(new URL('./boards.json', import.meta.url), 'utf8'));
const text = { type: 'string' };
const { positionals: [what = 'help'], values: o } = parseArgs({ allowPositionals: true, options: { board: text, scenario: text, pages: text, condition: text, size: text, dpi: text, grid: text,
  'speed-of': text, slower: text, 'touch-ms': text, seed: text, frames: { type: 'boolean' }, picture: text, 'most-ms': text, port: text } });
const stop = (why) => { console.error(why); process.exit(2); };
const pair = (value, name) => { const found = /^(\d+)x(\d+)$/.exec(value); return found ? found.slice(1).map(Number) : stop(`--${name}: as in 800x480`); };
const amount = (value, name) => { const n = Number(value); return Number.isFinite(n) && n > 0 ? n : stop(`--${name}: a number above 0`); };

if (what === 'boards') {
  for (const [key, b] of Object.entries(boards)) console.log(`${key.padEnd(18)} ${b.chip.padEnd(9)} ${`${b.width}x${b.height}`.padEnd(9)} ${String(b.dpi).padEnd(4)} ${b.prices ? `measured ${b.measured}` : 'not measured'}`);
} else if (what === 'pages') {
  // For tools/measure_board.py, which puts the same pages on a real screen and presses the same buttons: where those
  // are is asked of the firmware itself, for which no speed has to be known.
  const own = boards[o.board] ?? stop(`--board: one of ${Object.keys(boards).join(', ')}`);
  const { default: createFirmware } = await import('../web/wasm/firmware.mjs');
  const pages = pagesFor(o.pages ?? 'home', own), screen = startScreen(await createFirmware({ board: o.board }), { board: { ...own, key: o.board, prices: FREE } });
  screen.run(200).show(pages).run(8000);
  console.log(JSON.stringify({ messages: messages(pages, own), arrows: screen.arrows().reverse() }));
} else if (what === 'compare') {
  const own = boards[o.board] ?? stop(`--board: one of ${Object.keys(boards).join(', ')}`);
  if (!own.prices) stop(`${o.board} was not measured (tools/measure_board.py)`);
  const { compare, recorded } = await import('./compare.mjs');
  const { default: createFirmware } = await import('../web/wasm/firmware.mjs');
  const real = recorded(new URL(`./measured/${o.board}.jsonl`, import.meta.url));
  console.log(JSON.stringify(await compare({ ...own, key: o.board }, real, () => createFirmware({ board: o.board })), null, 1));
} else if (what === 'ui') {
  const { serve } = await import('./serve.mjs');
  const server = await serve(o.port ? amount(o.port, 'port') : 8123).catch((error) => stop(`${error.message}; choose another with --port`));
  console.log(`The simulator: http://127.0.0.1:${server.address().port}`);
} else if (what === 'run') {
  const asked = o.board === 'all' ? Object.keys(boards).filter((key) => boards[key].prices) : [o.board];
  if (!asked.length) stop('No board was measured yet (tools/measure_board.py)');
  const condition = CONDITIONS[o.condition ?? 'good'] ?? stop(`--condition: ${Object.keys(CONDITIONS).join(', ')}`);
  if (o.scenario && !SCENARIOS[o.scenario]) stop(`--scenario: ${Object.keys(SCENARIOS).join(', ')}`);
  if (o.pages && !PAGES[o.pages]) stop(`--pages: ${Object.keys(PAGES).join(', ')}`);
  const { default: createFirmware } = await import('../web/wasm/firmware.mjs');
  let failed = false;
  for (const key of asked) {
    const own = boards[key] ?? stop(`--board: one of ${Object.keys(boards).join(', ')}`);
    const lender = o['speed-of'] ? boards[o['speed-of']] ?? stop('--speed-of: no such board') : own;
    if (!lender.prices) stop(`${key} was not measured: name a measured board with --speed-of`);
    const board = { ...own, key, prices: lender.prices }, glass = {};
    if (o.size) [glass.width, glass.height] = pair(o.size, 'size');
    if (o.grid) [glass.columns, glass.rows] = pair(o.grid, 'grid');
    if (o.dpi) glass.dpi = amount(o.dpi, 'dpi');
    const { screen, result } = play(await createFirmware({ board: o.dpi ? undefined : key }), { board, glass, condition, scenario: o.scenario, pages: o.pages,
      slower: o.slower ? amount(o.slower, 'slower') : 1, touch: o['touch-ms'] ? { every_ms: amount(o['touch-ms'], 'touch-ms') } : {}, seed: Number(o.seed ?? 1) });
    const late = o['most-ms'] && result.work_ms.worst > amount(o['most-ms'], 'most-ms');
    failed ||= Boolean(late);
    console.log(JSON.stringify({ board: key, speed_of: o['speed-of'] ?? key, prices_off: lender.off ?? null, scenario: o.scenario ?? 'turn', pages: o.pages ?? 'home', condition: o.condition ?? 'good',
      ...result, ...(late ? { failed: `a frame took ${result.work_ms.worst} ms, ${o['most-ms']} is the most` } : {}), ...(o.frames ? { every_frame: screen.frames, log: screen.log } : {}) }));
    if (o.picture) {
      const rgba = screen.glass(), rgb = Buffer.alloc(screen.width * screen.height * 3);
      for (let i = 0, j = 0; i < rgba.length; i += 4) { rgb[j++] = rgba[i]; rgb[j++] = rgba[i + 1]; rgb[j++] = rgba[i + 2]; }
      writeFileSync(o.picture, Buffer.concat([Buffer.from(`P6\n${screen.width} ${screen.height}\n255\n`), rgb]));
    }
  }
  process.exit(failed ? 1 : 0);
} else {
  console.log(readFileSync(new URL(import.meta.url), 'utf8').split('\n').filter((line) => line.startsWith('//')).map((line) => line.slice(3)).join('\n'));
}
