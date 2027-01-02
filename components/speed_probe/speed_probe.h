#pragma once
// The measuring firmware (docs/SIMULATOR.md, "Measuring a board"): three things, each written to the log as lines that
// begin with `probe ` and are read by tools/measure_board.py.
//
//   memory   what the chip and its memories do in a second, with the panel lit and Wi-Fi up, as they are on a screen
//   draw     every kind of drawing at a few sizes, each on the glass through LVGL and the board's own flush
//   watch    each frame of whatever the screen does next: what was drawn, what it cost, and the work around it
//
// The first two start by themselves after `starts_after`; `watch` is asked for (record()). Nothing is written while it
// measures a frame, as a line on a serial port of 115200 baud holds the loop for longer than a frame.
#include <cstdint>
#include <string>

#include "esphome/core/component.h"

namespace esphome::speed_probe {

class SpeedProbe : public Component {
 public:
  void set_starts_after(uint32_t ms) { starts_after_ = ms; }
  float get_setup_priority() const override { return 10000.0f; }  // the first in every round of the loop
  void setup() override;
  void loop() override;
  // Measures the chip and every drawing again.
  void measure();
  // Keeps every frame of the next `ms`, then writes them. `name` comes back in the lines.
  void record(const std::string &name, uint32_t ms);

 protected:
  uint32_t starts_after_ = 20000;
};

// The last in every round of the loop, so the time between the two is the round's work.
class LoopEnd : public Component {
 public:
  float get_setup_priority() const override { return -10000.0f; }
  void setup() override {}
  void loop() override;
};

extern SpeedProbe *global_probe;

}  // namespace esphome::speed_probe
