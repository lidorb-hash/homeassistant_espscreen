"""Measure a board: build its own firmware with the speed probe beside it, run it, and keep what it says
(docs/SIMULATOR.md, "Measuring a board").

    python3 tools/measure_board.py build cyd                       the firmware, in checkout/.esphome
    python3 tools/measure_board.py flash cyd --port /dev/cu.… --mac aa:bb:…   onto that one board, and no other
    python3 tools/measure_board.py read cyd --port /dev/cu.…       restart it, and read the chip and every drawing
    python3 tools/measure_board.py read cyd --address 192.…        the same over Wi-Fi, from the screen's log
    python3 tools/measure_board.py pages cyd --address 192.…       real pages and swipes, frame by frame

What is read goes to simulator/measured/<board>.jsonl as it came, one line of the probe each. tools/fit_prices.py makes
the board's prices of it. A measuring firmware is a screen of its own, named measure-<board>, with the secrets of
checkout/secrets.yaml: put a screen that is in use back afterwards by installing its own YAML again.

ESPHOME names the esphome command (default: esphome). Flashing takes a port by name and the
board's own address, always.
"""
import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import profiles  # noqa: E402

ROOT = profiles.ROOT
OUT = ROOT / 'simulator/measured'
# The probe's own word, as its log line begins; "speed_probe took a long time" is ESPHome's.
LINE = re.compile(r'\]:\s*probe (.*?)(?:\x1b\[0m)?\s*$')
ESPHOME = os.environ.get('ESPHOME', 'esphome')

PROFILE = '''# Written by tools/measure_board.py: the firmware of this board with the speed probe beside it.
substitutions:
  DEVICE_NAME: "measure-{key}"
  DEVICE_FRIENDLY_NAME: "Measure {key}"

packages:
  screen: !include {key}.yaml

external_components:
  - source:
      type: local
      path: ../components
    components: [speed_probe]

esphome:
  includes:
    - <esphome/components/smart_display/test_finger.h>

speed_probe:
  starts_after: 25s

api:
  actions:
    - action: speed_measure
      then:
        - lambda: 'speed_probe::global_probe->measure();'
    - action: speed_record
      variables:
        name: string
        ms: int
      then:
        - lambda: 'speed_probe::global_probe->record(name, ms);'
    # The finger from afar wants Debug mode, whose log lines would be measured too: on for the start of it alone.
    # The glass itself is heard no more from here on: a hand on it, or a touch layer that never lets go, would open the
    # settings over the pages and keep every tap from afar from being one.
    # A fresh board with resistive glass opens its touch calibration over everything: the pages have to be seen.
    - action: speed_ready
      then:
        - lambda: |-
            screen_standby::the().wake(millis());
            const auto nobody = [](lv_indev_t *, lv_indev_data_t *data) { data->state = LV_INDEV_STATE_RELEASED; };
            id(ts_touch).disable_loop();
            if (test_finger::panel_read) test_finger::panel_read = nobody;
            else if (auto *input = lv_indev_get_next(nullptr)) lv_indev_set_read_cb(input, nobody);
            runtime_tiles::touch_input::released();
            if (settings_screen::visible()) settings_screen::close();
            if (!screen_calibration::active || !screen_calibration::home) return;
            screen_calibration::active = false;
            if (screen_calibration::isolation) screen_calibration::isolation(false);
            lv_screen_load(screen_calibration::home);
    # In the glass's own coordinates. The panel may be built in turned or mirrored, so the way back is read off the way
    # there: each axis of the glass is one of the panel, forwards or backwards.
    - action: speed_finger
      variables:
        x: int
        y: int
        to_x: int
        to_y: int
        ms: int
      then:
        - lambda: |-
            int ox = 0, oy = 0, ax = 1, ay = 0, bx = 0, by = 1;
            runtime_tiles::touch_input::screen_point(ox, oy);
            runtime_tiles::touch_input::screen_point(ax, ay);
            runtime_tiles::touch_input::screen_point(bx, by);
            const auto panel = [&](int sx, int sy) {
              return lv_point_t{(ax - ox) * (sx - ox) + (ay - oy) * (sy - oy), (bx - ox) * (sx - ox) + (by - oy) * (sy - oy)};
            };
            const lv_point_t from = panel(x, y), to = panel(to_x, to_y);
            const auto was = settings_screen::debug_mode;
            settings_screen::debug_mode = 1;
            test_finger::touch(from.x, from.y, to.x, to.y, ms);
            settings_screen::debug_mode = was;
            lv_point_t at{x, y};
            lv_obj_t *on = nullptr;
            const char *where = "nothing";
            for (auto [layer, name] : {std::pair{lv_layer_sys(), "the system layer"}, {lv_layer_top(), "the top layer"}, {lv_screen_active(), "the page"}})
              if (!on && (on = lv_indev_search_obj(layer, &at))) where = name;
            lv_area_t box{};
            if (on) lv_obj_get_coords(on, &box);
            ESP_LOGW("finger", "down on %s: %d,%d to %d,%d", where, (int) box.x1, (int) box.y1, (int) box.x2, (int) box.y2);
'''


def profile(key):
    path = ROOT / f'checkout/measure-{key}.yaml'
    path.write_text(PROFILE.replace('{key}', key))
    return path


def keep(key, what, lines):
    """One measurement into the board's file, in place of an older one of the same name."""
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f'{key}.jsonl'
    kept = [row for row in map(json.loads, path.read_text().splitlines())] if path.exists() else []
    kept = [row for row in kept if row['what'] != what]
    kept.append({'what': what, 'date': time.strftime('%Y-%m-%d'), 'lines': lines})
    path.write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in kept))
    print(f'{path.relative_to(ROOT)}: {what}, {len(lines)} lines')


def read_serial(port, baud, seconds, ends):
    import serial

    link = serial.Serial()
    link.port, link.baudrate, link.timeout = port, baud, 1
    link.dtr = link.rts = False
    link.open()
    # A pulse on the chip's reset line, as esptool gives it: a measurement begins at a fresh start.
    link.rts = True
    time.sleep(0.1)
    link.rts = False
    found, until = [], time.monotonic() + seconds
    while time.monotonic() < until:
        text = link.readline().decode(errors='replace')
        if match := LINE.search(text):
            if match[1] == 'begin' and found:
                raise SystemExit('The board started again halfway: ask it why before you measure on (its log tells of a crash)')
            found.append(match[1])
            if match[1] == ends:
                return found
    raise SystemExit(f'No "{ends}" within {seconds} s; {len(found)} lines of the probe came')


async def read_air(address, key, run, ends, seconds):
    """The probe's lines from the screen's own log, while `run(client)` asks for them."""
    from aioesphomeapi import APIClient, LogLevel

    client = APIClient(address, 6053, None, noise_psk=key)
    await client.connect(login=True)
    found, done = [], asyncio.Event()

    def on_log(message):
        for text in message.message.decode(errors='replace').splitlines():
            if match := LINE.search(text):
                found.append(match[1])
                if match[1] == ends:
                    done.set()

    client.subscribe_logs(on_log, log_level=LogLevel.LOG_LEVEL_INFO)
    try:
        await run(client)
        await asyncio.wait_for(done.wait(), seconds)
    finally:
        await client.disconnect()
    return found


async def ask(client, name, data):
    _, services = await client.list_entities_services()
    service = next(s for s in services if s.name == name)
    await client.execute_service(service, data)


class Talk:
    """The app's side of the page protocol, as far as a layout needs it (docs/PAGES.md, "The protocol")."""

    def __init__(self, client, service):
        self.client, self.service, self.session, self.seq = client, service, None, 0
        self.revision = f'{int(time.time()):016x}'

    async def say(self, packet):
        if self.session:
            self.seq += 1
            packet = {**packet, 'session': self.session, 'seq': self.seq, 'rev': self.revision}
        text = json.dumps({**packet, 'v': 2}, ensure_ascii=False, separators=(',', ':'))
        answer = await self.client.execute_service(self.service, {'message': text}, return_response=True)
        if answer is None or not answer.success:
            raise SystemExit(f'The screen did not take "{packet["op"]}": {answer.error_message if answer else "no answer"}')
        return json.loads(answer.response_data)['status']

    async def show(self, messages):
        granted = await self.say({'op': 'hello', 'request': os.urandom(8).hex()})
        if not re.fullmatch(r'Session:[0-9a-f]{16}', granted):
            raise SystemExit(f'hello: {granted}')
        self.session = granted[8:]
        for packet in messages:
            status = await self.say(packet)
            if status not in ('Synced', 'Loading tiles'):
                raise SystemExit(f'{packet["op"]}: {status}')


async def record_pages(address, key, board):
    """The simulator's own pages on the real screen, to the next one and back: what the simulator is judged by."""
    from aioesphomeapi import APIClient, LogLevel

    client = APIClient(address, 6053, None, noise_psk=key)
    await client.connect(login=True)
    found, done = [], asyncio.Event()

    def on_log(message):
        for text in message.message.decode(errors='replace').splitlines():
            if match := LINE.search(text):
                found.append(match[1])
                if match[1].startswith('watched '):
                    done.set()

    try:
        _, services = await client.list_entities_services()
        by_name = {service.name: service for service in services}
        client.subscribe_logs(on_log, log_level=LogLevel.LOG_LEVEL_WARN)
        await client.execute_service(by_name['speed_ready'], {})
        for pages in ('calm', 'home', 'heavy'):
            made = subprocess.run(['node', ROOT / 'simulator/cli.mjs', 'pages', '--pages', pages, '--board', board],
                                  check=True, capture_output=True, text=True)
            await Talk(client, by_name['screen_message']).show((plan := json.loads(made.stdout))['messages'])
            await asyncio.sleep(8)  # the pages are built ahead, under a cover
            done.clear()
            await client.execute_service(by_name['speed_record'], {'name': f'turn_{pages}', 'ms': 2500})
            for x, y in plan['arrows']:
                await asyncio.sleep(0.2)
                finger = {'x': x, 'y': y, 'to_x': x, 'to_y': y, 'ms': 80}
                await client.execute_service(by_name['speed_finger'], finger)
                await asyncio.sleep(0.9)
            await asyncio.wait_for(done.wait(), 120)
            if f'watch turn_{pages} 0 0' in found:
                raise SystemExit('Nothing moved on the screen: is it dark, or is something open over its pages?')
    finally:
        await client.disconnect()
    return found


def mac_in(text):
    """The address esptool reads off a chip, in small letters, or None."""
    found = re.search(r'^MAC:\s+((?:[0-9a-f]{2}:){5}[0-9a-f]{2})\s*$', text, re.M | re.I)
    return found[1].lower() if found else None


def is_the_board(port, mac):
    """Ports change names when a board is plugged in elsewhere: nothing is written before the chip itself says who it is."""
    said = subprocess.run([sys.executable, '-m', 'esptool', '--port', port, 'read-mac'], capture_output=True, text=True).stdout
    found = mac_in(said)
    if found != mac.lower():
        raise SystemExit(f'{port} holds another board than the one you named ({found or "it did not answer"}): nothing was written')


def secret(name):
    for line in (ROOT / 'checkout/secrets.yaml').read_text().splitlines():
        if line.startswith(f'{name}:'):
            return line.split(':', 1)[1].strip().strip('"\'')
    raise SystemExit(f'checkout/secrets.yaml has no {name}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('do', choices=('build', 'flash', 'read', 'pages'))
    parser.add_argument('board')
    parser.add_argument('--port')
    parser.add_argument('--address')
    parser.add_argument('--mac', help='the board that has to be on --port; flashing over a port asks for it')
    parser.add_argument('--baud', type=int, default=115200)
    args = parser.parse_args()
    if not (ROOT / f'checkout/{args.board}.yaml').exists():
        raise SystemExit(f'{args.board} is no board of boards.yaml')
    if args.do == 'build':
        return subprocess.run([ESPHOME, 'compile', profile(args.board)], check=True)
    if args.do == 'flash':
        if not (args.port or args.address):
            raise SystemExit('Say which port the board is on (--port), or its address for an update over Wi-Fi')
        if args.port:
            if not args.mac:
                raise SystemExit(f'Say which board that is with --mac (esptool --port {args.port} read-mac)')
            is_the_board(args.port, args.mac)
        speed = ['--upload_speed', str(args.baud)] if args.port else []
        return subprocess.run([ESPHOME, 'upload', profile(args.board), '--device', args.port or args.address, *speed], check=True)
    if args.do == 'pages':
        if not args.address:
            raise SystemExit('Pages go to a screen over Wi-Fi: say its --address')
        lines = asyncio.run(record_pages(args.address, secret('api_encryption_key'), args.board))
        return keep(args.board, 'pages', [line for line in lines if line.split()[0] in ('watch', 'watched', 'w')])
    if args.port:
        lines = read_serial(args.port, args.baud, 600, 'end')
    elif args.address:
        lines = asyncio.run(read_air(args.address, secret('api_encryption_key'), lambda c: ask(c, 'speed_measure', {}), 'end', 600))
    else:
        raise SystemExit('Read over --port or --address')
    keep(args.board, 'chip', lines[lines.index('begin'):])


if __name__ == '__main__':
    main()
