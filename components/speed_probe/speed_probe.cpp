#include "speed_probe.h"

#include <algorithm>
#include <cstdarg>
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <vector>

#include "draw_meter.h"
#include "esp_chip_info.h"
#include "esp_heap_caps.h"
#include "esp_idf_version.h"
#include "esp_ota_ops.h"
#include "esp_partition.h"
#include "esp_timer.h"
#include "esphome/core/application.h"
#include "esphome/core/hal.h"
#include "esphome/core/log.h"
#include "esphome/core/version.h"
#include "esp_private/cache_utils.h"
#include "hal/cache_ll.h"
#include "sdkconfig.h"

// A round's ESPHome timers (intervals, scripts, delays): part of its work, and outside its components' loops.
static uint32_t scheduler_us = 0;
extern "C" {
uint32_t __real__ZN7esphome9Scheduler4callEj(void *self, uint32_t now);
uint32_t __wrap__ZN7esphome9Scheduler4callEj(void *self, uint32_t now) {
  const int64_t from = esp_timer_get_time();
  const uint32_t last = __real__ZN7esphome9Scheduler4callEj(self, now);
  scheduler_us += uint32_t(esp_timer_get_time() - from);
  return last;
}
}

namespace esphome::speed_probe {

static const char *const TAG = "probe";
SpeedProbe *global_probe = nullptr;

namespace {

uint32_t clock_us() { return uint32_t(esp_timer_get_time()); }

// ---- A frame ----
struct Frame {
  uint32_t at = 0;      // ms since the recording began, when LVGL began it
  uint32_t step = 0;    // the work of the loop since the frame before it, without LVGL's refresh
  uint32_t rounds = 0;  // in how many rounds of the loop
  uint32_t layout = 0;  // from the refresh's start to the first strip: styles, layouts, what has to be drawn
  uint32_t render = 0;  // the strips, flushes included
  uint32_t flush = 0, flushes = 0, pixels = 0;
  uint32_t walked = 0;  // the events LVGL sent while it drew: some for each object in each strip, drawn or not
  uint32_t counts[draw_meter::COUNTS] = {};
  draw_meter::Sum kinds[draw_meter::KINDS];
};
Frame frame;                 // the one being drawn
bool frame_done = false;     // it reached the glass
uint32_t refresh_from = 0, render_from = 0, flush_from = 0;
uint32_t refresh_us = 0;     // spent in LVGL's refreshes since the last round's end
uint32_t round_from = 0, work_us = 0, rounds = 0;
uint32_t counts_before[draw_meter::COUNTS] = {};
uint32_t watch_from = 0;
bool watching = false;
void keep(const Frame &f);

void on_display(lv_event_t *e) {
  const uint32_t now = clock_us();
  switch (lv_event_get_code(e)) {
    case LV_EVENT_REFR_START:
      frame = Frame{};
      refresh_from = now;
      frame.at = (now - watch_from) / 1000;
      for (int i = 0; i < draw_meter::COUNTS; ++i) frame.counts[i] = draw_meter::counts[i] - counts_before[i];
      break;
    case LV_EVENT_RENDER_START:
      render_from = now;
      frame.walked = draw_meter::counts[draw_meter::EVENTS];
      frame.layout = now - refresh_from;
      break;
    case LV_EVENT_FLUSH_START:
      flush_from = now;
      if (auto *a = static_cast<lv_area_t *>(lv_event_get_param(e))) frame.pixels += lv_area_get_size(a);
      break;
    case LV_EVENT_FLUSH_FINISH:
      frame.flush += now - flush_from;
      ++frame.flushes;
      break;
    case LV_EVENT_RENDER_READY:
      frame.render = now - render_from;
      frame.walked = draw_meter::counts[draw_meter::EVENTS] - frame.walked;
      break;
    case LV_EVENT_REFR_READY:
      refresh_us += now - refresh_from;
      if (!frame.flushes) break;  // nothing had changed
      frame.step = work_us + (now - round_from) + scheduler_us - refresh_us;
      frame.rounds = rounds + 1;
      for (int i = 0; i < draw_meter::COUNTS; ++i) counts_before[i] = draw_meter::counts[i];
      // What this round did so far belongs to this frame, what it does next to the one after.
      work_us = rounds = scheduler_us = refresh_us = 0;
      round_from = now;
      frame_done = true;
      if (watching) keep(frame);
      break;
    default: break;
  }
}

void on_drawn(const draw_meter::Measure &m, uint32_t us) { frame.kinds[m.kind].add(m, us); }

void hook() {
  static bool done = false;
  lv_display_t *display = lv_display_get_default();
  if (done || !display) return;
  done = true;
  draw_meter::watch(clock_us, on_drawn);
  for (auto code : {LV_EVENT_REFR_START, LV_EVENT_RENDER_START, LV_EVENT_FLUSH_START, LV_EVENT_FLUSH_FINISH,
                    LV_EVENT_RENDER_READY, LV_EVENT_REFR_READY})
    lv_display_add_event_cb(display, on_display, code, nullptr);
}

// ---- What is written ----
// Lines wait here and go out one in a round of the loop, each short enough for every board's log buffer.
std::vector<std::string> lines;
size_t written = 0;
void say(const char *format, ...) __attribute__((format(printf, 1, 2)));
void say(const char *format, ...) {
  char line[256];
  va_list args;
  va_start(args, format);
  vsnprintf(line, sizeof line, format, args);
  va_end(args);
  lines.emplace_back(line);
}
bool write_one() {
  if (written >= lines.size()) return false;
  // A warning, since a screen says nothing below that while its Debug mode is off (settings_screen::apply_debug_mode).
  ESP_LOGW(TAG, "probe %s", lines[written++].c_str());
  if (written == lines.size()) {
    lines.clear();
    lines.shrink_to_fit();
    written = 0;
  }
  return true;
}

// `head` says which frame; then a line for the frame and one for each kind of drawing in it.
void say_frame(const char *head, const Frame &f) {
  say("%s f %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32
      " %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32, head, f.at, f.step, f.rounds, f.layout, f.render, f.flush,
      f.flushes, f.pixels, f.counts[0], f.counts[1], f.counts[2], f.counts[3], f.counts[4], f.counts[5], f.walked);
  for (int k = 0; k < draw_meter::KINDS; ++k) {
    const auto &s = f.kinds[k];
    if (s.n) say("%s k %d %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32, head, k, s.n, s.px, s.rows, s.part, s.us);
  }
}

// ---- Recording ----
// Frames as they are, packed without the kinds they lack: a CYD has some tens of KB for all of them, a board with PSRAM
// a few hundred.
struct Recording {
  uint32_t *words = nullptr;
  size_t room = 0, used = 0;
  unsigned frames = 0, lost = 0;
  std::string name;
  uint32_t ends = 0;
} tape;
constexpr size_t HEAD = 10 + draw_meter::COUNTS;

void keep(const Frame &f) {
  size_t kinds = 0;
  for (const auto &k : f.kinds) kinds += k.n != 0;
  if (tape.used + HEAD + kinds * 6 > tape.room) {
    ++tape.lost;
    return;
  }
  uint32_t *w = tape.words + tape.used;
  *w++ = f.at; *w++ = f.step; *w++ = f.rounds; *w++ = f.layout; *w++ = f.render; *w++ = f.flush; *w++ = f.flushes; *w++ = f.pixels;
  for (uint32_t c : f.counts) *w++ = c;
  *w++ = f.walked;
  *w++ = kinds;
  for (uint32_t k = 0; k < draw_meter::KINDS; ++k) {
    const auto &s = f.kinds[k];
    if (!s.n) continue;
    *w++ = k; *w++ = s.n; *w++ = s.px; *w++ = s.rows; *w++ = s.part; *w++ = s.us;
  }
  tape.used = w - tape.words;
  ++tape.frames;
}

// The next frame of the tape, put into lines; false at its end.
bool play(size_t &at, unsigned &index) {
  if (at >= tape.used) return false;
  const uint32_t *w = tape.words + at;
  Frame f;
  f.at = *w++; f.step = *w++; f.rounds = *w++; f.layout = *w++; f.render = *w++; f.flush = *w++; f.flushes = *w++; f.pixels = *w++;
  for (uint32_t &c : f.counts) c = *w++;
  f.walked = *w++;
  for (uint32_t n = *w++; n; --n) {
    auto &s = f.kinds[*w++];
    s.n = *w++; s.px = *w++; s.rows = *w++; s.part = *w++; s.us = *w++;
  }
  at = w - tape.words;
  char head[16];
  snprintf(head, sizeof head, "w %u", index++);
  say_frame(head, f);
  return true;
}

// ---- The chip and its memories ----
// The fastest of a few rounds: an interrupt or Wi-Fi makes a round slower, never faster. The panel keeps reading its
// frame buffer throughout, as it does on a screen.
template <typename Work>
uint32_t best_us(int rounds, Work &&work) {
  uint32_t best = UINT32_MAX;
  for (int i = 0; i < rounds; ++i) {
    const uint32_t from = clock_us();
    work();
    best = std::min(best, clock_us() - from);
    App.feed_wdt();
  }
  return std::max<uint32_t>(best, 1);
}
volatile uint32_t sink;

struct Block {
  uint8_t *at = nullptr;
  size_t size = 0;
  Block(size_t want, uint32_t caps) {
    for (size = want; size >= 2048 && !at; ) {
      at = static_cast<uint8_t *>(heap_caps_aligned_alloc(64, size, caps | MALLOC_CAP_8BIT));
      if (!at) size /= 2;
    }
    if (at) memset(at, 0x5A, size);
    else size = 0;
  }
  ~Block() { heap_caps_free(at); }
};

void rate(const char *name, size_t bytes, uint32_t us) { say("m %s %u %" PRIu32, name, (unsigned) bytes, us); }

void read_all(const uint8_t *from, size_t size) {
  const auto *w = reinterpret_cast<const uint32_t *>(from);
  uint32_t sum = 0;
  for (size_t i = 0; i + 8 <= size / 4; i += 8)
    sum += w[i] + w[i + 1] + w[i + 2] + w[i + 3] + w[i + 4] + w[i + 5] + w[i + 6] + w[i + 7];
  sink = sum;
}

// One word here, the next far away: what a fetch costs that no cache helps. `stride` is past every cache line.
void read_far(const uint8_t *from, size_t size, size_t reads) {
  uint32_t at = 0, sum = 0;
  for (size_t i = 0; i < reads; ++i) {
    sum += *reinterpret_cast<const uint32_t *>(from + at);
    at = ((at * 1103515245u + 12345u) % (size - 4)) & ~3u;
  }
  sink = sum;
}

void mix_565(uint16_t *to, const uint16_t *from, size_t n, uint32_t alpha) {
  for (size_t i = 0; i < n; ++i) {
    uint32_t a = from[i], b = to[i];
    a = (a | a << 16) & 0x07E0F81F;
    b = (b | b << 16) & 0x07E0F81F;
    b = (b + ((a - b) * alpha >> 5)) & 0x07E0F81F;
    to[i] = uint16_t(b | b >> 16);
  }
}

void measure_chip() {
  constexpr uint32_t INSIDE = MALLOC_CAP_INTERNAL, OUTSIDE = MALLOC_CAP_SPIRAM;
  {
    Block a(8192, INSIDE), b(8192, INSIDE);
    const size_t n = std::min(a.size, b.size);
    if (n) {
      rate("inside_copy", n, best_us(20, [&] { memcpy(a.at, b.at, n); }));
      rate("inside_fill", n, best_us(20, [&] { memset(a.at, 0, n); }));
      rate("inside_read", n, best_us(20, [&] { read_all(a.at, n); }));
      rate("inside_far", 4000, best_us(10, [&] { read_far(a.at, n, 1000); }));
      rate("inside_mix", n, best_us(10, [&] { mix_565((uint16_t *) a.at, (uint16_t *) b.at, n / 2, 13); }));
    }
    Block big(1 << 20, OUTSIDE), other(1 << 20, OUTSIDE);
    const size_t m = std::min(big.size, other.size);
    if (m) {
      rate("psram_copy", m, best_us(5, [&] { memcpy(big.at, other.at, m); }));
      rate("psram_fill", m, best_us(5, [&] { memset(big.at, 0, m); }));
      rate("psram_read", m, best_us(5, [&] { read_all(big.at, m); }));
      rate("psram_far", 4000, best_us(10, [&] { read_far(big.at, m, 1000); }));
      rate("psram_mix", m / 4, best_us(5, [&] { mix_565((uint16_t *) big.at, (uint16_t *) other.at, m / 8, 13); }));
      if (n) {
        // In blocks of what fits inside, along the whole of the outside: what a strip of drawing costs to bring over.
        rate("inside_to_psram", m, best_us(5, [&] { for (size_t i = 0; i + n <= m; i += n) memcpy(big.at + i, a.at, n); }));
        rate("psram_to_inside", m, best_us(5, [&] { for (size_t i = 0; i + n <= m; i += n) memcpy(a.at, big.at + i, n); }));
      }
    }
    // The flash, as a picture or a font in it is read: through the chip's own driver, and mapped into memory.
    if (const esp_partition_t *app = esp_ota_get_running_partition(); app && n) {
      size_t at = 0;
      rate("flash_read", n, best_us(16, [&] { esp_partition_read(app, at, a.at, n); at += n; }));
      const void *mapped = nullptr;
      esp_partition_mmap_handle_t handle;
      if (esp_partition_mmap(app, 0, 256 * 1024, ESP_PARTITION_MMAP_DATA, &mapped, &handle) == ESP_OK) {
        // Once: the second time it comes from the cache.
        rate("flash_mapped", 256 * 1024, best_us(1, [&] { read_all(static_cast<const uint8_t *>(mapped), 256 * 1024); }));
        esp_partition_munmap(handle);
      }
    }
  }
  constexpr uint32_t STEPS = 100000;
  say("c whole %" PRIu32 " %" PRIu32, STEPS, best_us(3, [] {
        uint32_t x = sink | 1;
        for (uint32_t i = 0; i < STEPS; ++i) x = x * 1664525u + 1013904223u + (x >> 7);
        sink = x;
      }));
  say("c divide %" PRIu32 " %" PRIu32, STEPS, best_us(3, [] {
        uint32_t x = sink | 0xF0000001;
        for (uint32_t i = 1; i <= STEPS; ++i) x = x / ((i & 31) | 3) + 0xE0000000u;
        sink = x;
      }));
  say("c float %" PRIu32 " %" PRIu32, STEPS, best_us(3, [] {
        float x = float(sink & 7) + 0.5f;
        for (uint32_t i = 0; i < STEPS; ++i) x = x * 0.999f + 0.37f;
        sink = uint32_t(x);
      }));
}

// ---- Every drawing ----
struct Scene {
  std::string name;
  std::function<lv_obj_t *(lv_obj_t *)> make;  // on the stage; what it returns is drawn again and timed
};
std::vector<Scene> scenes;
size_t scene_at = 0;
lv_obj_t *stage = nullptr;
std::vector<const lv_font_t *> fonts;
std::vector<uint8_t *> pictures;

lv_obj_t *box(lv_obj_t *on, int w, int h) {
  lv_obj_t *o = lv_obj_create(on);
  lv_obj_remove_style_all(o);
  lv_obj_set_size(o, w, h);
  lv_obj_set_pos(o, 3, 3);
  return o;
}

void fonts_of(lv_obj_t *o) {
  if (lv_obj_check_type(o, &lv_label_class)) {
    const lv_font_t *f = lv_obj_get_style_text_font(o, LV_PART_MAIN);
    if (f && std::find(fonts.begin(), fonts.end(), f) == fonts.end()) fonts.push_back(f);
  }
  for (uint32_t i = 0; i < lv_obj_get_child_count(o); ++i) fonts_of(lv_obj_get_child(o, i));
}

// Every kind at sizes from a badge to the whole glass.
void list_scenes() {
  lv_display_t *display = lv_display_get_default();
  const int w = lv_display_get_horizontal_resolution(display) - 6, h = lv_display_get_vertical_resolution(display) - 6;
  struct Size { int w, h; };
  const std::vector<Size> sizes = {{16, 16}, {48, 48}, {120, 24}, {w / 3, h / 4}, {w / 2, h / 2}, {w, h}};
  const auto add = [](std::string name, std::function<lv_obj_t *(lv_obj_t *)> make) { scenes.push_back({std::move(name), std::move(make)}); };
  const auto named = [](const char *kind, Size s, const char *more = "") {
    char n[48];
    snprintf(n, sizeof n, "%s_%dx%d%s", kind, s.w, s.h, more);
    return std::string(n);
  };
  const auto filled = [](lv_obj_t *on, Size s, int radius, lv_opa_t opa) {
    lv_obj_t *o = box(on, s.w, s.h);
    lv_obj_set_style_bg_color(o, lv_color_hex(0x3366AA), 0);
    lv_obj_set_style_bg_opa(o, opa, 0);
    lv_obj_set_style_radius(o, radius, 0);
    return o;
  };
  for (Size s : sizes) {
    add(named("fill", s), [=](lv_obj_t *on) { return filled(on, s, 0, LV_OPA_COVER); });
    add(named("round", s), [=](lv_obj_t *on) { return filled(on, s, 12, LV_OPA_COVER); });
    add(named("circle", s), [=](lv_obj_t *on) { return filled(on, s, LV_RADIUS_CIRCLE, LV_OPA_COVER); });
    add(named("mix", s), [=](lv_obj_t *on) { return filled(on, s, 0, LV_OPA_50); });
    add(named("mixround", s), [=](lv_obj_t *on) { return filled(on, s, 12, LV_OPA_50); });
    add(named("gradient", s), [=](lv_obj_t *on) {
      lv_obj_t *o = filled(on, s, 12, LV_OPA_COVER);
      lv_obj_set_style_bg_grad_color(o, lv_color_hex(0xAA6633), 0);
      lv_obj_set_style_bg_grad_dir(o, LV_GRAD_DIR_VER, 0);
      return o;
    });
    for (int line : {1, 4})
      for (int radius : {0, 12})
        add(named("border", s, (line == 1 ? (radius ? "_1r" : "_1") : (radius ? "_4r" : "_4"))), [=](lv_obj_t *on) {
          lv_obj_t *o = filled(on, s, radius, LV_OPA_TRANSP);
          lv_obj_set_style_border_width(o, line, 0);
          lv_obj_set_style_border_opa(o, LV_OPA_COVER, 0);
          lv_obj_set_style_border_color(o, lv_color_hex(0xFFFFFF), 0);
          return o;
        });
  }
  for (Size s : {sizes[1], sizes[3]})
    for (int blur : {8, 24})
      add(named("shadow", s, blur == 8 ? "_8" : "_24"), [=](lv_obj_t *on) {
        lv_obj_t *o = filled(on, s, 12, LV_OPA_COVER);
        lv_obj_set_pos(o, 30, 30);
        lv_obj_set_style_shadow_width(o, blur, 0);
        lv_obj_set_style_shadow_opa(o, LV_OPA_40, 0);
        return o;
      });
  fonts.clear();
  fonts_of(lv_screen_active());
  fonts_of(lv_layer_top());
  std::sort(fonts.begin(), fonts.end(), [](auto *a, auto *b) { return a->line_height < b->line_height; });
  for (const lv_font_t *font : fonts)
    for (const char *text : {"21", "Living room", "The washing machine is done at 21:45, in the kitchen"}) {
      char n[32];
      snprintf(n, sizeof n, "text_%d_%u", (int) font->line_height, (unsigned) strlen(text));
      add(n, [=](lv_obj_t *on) {
        lv_obj_t *o = lv_label_create(on);
        lv_obj_set_pos(o, 3, 3);
        lv_obj_set_width(o, std::min<int>(w, font->line_height * 14));
        lv_obj_set_style_text_font(o, font, 0);
        lv_obj_set_style_text_color(o, lv_color_hex(0xFFFFFF), 0);
        lv_label_set_text_static(o, text);
        return o;
      });
    }
  for (int size : {48, 120, std::min(w, h) - 20})
    for (int line : {3, 14})
      for (int turn : {60, 270}) {
        char n[32];
        snprintf(n, sizeof n, "arc_%d_%d_%d", size, line, turn);
        add(n, [=](lv_obj_t *on) {
          lv_obj_t *o = lv_arc_create(on);
          lv_obj_remove_style_all(o);
          lv_obj_set_size(o, size, size);
          lv_obj_set_style_arc_width(o, line, LV_PART_MAIN);
          lv_obj_set_style_arc_color(o, lv_color_hex(0x66CC88), LV_PART_MAIN);
          lv_obj_set_style_arc_opa(o, LV_OPA_COVER, LV_PART_MAIN);
          lv_obj_set_style_arc_rounded(o, true, LV_PART_MAIN);
          lv_arc_set_bg_angles(o, 0, turn);
          return o;
        });
      }
  static lv_point_precise_t slant[2], flat[2];
  slant[0] = flat[0] = {0, 0};
  slant[1] = {(lv_value_precise_t) (w / 2), (lv_value_precise_t) (h / 2)};
  flat[1] = {(lv_value_precise_t) (w / 2), 0};
  for (int line : {2, 6})
    for (const lv_point_precise_t *points : {slant, flat})
      add(std::string(points == slant ? "line_slant_" : "line_flat_") + char('0' + line), [=](lv_obj_t *on) {
        lv_obj_t *o = lv_line_create(on);
        lv_line_set_points(o, points, 2);
        lv_obj_set_pos(o, 8, 8);
        lv_obj_set_style_line_width(o, line, 0);
        lv_obj_set_style_line_color(o, lv_color_hex(0xCC8866), 0);
        return o;
      });
  // Pictures, in the memory a board keeps them in: PSRAM where it has it.
  for (int side : {32, 96, std::min(w, h)}) {
    struct Form { const char *name; lv_color_format_t cf; int scale; lv_opa_t opa; int clip; };
    for (Form f : {Form{"picture", LV_COLOR_FORMAT_RGB565, 256, LV_OPA_COVER, 0}, {"picturemix", LV_COLOR_FORMAT_RGB565, 256, LV_OPA_50, 0},
                   {"picturealpha", LV_COLOR_FORMAT_RGB565A8, 256, LV_OPA_COVER, 0}, {"picturemask", LV_COLOR_FORMAT_A8, 256, LV_OPA_COVER, 0},
                   {"pictureturn", LV_COLOR_FORMAT_RGB565, 300, LV_OPA_COVER, 0}}) {
      add(named(f.name, {side, side}), [=](lv_obj_t *on) -> lv_obj_t * {
        const size_t bytes = size_t(side) * side * (f.cf == LV_COLOR_FORMAT_A8 ? 1 : f.cf == LV_COLOR_FORMAT_RGB565A8 ? 3 : 2);
        auto *data = static_cast<uint8_t *>(heap_caps_aligned_alloc(64, bytes, MALLOC_CAP_SPIRAM));
        if (!data && bytes <= 8192) data = static_cast<uint8_t *>(heap_caps_malloc(bytes, MALLOC_CAP_8BIT));
        if (!data) return nullptr;
        for (size_t i = 0; i < bytes; ++i) data[i] = uint8_t(i * 37);
        pictures.push_back(data);
        static lv_image_dsc_t dsc;
        dsc = {};
        dsc.header.magic = LV_IMAGE_HEADER_MAGIC;
        dsc.header.cf = f.cf;
        dsc.header.w = dsc.header.h = side;
        dsc.header.stride = f.cf == LV_COLOR_FORMAT_A8 ? side : side * 2;
        dsc.data = data;
        dsc.data_size = bytes;
        lv_image_cache_drop(&dsc);
        lv_obj_t *o = lv_image_create(on);
        lv_image_set_src(o, &dsc);
        lv_image_set_scale(o, f.scale);
        lv_obj_set_style_image_opa(o, f.opa, 0);
        lv_obj_set_style_image_recolor(o, lv_color_hex(0xFFFFFF), 0);
        if (f.cf == LV_COLOR_FORMAT_A8) lv_obj_set_style_image_recolor_opa(o, LV_OPA_COVER, 0);
        return o;
      });
    }
  }
  for (Size s : {sizes[1], sizes[3], sizes[4]})
    add(named("layer", s), [=](lv_obj_t *on) {
      lv_obj_t *o = filled(on, s, 12, LV_OPA_COVER);
      lv_obj_set_style_opa_layered(o, LV_OPA_70, 0);
      return o;
    });
  // Objects with next to nothing to draw: what walking through them costs.
  for (int n : {1, 20, 60})
    add("objects_" + to_string(n), [=](lv_obj_t *on) {
      lv_obj_t *o = box(on, std::min(w, 200), std::min(h, 200));
      for (int i = 0; i < n; ++i) lv_obj_set_pos(filled(o, {4, 4}, 0, LV_OPA_COVER), i % 10 * 8, i / 10 * 8);
      return o;
    });
  // And with nothing to draw at all: most of a page is what holds and places the rest.
  for (int n : {20, 60})
    add("bare_" + to_string(n), [=](lv_obj_t *on) {
      lv_obj_t *o = box(on, std::min(w, 200), std::min(h, 200));
      for (int i = 0; i < n; ++i) lv_obj_set_pos(filled(o, {16, 16}, 0, LV_OPA_TRANSP), i % 10 * 18, i / 10 * 18);
      return o;
    });
}

void clear_stage() {
  lv_obj_clean(stage);
  for (uint8_t *p : pictures) heap_caps_free(p);
  pictures.clear();
}

#ifndef CONFIG_IDF_TARGET_ESP32
// The cache of instructions is told to forget, with everything else on the chip held for as long: a core or an interrupt
// that fetches from it meanwhile is a cache error. So from memory that needs no cache.
void IRAM_ATTR forget_instructions() {
  spi_flash_disable_interrupts_caches_and_other_cpu();
  cache_ll_invalidate_all(1, CACHE_TYPE_INSTRUCTION, CACHE_LL_ID_ALL);
  spi_flash_enable_interrupts_caches_and_other_cpu();
}
#endif

// Empties the chip's caches, by reading twice what they hold from the flash: written lines go home by themselves. An
// ESP32 has one for data and instructions alike, the others one for each.
void cool() {
#ifdef CONFIG_CACHE_L2_CACHE_SIZE
  constexpr size_t SIZE = 2 * CONFIG_CACHE_L2_CACHE_SIZE;
#else
  constexpr size_t SIZE = 128 * 1024;
#endif
  static const uint8_t *flash = [] {
    const void *at = nullptr;
    esp_partition_mmap_handle_t handle;  // kept: this is a measuring firmware
    const esp_err_t err = esp_partition_mmap(esp_ota_get_running_partition(), 0, SIZE, ESP_PARTITION_MMAP_DATA, &at, &handle);
    return static_cast<const uint8_t *>(err == ESP_OK ? at : nullptr);
  }();
  if (flash) read_all(flash, SIZE);
#ifndef CONFIG_IDF_TARGET_ESP32
  forget_instructions();
#endif
}

// A scene twice: again and again, when everything it needs is in the chip's caches, and once with those empty (`~cold`).
// A page is between the two: it draws a card and a word of a kind many times, and each of them on another place.
void run_scene(const Scene &scene) {
  lv_obj_t *o = scene.make(stage);
  if (!o) return say("s %s skipped", scene.name.c_str());
  lv_obj_update_layout(stage);
  lv_refr_now(nullptr);
  Frame rounds_[5];
  int made = 0;
  for (auto &kept : rounds_) {
    lv_obj_invalidate(o);
    frame_done = false;
    lv_refr_now(nullptr);
    App.feed_wdt();
    if (frame_done) kept = frame, ++made;
  }
  if (made) {
    std::sort(rounds_, rounds_ + made, [](const Frame &a, const Frame &b) { return a.layout + a.render < b.layout + b.render; });
    char head[48];
    snprintf(head, sizeof head, "s %s", scene.name.c_str());
    say_frame(head, rounds_[made / 2]);
  }
  cool();
  lv_obj_invalidate(o);
  frame_done = false;
  lv_refr_now(nullptr);
  if (frame_done) say_frame(("s " + scene.name + "~cold").c_str(), frame);
  clear_stage();
}

// What the work around a drawing costs, each thing many times and none of it drawn.
void measure_work() {
  constexpr int N = 100;
  lv_obj_t *o = box(stage, 80, 30);
  const auto time = [](const char *name, int n, auto &&work) {
    uint32_t before[draw_meter::COUNTS];
    std::copy(std::begin(draw_meter::counts), std::end(draw_meter::counts), before);
    const uint32_t from = clock_us();
    for (int i = 0; i < n; ++i) work(i);
    const uint32_t us = clock_us() - from;
    uint32_t d[draw_meter::COUNTS];
    for (int i = 0; i < draw_meter::COUNTS; ++i) d[i] = draw_meter::counts[i] - before[i];
    say("o %s %d %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32, name, n, us, d[0], d[1], d[2], d[3],
        d[4], d[5]);
    App.feed_wdt();
  };
  time("colour", N, [&](int i) { lv_obj_set_style_bg_color(o, lv_color_hex(i), 0); });
  time("width", N, [&](int i) { lv_obj_set_width(o, 60 + i % 2); lv_obj_update_layout(o); });
  time("place", N, [&](int i) { lv_obj_set_x(o, 3 + i % 2); lv_obj_update_layout(o); });
  time("make", N, [&](int) { lv_obj_delete(box(stage, 20, 20)); });
  lv_obj_t *label = lv_label_create(stage);
  if (!fonts.empty()) lv_obj_set_style_text_font(label, fonts.front(), 0);
  time("words", N, [&](int i) { lv_label_set_text(label, i % 2 ? "Living room 21.5" : "Kitchen is off"); lv_obj_update_layout(label); });
  clear_stage();
}

enum class Doing : uint8_t { NOTHING, CHIP, DRAW, WRITING, WATCH, PLAY } doing = Doing::NOTHING;
bool measure_asked = false;
size_t play_at = 0;
unsigned play_index = 0;

void tell_board() {
  lv_display_t *display = lv_display_get_default();
  esp_chip_info_t chip;
  esp_chip_info(&chip);
  say("i %s %d %u %d %d %u %u", CONFIG_IDF_TARGET, (int) CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ, (unsigned) chip.revision,
      (int) lv_display_get_horizontal_resolution(display), (int) lv_display_get_vertical_resolution(display),
      (unsigned) heap_caps_get_free_size(MALLOC_CAP_INTERNAL), (unsigned) heap_caps_get_total_size(MALLOC_CAP_SPIRAM));
#ifdef CONFIG_SPIRAM_SPEED
  constexpr int PSRAM_MHZ = CONFIG_SPIRAM_SPEED;
#else
  constexpr int PSRAM_MHZ = 0;
#endif
  say("v %s %d.%d.%d %s %d", ESPHOME_VERSION, LVGL_VERSION_MAJOR, LVGL_VERSION_MINOR, LVGL_VERSION_PATCH, esp_get_idf_version(),
      PSRAM_MHZ);
}

}  // namespace

void SpeedProbe::setup() {
  global_probe = this;
  this->set_timeout(this->starts_after_, [this] { this->measure(); });
}

void SpeedProbe::measure() { measure_asked = true; }

void SpeedProbe::record(const std::string &name, uint32_t ms) {
  hook();
  if (doing != Doing::NOTHING) return ESP_LOGW(TAG, "probe busy");
  const bool outside = heap_caps_get_total_size(MALLOC_CAP_SPIRAM) > 0;
  tape.room = (outside ? 512 * 1024 : 16 * 1024) / 4;
  tape.words = static_cast<uint32_t *>(heap_caps_malloc(tape.room * 4, outside ? MALLOC_CAP_SPIRAM : MALLOC_CAP_8BIT));
  if (!tape.words) return ESP_LOGW(TAG, "probe no room");
  tape.used = 0;
  tape.frames = tape.lost = 0;
  tape.name = name;
  tape.ends = millis() + ms;
  watch_from = clock_us();
  watching = true;
  doing = Doing::WATCH;
}

void SpeedProbe::loop() {
  hook();
  round_from = clock_us();
  switch (doing) {
    case Doing::NOTHING:
      if (!measure_asked || !lv_display_get_default()) break;
      measure_asked = false;
      say("begin");
      tell_board();
      doing = Doing::CHIP;
      break;
    case Doing::CHIP:
      measure_chip();
      // Over everything, so a drawing is that drawing on a plain ground and nothing of the page.
      stage = lv_obj_create(lv_layer_sys());
      lv_obj_remove_style_all(stage);
      lv_obj_set_size(stage, LV_PCT(100), LV_PCT(100));
      lv_obj_set_style_bg_opa(stage, LV_OPA_COVER, 0);
      lv_obj_set_style_bg_color(stage, lv_color_hex(0x101010), 0);
      lv_refr_now(nullptr);
      scenes.clear();
      list_scenes();
      measure_work();
      scene_at = 0;
      doing = Doing::DRAW;
      break;
    case Doing::DRAW:
      if (write_one()) break;
      if (scene_at < scenes.size()) {
        run_scene(scenes[scene_at++]);
        break;
      }
      lv_obj_delete(stage);
      stage = nullptr;
      scenes.clear();
      scenes.shrink_to_fit();
      say("end");
      doing = Doing::WRITING;
      break;
    case Doing::WATCH:
      if (static_cast<int32_t>(millis() - tape.ends) < 0) break;
      watching = false;
      say("watch %s %u %u", tape.name.c_str(), tape.frames, tape.lost);
      play_at = play_index = 0;
      doing = Doing::PLAY;
      break;
    case Doing::PLAY:
      if (write_one() || play(play_at, play_index)) break;
      heap_caps_free(tape.words);
      tape.words = nullptr;
      say("watched %s", tape.name.c_str());
      doing = Doing::WRITING;
      break;
    case Doing::WRITING:
      if (!write_one()) doing = Doing::NOTHING;
      break;
  }
}

void LoopEnd::loop() {
  work_us += clock_us() - round_from;
  ++rounds;
}

}  // namespace esphome::speed_probe
