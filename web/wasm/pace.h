#pragma once
// The preview at a board's pace (docs/SIMULATOR.md): the firmware's loop runs as ESPHome runs it, LVGL draws in strips
// and in the colours of the board's own buffer, and every drawing moves the clock by what it costs on that board. A
// page that takes 90 ms on a screen then takes 90 ms here, with the frames in between missing as they do there.
//
// It owns the clock and the frame's record; the prices come from outside (simulator/prices.mjs, from a board that was
// measured) and what a drawing is from components/speed_probe/draw_meter.h, which measured them. firmware_preview.cpp
// asks it whether it runs, hands it the display, and gives it the firmware's own work of a round.
// Proven by web/wasm/test_pace.mjs.
#include <cstdint>
#include <string>

#include "lvgl.h"

namespace pace {

// Whether the preview runs at a board's pace. Off, which is how the editor has it, nothing here costs or changes
// anything.
bool on();
// Before the display is made. `message`: the prices and the board's drawing buffer, as JSON. False when it is no good.
bool begin(const char *message);
// The display as the board has it: RGB565, in strips of its buffer, its areas rounded as the panel wants them.
void display(lv_display_t *d, int width, int height, void (*shown)(const lv_area_t &, const uint16_t *));
// Rounds of the loop until `ms` of the board's time; `work` is the firmware's own part of one. How many frames came.
int run(uint32_t ms, void (*work)());
// The board's time in microseconds, since the start.
double now_us();
// What was drawn since the last time this was asked, a frame each, as JSON (simulator/README.md has the fields).
const char *frames();

}  // namespace pace
