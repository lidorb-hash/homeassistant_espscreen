#pragma once
// What LVGL draws in a frame, counted the same way on a board and in the preview (docs/SIMULATOR.md, "The meter").
// On a board speed_probe.cpp puts a clock beside every count, which gives the price of each kind of drawing; the
// preview (web/wasm/pace.h) has the counts and no clock worth anything, and pays those prices. Both read a drawing
// with measure() below, so a price always stands for the same thing on both sides.
//
// It knows LVGL's draw tasks and nothing of a board, a page or what a time is: `tick` and `drawn` are the owner's.
// Proven by tests/test_simulator.py (the counts of known drawings in the preview) and on boards (simulator/boards).
#include <algorithm>
#include <cstdint>

#include "lvgl.h"
#include "src/core/lv_global.h"
#include "src/draw/lv_draw_private.h"
#include "src/misc/lv_area_private.h"

namespace draw_meter {

// The kinds that LVGL's software renderer draws by a path of its own, so each has its own price. The order is the wire's
// (simulator/prices.mjs has the same names): new ones go at the end.
enum Kind : uint8_t {
  FILL,        // a plain rectangle, opaque
  FILL_ROUND,  // with rounded corners
  FILL_MIX,    // see-through, square or round
  FILL_GRAD,   // a gradient
  BORDER,      // square
  SHADOW,
  LABEL,
  IMAGE,       // opaque pixels, copied
  IMAGE_MIX,   // with alpha, a mask, a recolour or opacity
  IMAGE_TURN,  // scaled or turned
  ARC,
  LINE,
  TRIANGLE,
  LAYER,       // a part drawn in a buffer of its own and blended back
  VECTOR,
  OTHER,
  BORDER_ROUND,  // through masks, five times as dear on a CYD as a square one
  KINDS
};

// A drawing in numbers. `px`: the pixels of it that are inside the strip being drawn. `rows`: how many lines (of a
// label: letters) the renderer goes through. `part`: the pixels that cost more than the rest (the lines of the rounded
// corners, a border's own ring, the letters' boxes, an arc's ring, a line's body, a shadow's blurred edge).
struct Measure {
  Kind kind = OTHER;
  uint32_t px = 0, rows = 0, part = 0;
};

struct Sum {
  uint32_t n = 0, px = 0, rows = 0, part = 0, us = 0;
  void add(const Measure &m, uint32_t took) { ++n; px += m.px; rows += m.rows; part += m.part; us += took; }
};

inline uint32_t size_of(const lv_area_t &a) { return uint32_t(lv_area_get_width(&a)) * lv_area_get_height(&a); }

inline uint32_t letters_in(const char *text, uint32_t most) {
  uint32_t n = 0, bytes = 0;
  for (; text && *text && bytes < most; ++text, ++bytes) n += (*text & 0xC0) != 0x80;
  return n;
}

inline Measure measure(const lv_draw_task_t *t) {
  Measure m;
  lv_area_t seen;
  const bool any = lv_area_intersect(&seen, &t->_real_area, &t->clip_area);
  const int32_t wide = any ? lv_area_get_width(&seen) : 0, high = any ? lv_area_get_height(&seen) : 0;
  const int32_t w = lv_area_get_width(&t->area), h = lv_area_get_height(&t->area);
  m.px = uint32_t(wide) * high;
  m.rows = high;
  // How many of the lines in sight lie within `r` of the top or the bottom.
  const auto corner_lines = [&](int32_t r) -> uint32_t {
    r = std::min(r, std::min(w, h) / 2);
    if (!any || r <= 0) return 0;
    const int32_t top = std::min(seen.y2, t->area.y1 + r - 1) - seen.y1 + 1;
    const int32_t bottom = seen.y2 - std::max(seen.y1, t->area.y2 - r + 1) + 1;
    return std::max(top, int32_t(0)) + std::max(bottom, int32_t(0));
  };
  switch (t->type) {
    case LV_DRAW_TASK_TYPE_FILL: {
      const auto *d = static_cast<const lv_draw_fill_dsc_t *>(t->draw_dsc);
      const uint32_t corners = corner_lines(d->radius);
      m.part = corners * wide;
      m.kind = d->grad.dir != LV_GRAD_DIR_NONE ? FILL_GRAD
               : d->opa < LV_OPA_MAX           ? FILL_MIX
               : corners                       ? FILL_ROUND
                                               : FILL;
      break;
    }
    case LV_DRAW_TASK_TYPE_BORDER: {
      const auto *d = static_cast<const lv_draw_border_dsc_t *>(t->draw_dsc);
      m.kind = d->radius > 0 ? BORDER_ROUND : BORDER;
      const lv_area_t inner = {t->area.x1 + d->width, t->area.y1 + d->width, t->area.x2 - d->width, t->area.y2 - d->width};
      lv_area_t hole;
      const bool hollow = any && inner.x1 <= inner.x2 && inner.y1 <= inner.y2 && lv_area_intersect(&hole, &inner, &seen);
      m.part = m.px - (hollow ? size_of(hole) : 0);
      m.rows = corner_lines(std::max<int32_t>(d->radius, d->width));
      break;
    }
    case LV_DRAW_TASK_TYPE_BOX_SHADOW: {
      const auto *d = static_cast<const lv_draw_box_shadow_dsc_t *>(t->draw_dsc);
      m.kind = SHADOW;
      m.part = uint32_t(d->width) * d->width;
      break;
    }
    case LV_DRAW_TASK_TYPE_LABEL: {
      const auto *d = static_cast<const lv_draw_label_dsc_t *>(t->draw_dsc);
      m.kind = LABEL;
      const uint32_t line = d->font ? lv_font_get_line_height(d->font) : 0;
      // A strip that cuts through a label draws the letters of the lines in it: their share of its height, and a line
      // that is cut is drawn whole, letter by letter, in both strips.
      const uint32_t lines = std::max<uint32_t>(1, line ? (h + line / 2) / line : 1);
      const uint32_t shown = line ? std::min<uint32_t>(lines, high / line + (high % line ? 1 : 0)) : 1;
      m.rows = any ? letters_in(d->text, d->text_length) * shown / lines : 0;
      m.part = uint32_t(uint64_t(m.rows) * line * line / 2 * std::min<uint32_t>(high, shown * line) / std::max<uint32_t>(1, shown * line));
      break;
    }
    case LV_DRAW_TASK_TYPE_LETTER:
      m.kind = LABEL;
      m.rows = 1;
      m.part = m.px;
      break;
    case LV_DRAW_TASK_TYPE_LAYER:
    case LV_DRAW_TASK_TYPE_IMAGE: {
      const auto *d = static_cast<const lv_draw_image_dsc_t *>(t->draw_dsc);
      const bool turned = d->rotation || d->scale_x != LV_SCALE_NONE || d->scale_y != LV_SCALE_NONE || d->skew_x || d->skew_y;
      const auto cf = static_cast<lv_color_format_t>(d->header.cf);
      const bool mixed = d->opa < LV_OPA_MAX || d->recolor_opa > LV_OPA_MIN || d->clip_radius || d->bitmap_mask_src ||
                         lv_color_format_has_alpha(cf);
      m.kind = turned ? IMAGE_TURN : t->type == LV_DRAW_TASK_TYPE_LAYER ? LAYER : mixed ? IMAGE_MIX : IMAGE;
      m.part = m.px * lv_color_format_get_bpp(cf) / 8;
      break;
    }
    case LV_DRAW_TASK_TYPE_ARC: {
      const auto *d = static_cast<const lv_draw_arc_dsc_t *>(t->draw_dsc);
      m.kind = ARC;
      int32_t turn = int32_t(d->end_angle) - int32_t(d->start_angle);
      if (turn < 0) turn += 360;
      const uint32_t ring = uint32_t(turn) * 314 / 18000 * (d->radius - std::min<int32_t>(d->width, d->radius) / 2) * d->width;
      const uint32_t whole = std::max<uint32_t>(1, size_of(t->_real_area));
      m.part = uint32_t(uint64_t(ring) * m.px / whole);
      break;
    }
    case LV_DRAW_TASK_TYPE_LINE: {
      const auto *d = static_cast<const lv_draw_line_dsc_t *>(t->draw_dsc);
      m.kind = LINE;
      m.part = uint32_t(std::max<int32_t>(wide, high)) * d->width;
      break;
    }
    case LV_DRAW_TASK_TYPE_TRIANGLE: m.kind = TRIANGLE; break;
#if LV_USE_VECTOR_GRAPHIC
    case LV_DRAW_TASK_TYPE_VECTOR: m.kind = VECTOR; break;
#endif
    default: break;
  }
  return m;
}

// What the work around a drawing is counted by: each of these is called by LVGL from another of its files, so the
// linker can put a counter in between (-Wl,--wrap, WRAPS in __init__.py).
enum Count : uint8_t {
  STYLES,       // a style property set on an object
  MARKS,        // an area marked to be drawn again
  TEXTS,        // a text measured
  OBJECTS,      // an object made
  LAYOUTS,      // a flex or grid layout worked out
  EVENTS,       // an event sent to an object
  COUNTS
};
inline uint32_t counts[COUNTS] = {};

// The owner's: a clock in microseconds, and what to do with a drawing that is done.
inline uint32_t (*tick)() = nullptr;
inline void (*drawn)(const Measure &, uint32_t us) = nullptr;

constexpr int UNITS = 3;
inline int32_t (*own_dispatch[UNITS])(lv_draw_unit_t *, lv_layer_t *) = {};

// LVGL has a draw unit take the next task of a layer, and without threads the unit has drawn it when it returns: the
// one that is finished now and was not before.
inline int32_t dispatch(int which, lv_draw_unit_t *unit, lv_layer_t *layer) {
  const lv_draw_task_t *before[UNITS] = {};
  int n = 0;
  for (auto *t = layer->draw_task_head; t && n < UNITS; t = t->next)
    if (t->state == LV_DRAW_TASK_STATE_FINISHED) before[n++] = t;
  const uint32_t from = tick();
  const int32_t taken = own_dispatch[which](unit, layer);
  const uint32_t took = tick() - from;
  if (taken <= 0) return taken;
  for (auto *t = layer->draw_task_head; t; t = t->next) {
    if (t->state != LV_DRAW_TASK_STATE_FINISHED || std::find(before, before + n, t) != before + n) continue;
    drawn(measure(t), took);
    break;
  }
  return taken;
}

// Puts the meter between LVGL and its draw units. Once, after lv_init().
inline void watch(uint32_t (*clock)(), void (*on_drawn)(const Measure &, uint32_t)) {
  tick = clock;
  drawn = on_drawn;
  static int32_t (*const through[UNITS])(lv_draw_unit_t *, lv_layer_t *) = {
      [](lv_draw_unit_t *u, lv_layer_t *l) { return dispatch(0, u, l); },
      [](lv_draw_unit_t *u, lv_layer_t *l) { return dispatch(1, u, l); },
      [](lv_draw_unit_t *u, lv_layer_t *l) { return dispatch(2, u, l); }};
  int i = 0;
  for (auto *u = LV_GLOBAL_DEFAULT()->draw_info.unit_head; u && i < UNITS; u = u->next) {
    if (!u->dispatch_cb || own_dispatch[i]) continue;
    own_dispatch[i] = u->dispatch_cb;
    u->dispatch_cb = through[i++];
  }
}

}  // namespace draw_meter
