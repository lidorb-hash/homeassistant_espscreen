"""The boards of the simulator: what each is, and what drawing costs on those that were measured (docs/SIMULATOR.md).

    python3 tools/fit_prices.py            write simulator/boards.json
    python3 tools/fit_prices.py --check    say when it is out of date, and change nothing

A board's shape comes from screen_manager/app/boards.json and its own file, its prices from simulator/measured/<board>.jsonl
(tools/measure_board.py). Every kind of drawing gets four prices, each 0 or more: for the drawing itself, a pixel, a line
or letter, and a pixel of its dearer part. They are the ones with the least error over every size that was
measured, each size counting alike. Pages that were recorded on the board take no part in that: they are what the prices are judged by, and how far
off they are is written beside them. Proven by tests/test_simulator.py.
"""
import json
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import profiles  # noqa: E402

ROOT = profiles.ROOT
MEASURED, OUT = ROOT / 'simulator/measured', ROOT / 'simulator/boards.json'
# In the order of draw_meter.h (enum Kind, enum Count) and of simulator/prices.mjs.
KINDS = ('fill', 'fill_round', 'fill_mix', 'fill_grad', 'border', 'shadow', 'label', 'image', 'image_mix', 'image_turn',
         'arc', 'line', 'triangle', 'layer', 'vector', 'other', 'border_round')
LAYER = KINDS.index('layer')
COUNTS = ('styles', 'marks', 'texts', 'objects', 'layouts', 'events')
FRAME = ('at', 'step', 'rounds', 'layout', 'render', 'flush', 'flushes', 'pixels')


def least(rows, weights):
    """Prices of 0 or more for `rows` of (amounts, microseconds), by the least squares of the error times its weight."""
    size = len(rows[0][0])
    scaled = [([a * w for a in amounts], us * w) for (amounts, us), w in zip(rows, weights)]
    squares = [[sum(r[i] * r[j] for r, _ in scaled) for j in range(size)] for i in range(size)]
    target = [sum(r[i] * y for r, y in scaled) for i in range(size)]
    # Scaled to amounts of one size, so a price per pixel settles as soon as a price per drawing.
    unit = [squares[i][i] ** 0.5 or 1.0 for i in range(size)]
    x = [0.0] * size
    for _ in range(20000):
        moved = 0.0
        for i in range(size):
            if not squares[i][i]:
                continue
            rest = target[i] / unit[i] - sum(squares[i][j] / unit[i] / unit[j] * x[j] for j in range(size) if j != i)
            new = max(0.0, rest)
            moved, x[i] = max(moved, abs(new - x[i])), new
        if moved < 1e-10:
            break
    return [x[i] / unit[i] for i in range(size)]


def fit(rows, floor=5.0):
    """Prices of 0 or more for `rows` of (amounts, microseconds), with every size counting alike. `floor`: the
    microseconds under which a difference is the clock's and not the drawing's.

    What a drawing takes differs from one time to the next, most on a panel that the chip feeds itself: its interrupt
    falls into one and not into the other. Weighed by what was measured, the lucky ones would count most and every price
    come out too low, so a row is weighed by what it ought to take, which the prices before it say."""
    if not rows:
        return None
    prices = least(rows, [1 / (us + floor) for _, us in rows])
    for _ in range(12):
        prices = least(rows, [1 / (cost(prices, amounts) + floor) for amounts, _ in rows])
    return prices


def cost(prices, amounts):
    return sum(p * a for p, a in zip(prices, amounts))


def frame(words):
    numbers = list(map(int, words))
    counts = numbers[len(FRAME):]
    return {**dict(zip(FRAME, numbers)), 'counts': counts[:len(COUNTS)], 'walked': sum(counts[len(COUNTS):]), 'kinds': {}}


def parse(lines):
    """The probe's lines (components/speed_probe/speed_probe.h): the scenes, the counted work, and what was recorded."""
    scenes, objects, chip, recorded, name = {}, [], {}, {}, None
    for line in lines:
        words = line.split()
        if not words or words[-1] == 'skipped':
            continue  # a picture too large for a board without PSRAM
        if words[0] == 's' or words[0] == 'w':
            group = scenes if words[0] == 's' else recorded.setdefault(name, {})
            if words[2] == 'f':
                group[words[1]] = frame(words[3:])
            else:
                kind, *numbers = map(int, words[3:])
                group[words[1]]['kinds'][kind] = numbers
        elif words[0] == 'watch':
            name = words[1]
        elif words[0] == 'o':
            objects.append((list(map(int, words[4:])), int(words[3])))
        elif words[0] in 'mc':
            chip[words[1]] = [int(words[2]), int(words[3])]
        elif words[0] == 'i':
            chip |= {'chip': words[1], 'mhz': int(words[2]), 'revision': int(words[3])}
        elif words[0] == 'v':
            chip |= {'esphome': words[1], 'lvgl': words[2], 'idf': words[3], 'psram_mhz': int(words[4])}
    return {'scenes': scenes, 'objects': objects, 'chip': chip, 'recorded': recorded}


def rest_of(f):
    """LVGL's own way to the drawings of a frame, and what it grows with."""
    drawn = sum(k[4] for k in f['kinds'].values())
    return [1, f['flushes'], sum(k[0] for k in f['kinds'].values()), f['walked']], max(0, f['render'] - f['flush'] - drawn)


def prices_of(measured):
    # Drawn with the chip's caches empty, as a page is: the same thing again at once is up to a fifth cheaper on a CYD.
    frames = [f for name, f in measured['scenes'].items() if name.endswith('~cold')] or list(measured['scenes'].values())
    kinds, borrowed = {}, []
    plain = [f for f in frames if LAYER not in f['kinds']]
    for i, kind in enumerate(KINDS):
        rows = [(f['kinds'][i][:4], f['kinds'][i][4]) for f in plain if i in f['kinds']]
        if i == LAYER:
            # What is drawn into a layer goes to slower memory first, and takes up to ten times as long there. That is
            # the layer's doing, so what it takes too much is in the price of the layer and not in every other fill's.
            rows = [(f['kinds'][i][:4], f['kinds'][i][4] + sum(max(0, v[4] - cost(kinds[KINDS[k]], v)) for k, v in f['kinds'].items() if kinds.get(KINDS[k])))
                    for f in frames if i in f['kinds']]
        kinds[kind] = fit(rows)
        if not rows:
            borrowed.append(kind)
    for kind in borrowed:  # never drawn by a scene: as dear as a see-through fill, and said so
        kinds[kind] = list(kinds['fill_mix'] or [0, 0, 0, 0])
    counts = fit(measured['objects']) or [0.0] * len(COUNTS)
    idle = [max(0.0, f['step'] - cost(counts, f['counts'])) / max(1, f['rounds']) for f in frames]
    return {
        'kinds': {kind: [round(v, 6) for v in values] for kind, values in kinds.items()},
        'flush': [round(v, 6) for v in fit([([f['flushes'], f['pixels']], f['flush']) for f in frames])],
        'frame': [round(v, 3) for v in fit([rest_of(f) for f in frames])],
        'counts': dict(zip(COUNTS, (round(v, 4) for v in counts))),
        'round': round(statistics.median(idle), 1),
        'not_measured': borrowed,
    }


def predicted(prices, f):
    """The microseconds of a frame's drawing by the prices. What came before it, the layout, goes by the counts."""
    drawn = sum(cost(prices['kinds'][KINDS[k]], v) for k, v in f['kinds'].items())
    return drawn + cost(prices['flush'], [f['flushes'], f['pixels']]) + cost(prices['frame'], rest_of(f)[0])


def judged(prices, recorded):
    """How far the prices are off on pages that had no part in them: the middle frame, one in twenty, and the sum."""
    frames = [f for page in recorded.values() for f in page.values() if f['render'] > 1000]
    if not frames:
        return None
    off = sorted(abs(predicted(prices, f) / f['render'] - 1) for f in frames)
    total = sum(predicted(prices, f) for f in frames) / sum(f['render'] for f in frames) - 1
    return {'frames': len(frames), 'middle': round(off[len(off) // 2], 3), 'p95': round(off[int(len(off) * 0.95)], 3), 'sum': round(total, 3)}


def strips(size):
    """ESPHome's own steps (components/lvgl, buffer_size): a share of the glass becomes one of four buffers."""
    share = float(str(size).strip('"').rstrip('%')) / 100
    return 1 if share >= 0.75 else 2 if share >= 0.375 else 4 if share > 0.19 else 8


# How often a profile has its touch chip read.
TOUCH_EVERY = re.compile(r'^touchscreen:\n(?:[ #].*\n|\n)*?    update_interval: (\d+)ms', re.M)


def title(name, model):
    """A maker and a model, once each: some models begin with their maker's name."""
    return model if model.lower().startswith(name.lower()) else name if name.lower().endswith(model.lower()) else f'{name} {model}'


def boards():
    shapes = json.loads((ROOT / 'screen_manager/app/boards.json').read_text())
    made = {}
    for key, shape in sorted(shapes.items()):
        entry = ROOT / f'checkout/{key}.yaml'
        if shape.get('inks') or not entry.exists():
            continue  # paper is printed, not animated
        raw = profiles.raw_substitutions(entry)
        board = {k: shape[k] for k in ('chip', 'width', 'height', 'dpi', 'columns', 'rows')}
        board |= {'name': title(shape['catalog']['name'], shape['catalog']['model']), 'inch': shape['catalog']['inch'],
                  'touch_chip': shape['catalog'].get('touch'), 'strip': strips(raw['LVGL_BUFFER_SIZE'])}
        # A board with PSRAM builds its pages ahead and keeps them (docs/KEPT_PAGES.md): a swipe there is another thing.
        board['keeps_pages'] = any(re.search(r'^psram:', path.read_text(), re.M) for path in profiles.chain(entry))
        found = [m for path in profiles.chain(entry) if (m := TOUCH_EVERY.search(path.read_text()))]
        if found:
            board['touch'] = {'every_ms': int(found[0][1])}
        path = MEASURED / f'{key}.jsonl'
        if path.exists():
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            measured = parse([line for row in rows for line in row['lines']])
            board |= {'prices': prices_of(measured), 'speed': measured['chip'], 'measured': max(row['date'] for row in rows)}
            board['off'] = judged(board['prices'], measured['recorded'])
        made[key] = board
    return made


def main():
    text = json.dumps(boards(), indent=1, sort_keys=True, ensure_ascii=False) + '\n'
    if '--check' in sys.argv[1:]:
        if not OUT.exists() or OUT.read_text() != text:
            raise SystemExit('simulator/boards.json is out of date: run python3 tools/fit_prices.py')
        return
    OUT.write_text(text)
    made = json.loads(text)
    print(f'simulator/boards.json: {len(made)} boards, measured: {", ".join(k for k, b in made.items() if "prices" in b) or "none yet"}')


if __name__ == '__main__':
    main()
