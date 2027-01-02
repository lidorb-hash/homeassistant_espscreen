# The simulator

The simulator runs the real firmware on a computer at the speed of a real screen. It answers questions that otherwise
need a board on the desk: how long a swipe takes on an ESP32-S3, what a page full of sliders does to a CYD, and what
somebody sees while Home Assistant takes three seconds to answer.

It is the editor's preview (`web/wasm`) with a different clock. In the editor a drawing takes no time. Here every drawing
moves the clock by what it costs on the board, so a page that takes 90 ms on a screen takes 90 ms here, and the frames in
between are missing as they are there.

It stands beside two other tools. `tools/render` builds a board as a program for this computer and checks that every page
looks right; it knows nothing of time. The Swipe profiler (docs/SWIPE_PROFILE.md) says on a real board where the time of a
page switch went. The simulator says beforehand what that time will be, and docs/MOTION.md has older measurements of real
screens that its answers can be held against.

## Use it

Build the preview once (`web/wasm/README.md`). Then:

```
node simulator/cli.mjs boards
node simulator/cli.mjs run --board sensecapd1 --scenario swipe --pages heavy
node simulator/cli.mjs run --board all --scenario tap --condition busy
node simulator/cli.mjs ui
```

`run` prints one line of JSON for each board. `--most-ms 50` makes it fail when the worst frame takes longer, for a script.
`--frames` adds every frame with its drawings, and `--picture glass.ppm` writes the glass as it stands at the end.

`ui` serves a page on this computer alone. It has the same choices, and the mouse is the finger.

| Option | What it sets |
| --- | --- |
| `--board` | the screen: its glass, grid, density, drawing buffer and speed; `all` for every measured one |
| `--size`, `--grid`, `--dpi` | another glass than the board's own; a density has to be one the preview has fonts for |
| `--speed-of` | the measured board whose speed is used, for a board that was not measured |
| `--slower` | everything that many times as dear, to see how much room is left |
| `--touch-ms` | how often the touch chip is read |
| `--condition` | the connection and Home Assistant, below |
| `--pages`, `--scenario` | what is on the screen, and what is done to it |
| `--seed` | another run of the same chances; the same seed gives the same run |

## Conditions

`good`, `slow`, `drops` (out of reach for 2.5 of every 6 seconds), `busy` (Home Assistant answers after 3 seconds),
`silent` (it never does) and `refuses`. They are in `simulator/conditions.mjs`: a delay, its spread, a bandwidth, and how
long Home Assistant takes. Messages stay in order, so one that is late holds up what follows, as on a real connection.

## Scenarios

`start`, `open`, `turn` (the page buttons), `swipe`, `tap` and `rest`. Each says how many frames came, how long the middle, the slowest twentieth and the
worst of them took, and which kinds of drawing cost most. `tap` also says when the glass first changed, when Home
Assistant was asked and when its answer was in. `swipe` goes in from the edge of the glass, as the firmware wants it, says
when the other page stood there, and stops with an error when no page turned.

`start` walks a fresh screen through its starting screens, network, address, Home Assistant and the app, to the first page,
and gives the figures of each step. How long a step lasts is made up; what it draws is what this is for.

A board with PSRAM has its pages ready and one without builds them as they are shown (docs/KEPT_PAGES.md). The simulator
does the same, by `keeps_pages` in `boards.json`.

## Where the prices come from

A board has prices only when it was measured. `simulator/measured/<board>.jsonl` holds what the board said, and
`python3 tools/fit_prices.py` makes `simulator/boards.json` of it. A board without a measurement gets none: the simulator
stops and asks for `--speed-of`.

Each kind of drawing has a price for the drawing, for a pixel, for a line or letter, and for a pixel of its dearer part,
such as a rounded corner. Sending a strip to the glass, LVGL's own work around a frame, and the styles, texts and layouts
the firmware asks for have prices too.

LVGL's own work is priced for a frame, a strip, a drawing and a step past an object. That last one counts: in every strip
LVGL passes every object of the page there, also one that draws nothing.

A board draws each of them over and over, and once more with the chip's caches empty. The prices come from those last
ones, since a page draws a thing once and goes on to the next. On an ESP32 the difference is a sixth of the time, on an
ESP32-S3 next to nothing.

The prices are judged by pages that had no part in making them. `off` in `boards.json` says how far they were off on those:
`middle` is the middle frame, `p95` one in twenty, and `sum` all of them together (0.1 is ten percent). Without recorded
pages `off` is empty, and nobody knows yet how good the prices are.

On an ESP32-S3 with an RGB panel (a SenseCAP Indicator D1, 2027-01-02) the large frames come out 8 % too fast: 45 ms where
the board takes 49. Compare one version with another there, and keep that in mind for a time by itself. Most of it is not
the pages: a single drawing over the whole glass is 6 % too fast as well, while small and middle ones are within 4 %. What
it is not: the panel's interrupt falling into some measurements and not into others (the fit weighs for that), a layer's
slower memory, the layout, and the chip's caches, whose cold scenes cost the same. Measured over Wi-Fi, sending a strip
took 1.5 % longer than over USB, so the connection does not explain it either.

## Measuring a board

This replaces the firmware on the board. Put a screen that is in use back afterwards, by installing its own YAML again.

```
python3 tools/measure_board.py build sensecapd1
python3 tools/measure_board.py flash sensecapd1 --port /dev/cu.your-port --mac the-board's-mac
python3 tools/measure_board.py read sensecapd1 --port /dev/cu.your-port
python3 tools/measure_board.py pages sensecapd1 --address the-screen's-address
python3 tools/fit_prices.py
```

`flash` reads the MAC address off the chip first and writes nothing when it is another one, since ports change names.
`esptool --port /dev/cu.your-port read-mac` says what it is.

The firmware is the board's own, with `components/speed_probe` beside it. `read` takes the speed of the chip and its
memories, and then of every kind of drawing at sizes from a badge to the whole glass. `pages` puts the simulator's own
pages on the screen, goes to the next one and back with the page buttons, which every board has, and records every frame.
`node simulator/cli.mjs compare --board cyd` then lays the simulator beside that recording.

## LVGL built for speed, measured

A board without an ESP32-P4 builds everything for size (`-Os`). On 2027-01-02 a SenseCAP Indicator D1 (ESP32-S3) was
measured with LVGL alone at `-O2`, and with only five of its files at `-O2`: `lv_draw_sw_img.c`, `lv_draw_sw_transform.c`,
`lv_draw_sw_blend.c`, and the two that blend to 16-bit colour. Both stay out of the firmware.

| | As it is | Five files | All of LVGL |
| --- | --- | --- | --- |
| Flash | | 8 KB more | 46 KB more |
| Free PSRAM | 5,588 KB | the same | 64 KB less |
| Page switch, mean of six large frames, two recordings | 49.1 ms | 47.9 ms | 46.1 ms |
| Picture at half opacity, 474 x 474 | 102 ms | 77 ms | 75 ms |
| Picture with its own transparency, 474 x 474 | 111 ms | 94 ms | 92 ms |
| Opaque picture, 474 x 474 | 70 ms | 70 ms | 56 ms |
| Picture of 474 x 474 drawn 17 % larger | 180 ms | 170 ms | 169 ms |
| Layer, 237 x 237 | 42 ms | 36 ms | 35 ms |

Internal memory stays the same. With the five files four of the six page frames took as long as before, and on the other
two the recordings without them differed by 1.4 and 4.8 ms, so that gain is not proven. All of LVGL gives 3 ms a frame for
flash the smaller boards do not have. The five files are worth another look when a large see-through picture is too slow.
Why an opaque picture gains only from all of LVGL is not known.

## What it does not tell

- Flashes, torn pictures and other faults of a panel, and a camera that competes with the panel for memory.
- The work the firmware does outside drawing, as far as the counted styles, texts, objects, layouts and events do not show it.
- Memory that runs out. The browser has far more than a board.
- How a finger feels on the glass, and how colours look.

Those need a board.

## Its parts

| File | What it does |
| --- | --- |
| `web/wasm/pace.cpp` | the clock, the board's drawing buffer, and the record of each frame |
| `components/speed_probe/` | what a drawing is (`draw_meter.h`, shared with the clock), and the measuring firmware |
| `simulator/engine.mjs` | a screen with a finger, a connection and a Home Assistant, for Node and for a browser |
| `simulator/prices.mjs`, `tools/fit_prices.py` | the prices, and how they are made |
| `simulator/pages.mjs`, `scenarios.mjs`, `conditions.mjs` | what is shown, done and wrong |

Tests: `tests/test_simulator.py`, `simulator/test_conditions.mjs`, `simulator/test_serve.mjs`, `simulator/test_start.mjs`, and `simulator/test_engine.mjs`
and `web/wasm/test_pace.mjs`, which need the built preview.
