// What is done to a simulated screen, and what is asked of it: each scenario says in the board's own time how it went
// (docs/SIMULATOR.md, "Scenarios"). Proven by simulator/test_engine.mjs.
import { startScreen, summary } from './engine.mjs';
import { pagesFor } from './pages.mjs';

const round = (ms) => Math.round(ms * 10) / 10;
const since = (screen, what, from) => { const found = screen.log.find((line) => line.what === what && line.at >= from); return found ? round(found.at - from) : null; };
// The middle of the first tile that a finger can press, as the firmware laid it out.
function firstTile(screen) {
  const layout = screen.layout(), card = layout.objects.find((o) => o.id === layout.cards[0].object);
  return [Math.round((card.x1 + card.x2) / 2), Math.round(card.y1 + (card.y2 - card.y1) / 4)];
}

function thereAndBack(screen, turn) {
  const from = screen.now(), home = screen.page();
  for (const on of [true, false]) {
    const before = screen.page();
    turn(on);
    screen.run(1200);
    if (screen.page() === before) throw new Error(`The page did not turn ${on ? 'on' : 'back'}`);
  }
  if (screen.page() !== home) throw new Error('The way back ended on another page');
  // The other page is the first frame that fills much of the glass: when it stood there, from the finger on.
  const first = screen.frames.find((f) => f.at / 1000 > from && f.pixels > screen.width * screen.height / 3);
  return { ...summary(screen.frames, { from }), first_ms: first ? round((first.at + first.layout + first.render) / 1000 - from) : null };
}

export const SCENARIOS = {
  open: { name: 'The pages come in', run(screen) {
    const all = screen.log.filter((line) => line.op === 'commit')[0];
    return { ...summary(screen.frames), ready_ms: all ? round(all.at) : null };
  } },
  turn: { name: 'To the next page and back, by the page buttons', run: (screen) => thereAndBack(screen, (on) => screen.touch([screen.arrows()[on ? 1 : 0]], 80)) },
  swipe: { name: 'Swipe to the next page and back', run: (screen) => thereAndBack(screen, (on) => screen.swipe(on ? 'left' : 'right')) },
  tap: { name: 'Tap a lamp and wait for it', run(screen) {
    const [x, y] = firstTile(screen), from = screen.now();
    screen.tap(x, y).run(15000);
    const first = screen.frames.find((f) => f.at / 1000 >= from);
    return { ...summary(screen.frames, { from, until: from + 1500 }), seen_ms: first ? round((first.at + first.layout + first.render) / 1000 - from) : null,
      asked_ms: since(screen, 'asked', from), answered_ms: since(screen, 'answered', from) };
  } },
  rest: { name: 'Nobody touches it', run(screen) {
    const from = screen.now();
    screen.run(5000);
    return summary(screen.frames, { from });
  } },
};

/** One scenario on a fresh screen. `settle`: how long the pages get to come in before it begins. */
export function play(module, { scenario = 'turn', pages = 'home', settle = 20000, ...setup }) {
  const plan = SCENARIOS[scenario];
  if (!plan) throw new Error(`No scenario called ${scenario}: ${Object.keys(SCENARIOS).join(', ')}`);
  const screen = startScreen(module, setup);
  screen.run(200).show(pagesFor(pages, { ...setup.board, ...setup.glass }));
  const until = screen.now() + settle;
  while (!screen.log.some((line) => line.op === 'commit') && screen.now() < until) screen.run(100);
  // The pages built ahead, and the cover over them that stays until the data after a layout had its time (SETTLE_MAX_MS).
  screen.run(setup.board.keeps_pages ? 6000 : 1500);
  return { screen, result: plan.run(screen) };
}
