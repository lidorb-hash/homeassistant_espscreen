"""The simulator's boards and prices (tools/fit_prices.py, docs/SIMULATOR.md): prices that are known come back out of
measurements made with them, and the names of the drawings are the same in the firmware, the tool and the simulator."""
import random
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import fit_prices  # noqa: E402
import measure_board  # noqa: E402


def enum(name):
    text = (ROOT / 'components/speed_probe/draw_meter.h').read_text()
    body = re.sub(r'//[^\n]*', '', re.search(r'enum ' + name + r'\b[^{]*\{(.*?)\}', text, re.S)[1])
    return [word.strip().lower() for word in body.split(',') if word.strip()][:-1]


class Prices(unittest.TestCase):
    def test_one_set_of_names(self):
        script = (ROOT / 'simulator/prices.mjs').read_text()
        for name, here, there in (('Kind', fit_prices.KINDS, 'KINDS'), ('Count', fit_prices.COUNTS, 'COUNTS')):
            self.assertEqual(enum(name), list(here))
            self.assertEqual(re.findall(r"'(\w+)'", re.search(rf'export const {there} = \[(.*?)\]', script, re.S)[1]), list(here))

    def measured(self, noise=0.0):
        """Lines as the probe writes them, from a board whose prices we chose."""
        chance = random.Random(4)
        known = {0: [12, 0.02, 0.3, 0], 1: [30, 0.02, 0.9, 0.15], 2: [15, 0.11, 0.4, 0], 6: [40, 0.05, 3.5, 0]}
        flush, own, counts, idle = [20, 0.03], [180, 25, 6, 1.5], [0.8, 2.5, 30, 45, 60, 1.2], 700
        lines = ['begin', 'i esp32s3 240 2 480 480 100000 8000000', 'v 2026.11.1 9.6.0 v5.5.6 120', 'm psram_copy 1048576 20000']
        for page in ('s', 'w'):
            if page == 'w':
                lines.append('watch swipe 40 0')
            for i in range(40):
                kinds, drawn = [], 0
                for kind, prices in known.items():
                    if page == 's' and i % 4 != list(known).index(kind):
                        continue
                    n, px, rows = chance.randint(1, 9), chance.choice([256, 5000, 40000, 200000]), chance.randint(8, 480)
                    amounts = [n, px, rows, px // chance.randint(3, 30)]
                    us = round(fit_prices.cost(prices, amounts) * (1 + chance.uniform(-noise, noise)))
                    drawn += us
                    kinds.append(' '.join(map(str, [kind, *amounts, us])))
                flushes, pixels, draws = chance.randint(1, 8), chance.choice([2000, 60000, 230400]), sum(int(k.split()[1]) for k in kinds)
                flushed, work = round(fit_prices.cost(flush, [flushes, pixels])), [chance.randint(0, 20) for _ in counts]
                walked = chance.randint(5, 900)
                render = drawn + flushed + round(fit_prices.cost(own, [1, flushes, draws, walked]))
                head = f'{page} {i}'
                lines.append(f'{head} f {i * 30} {round(idle + fit_prices.cost(counts, work))} 1 0 {render} {flushed} {flushes} {pixels} ' + ' '.join(map(str, [*work, walked])))
                lines += [f'{head} k {k}' for k in kinds]
        for i, name in enumerate(('colour', 'width', 'place', 'make', 'words') * 4):
            work = [chance.randint(0, 200) for _ in counts]
            lines.append(f'o {name} 100 {round(fit_prices.cost(counts, work))} ' + ' '.join(map(str, work)))
        return known, flush, counts, idle, fit_prices.parse([*lines, 'end'])

    def test_known_prices_come_back(self):
        known, flush, counts, idle, measured = self.measured()
        prices = fit_prices.prices_of(measured)
        for kind, right in known.items():
            # The board's clock counts whole microseconds, so a price per drawing is known to half of one.
            for a, b, least in zip(prices['kinds'][fit_prices.KINDS[kind]], right, (0.5, 0.001, 0.02, 0.01)):
                self.assertAlmostEqual(a, b, delta=max(0.02 * b, least), msg=fit_prices.KINDS[kind])
        for a, b in zip([*prices['flush'], *prices['counts'].values(), prices['round']], [*flush, *counts, idle]):
            self.assertAlmostEqual(a, b, delta=max(0.03 * b, 0.005))
        self.assertEqual((measured['chip']['revision'], measured['chip']['lvgl'], measured['chip']['psram_mhz']), (2, '9.6.0', 120))
        self.assertIn('arc', prices['not_measured'])
        self.assertNotIn('label', prices['not_measured'])
        self.assertLess(fit_prices.judged(prices, measured['recorded'])['p95'], 0.02)

    def test_a_noisy_board_is_judged_as_one(self):
        *_, measured = self.measured(noise=0.15)
        off = fit_prices.judged(fit_prices.prices_of(measured), measured['recorded'])
        self.assertEqual(off['frames'], 40)
        self.assertGreater(off['p95'], 0.01)
        self.assertLess(off['middle'], 0.1)

    def test_an_interrupt_that_falls_in_half_of_them_costs_half(self):
        """A panel the chip feeds itself stops it for as long as a small drawing takes: the price is the middle of what
        was measured, not the lucky half of it."""
        price = fit_prices.fit([([n], n * 300 + (n * 300 if i % 2 else 0)) for i, n in enumerate([1, 1, 2, 2, 5, 5, 9, 9])])[0]
        self.assertAlmostEqual(price, 450, delta=10)

    def test_a_layer_pays_for_its_slower_memory(self):
        fill, layer = [1, 2000, 50, 0], [1, 2000, 0, 0]
        plain = [f's fill_{i} k 1 {i} {i * 2000} {i * 50} 0 {i * 300}' for i in range(1, 6)]
        heads = [f's fill_{i} f 1 1 1 0 {i * 300 + 200} 100 1 2000 0 0 0 0 0 0 0' for i in range(1, 6)]
        inside = ['s layer f 1 1 1 0 3800 100 1 2000 0 0 0 0 0 0 0', 's layer k 1 ' + ' '.join(map(str, [*fill, 3000])), 's layer k 13 ' + ' '.join(map(str, [*layer, 500]))]
        prices = fit_prices.prices_of(fit_prices.parse([*(x for pair in zip(heads, plain) for x in pair), *inside]))
        self.assertAlmostEqual(fit_prices.cost(prices['kinds']['fill_round'], fill), 300, delta=3)
        self.assertAlmostEqual(fit_prices.cost(prices['kinds']['layer'], layer), 500 + 2700, delta=30)

    def test_nobody_leaves_the_flash_mapped(self):
        """docs/PLUGINS.md, "Never leave the flash mapped": only the probe maps it, and lets go each time."""
        for path in sorted((ROOT / 'components').rglob('*')):
            if path.suffix not in ('.h', '.cpp', '.c', '.py'):
                continue
            text = path.read_text()
            maps, lets_go = len(re.findall(r'\b(?:esp_partition|spi_flash)_mmap\(', text)), len(re.findall(r'_munmap\(', text))
            with self.subTest(path=path.name):
                self.assertEqual((maps, path.parent.name if maps else ''), (lets_go, 'speed_probe' if maps else ''))

    def test_a_picture_too_large_for_the_board_is_left_out(self):
        self.assertEqual(fit_prices.parse(['s picture_96x96 skipped', '', 'end'])['scenes'], {})

    def test_a_price_is_never_below_nothing(self):
        self.assertTrue(all(p >= 0 for p in fit_prices.fit([([1, 100], 50), ([1, 900], 20), ([1, 5000], 5)])))

    def test_the_boards_are_up_to_date(self):
        done = subprocess.run([sys.executable, ROOT / 'tools/fit_prices.py', '--check'], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)


class Presets(unittest.TestCase):
    def test_a_board_reads_its_touch_chip_as_its_profile_says(self):
        boards = fit_prices.boards()
        self.assertEqual(boards['cyd']['touch'], {'every_ms': 20})
        self.assertEqual(boards['tab5']['touch'], {'every_ms': 100})
        self.assertEqual([key for key, board in boards.items() if 'touch' not in board], [])


class Flashing(unittest.TestCase):
    def test_a_profile_names_its_board_and_keeps_its_code(self):
        with mock.patch.object(measure_board.Path, 'write_text') as write:
            measure_board.profile('cyd')
        text = write.call_args[0][0]
        self.assertIn('!include cyd.yaml', text)
        self.assertNotIn('{key}', text)
        self.assertEqual(text.count('{'), text.count('}'))

    MINE = 'Chip type: ESP32\nMAC:                02:00:00:00:00:0A\n'

    def test_only_the_probe_is_heard(self):
        said = measure_board.LINE.search('\x1b[0;33m[W][probe:139]: probe m psram_copy 1048576 52520\x1b[0m\n')
        self.assertEqual(said[1], 'm psram_copy 1048576 52520')
        self.assertIsNone(measure_board.LINE.search('[W][component:446]: speed_probe took a long time for an operation (1347 ms)'))

    def test_only_the_board_that_was_named(self):
        with mock.patch.object(measure_board.subprocess, 'run', return_value=mock.Mock(stdout=self.MINE)):
            measure_board.is_the_board('/dev/x', '02:00:00:00:00:0a')
            with self.assertRaises(SystemExit):
                measure_board.is_the_board('/dev/x', '02:00:00:00:00:0b')
        with mock.patch.object(measure_board.subprocess, 'run', return_value=mock.Mock(stdout='no serial data received')):
            with self.assertRaises(SystemExit):
                measure_board.is_the_board('/dev/x', '02:00:00:00:00:0a')

    def test_a_port_alone_is_not_enough(self):
        with mock.patch.object(sys, 'argv', ['measure_board.py', 'flash', 'cyd', '--port', '/dev/x']), \
                mock.patch.object(measure_board.subprocess, 'run') as run:
            with self.assertRaises(SystemExit):
                measure_board.main()
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
