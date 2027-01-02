// The simulator's page: the same engine as the terminal's, run at the pace of the wall clock, with the mouse for a finger.
import { CONDITIONS } from '../conditions.mjs';
import { startScreen, summary, swipe } from '../engine.mjs';
import { PAGES, pagesFor } from '../pages.mjs';

const $ = (query) => document.querySelector(query), form = $('#setup'), fields = form.elements, glass = $('#glass'), strip = $('#strip'), note = $('#note');
const json = async (path) => (await fetch(path)).json();
const [boards, { profiles }] = await Promise.all([json('/simulator/boards.json'), json('/web/src/wasm/renderer.json')]);
const say = (text, wrong = false) => { note.textContent = text; note.classList.toggle('wrong', wrong); };
const options = (field, entries) => field.replaceChildren(...entries.map(([value, text]) => new Option(text, value)));
const measured = Object.keys(boards).filter((key) => boards[key].prices);

options(fields.board, Object.entries(boards).map(([key, b]) => [key, `${b.name}, ${b.inch}″${b.prices ? '' : ' (not measured)'}`]));
options(fields.pages, Object.entries(PAGES).map(([key, p]) => [key, p.name]));
options(fields.condition, Object.entries(CONDITIONS).map(([key, c]) => [key, c.name]));
options(fields.dpi, [...new Set(profiles.map((p) => p.dpi))].sort((a, b) => a - b).map((dpi) => [dpi, dpi]));
options(fields.speed, measured.length ? measured.map((key) => [key, `${boards[key].name} (${boards[key].chip})`]) : [['', 'No board was measured yet']]);

function preset() {
  const key = fields.board.value, b = boards[key];
  for (const name of ['width', 'height', 'columns', 'rows', 'dpi']) fields[name].value = b[name];
  const like = b.prices ? key : measured.find((other) => boards[other].chip === b.chip);
  if (like) fields.speed.value = like;
  fields.touch.value = b.touch?.every_ms ?? 20;
}
fields.board.addEventListener('change', preset);
fields.board.value = measured[0] ?? 'sensecapd1';
fields.pages.value = 'home';
preset();

async function firmware(key, dpi) {
  const own = profiles.find((p) => p.boards.includes(key)), profile = own?.dpi === dpi ? own : profiles.find((p) => p.dpi === dpi);
  const lite = profile.tier === 'lite' ? '_lite' : '';
  const { default: create } = await import(`/web/src/wasm/firmware_preview${lite}.js`);
  const bytes = async (path) => new Uint8Array(await (await fetch(path)).arrayBuffer());
  const [wasmBinary, pack] = await Promise.all([bytes(`/web/src/wasm/firmware_preview${lite}.wasm`), bytes(`/web/src/wasm/fonts/${profile.key}.bin`)]);
  const module = await create({ wasmBinary }), room = module.ccall('preview_fonts', 'number', ['string', 'number'], [profile.key, pack.length]);
  if (!room) throw new Error('The fonts of this density did not fit');
  module.HEAPU8.set(pack, room);
  return module;
}

let screen, turn = 0;
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const mine = ++turn, key = fields.board.value, lender = boards[fields.speed.value];
  screen = undefined;
  if (!lender) return say('No board was measured yet, so there is no speed to run at. See docs/SIMULATOR.md, "Measuring a board".', true);
  say('Starting…');
  try {
    const number = (name) => Number(fields[name].value), dpi = number('dpi');
    const grid = { columns: number('columns'), rows: number('rows') };
    const module = await firmware(key, dpi);
    if (mine !== turn) return;
    const made = startScreen(module, { board: { ...boards[key], key, prices: lender.prices }, glass: { ...grid, width: number('width'), height: number('height'), dpi },
      condition: CONDITIONS[fields.condition.value], slower: number('slower'), touch: { every_ms: number('touch') } });
    made.run(200).show(pagesFor(fields.pages.value, grid));
    [glass.width, glass.height] = [made.width, made.height];
    screen = made;
    say(fields.speed.value === key ? 'At the speed that was measured on this screen.' : `At the speed of ${lender.name}: this screen itself was not measured, or you chose another.`);
    play(mine, performance.now() - made.now());
  } catch (error) { say(String(error.message ?? error), true); }
});

function play(mine, began) {
  if (mine !== turn || !screen) return;
  try {
    const behind = performance.now() - began - screen.now();
    // A tab that was away, or a computer that cannot keep up, goes on from here and does not race to catch up.
    if (behind > 250) began += behind - 16;
    if (behind > 0) screen.run(Math.min(behind, 50));
    glass.getContext('2d').putImageData(new ImageData(screen.glass(), screen.width, screen.height), 0, 0);
    numbers();
  } catch (error) { say(String(error.message ?? error), true); return; }
  requestAnimationFrame(() => play(mine, began));
}

function numbers() {
  const from = Math.max(0, screen.now() - 5000), s = summary(screen.frames, { from }), last = screen.log.at(-1);
  const rows = [['Frames in 5 s', s.frames], ['Middle frame', `${s.work_ms.middle} ms`], ['Worst frame', `${s.work_ms.worst} ms`], ['Dearest', s.dearest[0]?.kind ?? 'nothing'], ['Last', last ? `${last.what}${last.op ? ` ${last.op}` : ''}` : 'nothing']];
  $('#numbers').replaceChildren(...rows.map(([name, value]) => { const box = document.createElement('div'), dt = document.createElement('dt'), dd = document.createElement('dd'); dt.textContent = name; dd.textContent = value; box.append(dt, dd); return box; }));
  const w = strip.width = strip.clientWidth, h = strip.height = strip.clientHeight, draw = strip.getContext('2d');
  // The page's own two colours, worked out for light or dark: a canvas does not know light-dark().
  const [mark, late] = ['.mark', '.late'].map((name) => getComputedStyle($(name)).color);
  for (const f of screen.frames.filter((frame) => frame.at / 1000 >= from)) {
    const ms = (f.own + f.layout + f.render) / 1000;
    draw.fillStyle = ms > 33 ? late : mark;
    const tall = Math.min(h, ms / 100 * h);
    draw.fillRect((f.at / 1000 - from) / 5000 * w, h - tall, 2, tall);
  }
  if (screen.frames.length > 5000) screen.frames.splice(0, 2500);
}

const place = (event) => { const box = glass.getBoundingClientRect(); return [(event.clientX - box.left) / box.width * screen.width, (event.clientY - box.top) / box.height * screen.height].map(Math.round); };
let held = false;
const finger = (event, down) => { if (screen) screen.module._preview_touch(...place(event), down); };
glass.addEventListener('pointerdown', (event) => { held = true; glass.setPointerCapture(event.pointerId); finger(event, 1); });
glass.addEventListener('pointermove', (event) => { if (held) finger(event, 1); });
for (const end of ['pointerup', 'pointercancel']) glass.addEventListener(end, (event) => { if (held) finger(event, 0); held = false; });
for (const button of document.querySelectorAll('[data-do]')) button.addEventListener('click', () => screen?.finger(swipe(button.dataset.do, screen.width, screen.height), 180));
