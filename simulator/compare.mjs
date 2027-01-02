// The simulator beside the real screen: the same pages, turned the same way, by the same numbers of both
// (docs/SIMULATOR.md, "How far to trust it"). The real ones are what tools/measure_board.py recorded.
// Proven by simulator/test_compare.mjs.
import { readFileSync } from 'node:fs';
import { PAGES } from './pages.mjs';
import { play } from './scenarios.mjs';

/** What was recorded on a board, by name: each frame's start, drawing, wait and pixels, in microseconds. */
export function recorded(file) {
  const found = {};
  for (const row of readFileSync(file, 'utf8').split('\n').filter(Boolean).map((line) => JSON.parse(line)).filter((row) => row.what === 'pages')) {
    let name;
    for (const words of row.lines.map((line) => line.split(' '))) {
      if (words[0] === 'watch') found[name = words[1]] = [];
      else if (words[0] === 'w' && words[2] === 'f') {
        const [at, step, , layout, render, , , pixels] = words.slice(3).map(Number);
        found[name].push({ at: at * 1000, step, layout, render, pixels });
      }
    }
  }
  return found;
}

const at = (sorted, share) => sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * share))] ?? 0;
const ms = (us) => Math.round(us / 100) / 10;
/** The frames of two turns in numbers a person can lay side by side. */
export function numbers(frames) {
  const draw = frames.map((f) => f.layout + f.render).sort((a, b) => a - b), gap = frames.slice(1).map((f, i) => f.at - frames[i].at).sort((a, b) => a - b);
  return { frames: frames.length, draw_ms: { middle: ms(at(draw, 0.5)), p95: ms(at(draw, 0.95)), sum: ms(draw.reduce((a, b) => a + b, 0)) },
    gap_ms: { middle: ms(at(gap, 0.5)), p95: ms(at(gap, 0.95)) }, pixels: frames.reduce((sum, f) => sum + f.pixels, 0) };
}

/** Every set of pages that was recorded on `board`, real and simulated. `create`: makes a fresh firmware for it. */
export async function compare(board, real, create) {
  const all = {};
  for (const pages of Object.keys(PAGES).filter((name) => real[`turn_${name}`])) {
    const { screen } = play(await create(), { board, pages, scenario: 'turn' });
    const from = screen.log.find((line) => line.what === 'finger down').at;
    all[pages] = { real: numbers(real[`turn_${pages}`]), simulated: numbers(screen.frames.filter((f) => f.at / 1000 >= from)) };
  }
  return all;
}
