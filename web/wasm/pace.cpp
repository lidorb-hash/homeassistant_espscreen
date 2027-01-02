#include "pace.h"

#include <ArduinoJson.h>
#include <algorithm>
#include <vector>

#include "../../components/smart_display/screen_motion.h"
#include "../../components/speed_probe/draw_meter.h"
#include "host_shims.h"

namespace pace {
namespace {

using draw_meter::COUNTS;
using draw_meter::KINDS;

// What things cost on the board, in nanoseconds. The names are those of a board's file (simulator/boards).
struct Prices {
  uint32_t kinds[KINDS][4] = {};    // each drawing, each pixel, each line (or letter), each pixel of the dearer part
  uint32_t flush[2] = {};           // each strip sent to the glass, each pixel of it
  uint32_t frame[4] = {};           // each frame, each strip, each drawing, each event on the way: LVGL's own work
  uint32_t counts[COUNTS] = {};     // a style set, an area marked, a text measured, an object made, a layout, an event
  uint32_t round = 0;               // a round of the loop in which nothing happens
} price;
struct Board {
  int strip = 8;        // LVGL's buffer is the glass divided by this
  int rounding = 2;     // areas start and end on a multiple of this
  uint32_t loop_ms = 16;
} board;

bool active = false;
uint64_t time_ns = 0;
int drawn_frames = 0;
std::vector<uint16_t> strip;
void (*to_glass)(const lv_area_t &, const uint16_t *) = nullptr;

struct Frame {
  uint64_t from = 0;
  // `step`: the work since the frame before, over `rounds` of the loop; `own`: what of it this frame had to wait for.
  uint64_t step = 0, own = 0, layout = 0, render = 0, flush = 0;
  uint32_t rounds = 0, flushes = 0, pixels = 0, counts[COUNTS] = {};
  draw_meter::Sum kinds[KINDS];
};
Frame frame;
std::vector<Frame> kept;
std::string said;
uint32_t counted[COUNTS] = {};
uint32_t rounds = 0;
uint64_t worked = 0, round_from = 0, refresh_from = 0, render_from = 0;
constexpr size_t MOST_KEPT = 4096;  // a minute of the fastest glass; a caller that never asks keeps no more

void spend(uint64_t ns) {
  time_ns += ns;
  esphome::host_millis = 1000 + uint32_t(time_ns / 1000000);
}

// The price of what LVGL was asked since the last time, and into the frame's record.
uint64_t pay_counts() {
  uint64_t ns = 0;
  for (int i = 0; i < COUNTS; ++i) {
    const uint32_t n = draw_meter::counts[i] - counted[i];
    counted[i] += n;
    frame.counts[i] += n;
    ns += uint64_t(n) * price.counts[i];
  }
  spend(ns);
  return ns;
}

void on_drawn(const draw_meter::Measure &m, uint32_t) {
  const uint32_t *p = price.kinds[m.kind];
  const uint64_t ns = p[0] + uint64_t(p[1]) * m.px / 1000 + uint64_t(p[2]) * m.rows + uint64_t(p[3]) * m.part / 1000;
  spend(ns + price.frame[2]);
  auto &sum = frame.kinds[m.kind];
  sum.add(m, 0);
  sum.us += uint32_t(ns);  // nanoseconds until frames() says them
}

void on_display(lv_event_t *e) {
  switch (lv_event_get_code(e)) {
    case LV_EVENT_REFR_START:
      worked += pay_counts();
      refresh_from = time_ns;
      frame.from = time_ns;
      break;
    case LV_EVENT_RENDER_START:
      pay_counts();
      spend(price.frame[0]);
      frame.layout = time_ns - refresh_from;
      render_from = time_ns;
      break;
    case LV_EVENT_RENDER_READY: {
      // The walk past every object in every strip, which a board counts and prices apart from the events of its work.
      const uint32_t walked = draw_meter::counts[draw_meter::EVENTS] - counted[draw_meter::EVENTS];
      counted[draw_meter::EVENTS] += walked;
      spend(uint64_t(walked) * price.frame[3]);
      frame.render = time_ns - render_from;
      break;
    }
    case LV_EVENT_REFR_READY:
      if (!frame.flushes) break;
      frame.step = worked;
      frame.own = refresh_from - round_from;
      frame.rounds = rounds + 1;
      if (kept.size() < MOST_KEPT) kept.push_back(frame);
      frame = Frame{};
      worked = rounds = 0;
      round_from = time_ns;  // a second frame in this round waited for what comes now, not for the first
      ++drawn_frames;
      break;
    default: break;
  }
}

void round_area(lv_event_t *e) {
  auto *a = static_cast<lv_area_t *>(lv_event_get_param(e));
  const int r = board.rounding;
  a->x1 = a->x1 / r * r;
  a->y1 = a->y1 / r * r;
  a->x2 = (a->x2 + r) / r * r - 1;
  a->y2 = (a->y2 + r) / r * r - 1;
}

void flush(lv_display_t *d, const lv_area_t *area, uint8_t *pixels) {
  const uint32_t n = lv_area_get_size(area);
  const uint64_t ns = price.flush[0] + uint64_t(price.flush[1]) * n / 1000;
  spend(ns + price.frame[1]);
  frame.flush += ns;
  ++frame.flushes;
  frame.pixels += n;
  to_glass(*area, reinterpret_cast<const uint16_t *>(pixels));
  lv_display_flush_ready(d);
}

template <size_t N> bool take(JsonVariantConst from, uint32_t (&to)[N]) {
  if (!from.is<JsonArrayConst>() || from.size() != N) return false;
  for (size_t i = 0; i < N; ++i) {
    const double value = from[i] | -1.0;
    if (value < 0 || value > 4e9) return false;
    to[i] = uint32_t(value + 0.5);
  }
  return true;
}

}  // namespace

bool on() { return active; }

bool begin(const char *message) {
  JsonDocument doc;
  if (active || deserializeJson(doc, message ? message : "")) return false;
  Prices p;
  Board b;
  const auto kinds = doc["kinds"].as<JsonArrayConst>();
  if (kinds.size() != KINDS) return false;
  for (int k = 0; k < KINDS; ++k)
    if (!take(kinds[k], p.kinds[k])) return false;
  if (!take(doc["flush"], p.flush) || !take(doc["frame"], p.frame) || !take(doc["counts"], p.counts)) return false;
  p.round = doc["round"] | 0u;
  b.strip = doc["strip"] | 0;
  b.rounding = doc["rounding"] | 2;
  b.loop_ms = doc["loop_ms"] | 16u;
  if (b.strip < 1 || b.strip > 16 || b.rounding < 1 || b.rounding > 16 || b.loop_ms < 1 || b.loop_ms > 1000) return false;
  price = p;
  board = b;
  active = true;
  return true;
}

void display(lv_display_t *d, int width, int height, void (*shown)(const lv_area_t &, const uint16_t *)) {
  to_glass = shown;
  strip.resize(size_t(width) * height / board.strip);
  lv_display_set_color_format(d, LV_COLOR_FORMAT_RGB565);
  lv_display_set_flush_cb(d, flush);
  lv_display_add_event_cb(d, round_area, LV_EVENT_INVALIDATE_AREA, nullptr);
  lv_display_set_buffers(d, strip.data(), nullptr, strip.size() * 2, LV_DISPLAY_RENDER_MODE_PARTIAL);
  for (auto code : {LV_EVENT_REFR_START, LV_EVENT_RENDER_START, LV_EVENT_RENDER_READY, LV_EVENT_REFR_READY})
    lv_display_add_event_cb(d, on_display, code, nullptr);
  // No clock: here a drawing takes what it takes on the board, whatever it takes this computer.
  draw_meter::watch([]() -> uint32_t { return 0; }, on_drawn);
}

int run(uint32_t ms, void (*work)()) {
  const uint64_t until = uint64_t(ms) * 1000000;
  drawn_frames = 0;
  while (time_ns < until) {
    const uint64_t from = round_from = time_ns;
    spend(price.round);
    work();
    worked += time_ns - from;  // before LVGL, as the frame it may draw now waited for it
    lv_timer_handler();
    worked += pay_counts();
    ++rounds;
    // ESPHome begins a round 16 ms after the one before it, or at once when that one took longer or something hurries.
    const uint64_t next = from + uint64_t(screen_motion::hurries() ? 1 : board.loop_ms) * 1000000;
    if (next > time_ns) spend(std::min(next, std::max(until, time_ns)) - time_ns);
  }
  return drawn_frames;
}

double now_us() { return double(time_ns) / 1000.0; }

const char *frames() {
  JsonDocument doc;
  auto list = doc.to<JsonArray>();
  const auto us = [](uint64_t ns) { return uint32_t((ns + 500) / 1000); };
  for (const Frame &f : kept) {
    auto o = list.add<JsonObject>();
    o["at"] = us(f.from);
    o["step"] = us(f.step);
    o["own"] = us(f.own);
    o["rounds"] = f.rounds;
    o["layout"] = us(f.layout);
    o["render"] = us(f.render);
    o["flush"] = us(f.flush);
    o["flushes"] = f.flushes;
    o["pixels"] = f.pixels;
    auto counts = o["counts"].to<JsonArray>();
    for (uint32_t c : f.counts) counts.add(c);
    auto kinds = o["kinds"].to<JsonArray>();
    for (int k = 0; k < KINDS; ++k) {
      const auto &s = f.kinds[k];
      if (!s.n) continue;
      auto row = kinds.add<JsonArray>();
      row.add(k); row.add(s.n); row.add(s.px); row.add(s.rows); row.add(s.part); row.add(us(s.us));
    }
  }
  kept.clear();
  said.clear();
  serializeJson(doc, said);
  return said.c_str();
}

}  // namespace pace
