// The counters of draw_meter.h, between LVGL's files (-Wl,--wrap). For a screen's build and for the preview's.
#include "draw_meter.h"
#include "src/misc/lv_text_private.h"

extern "C" {
#define COUNTED(result, name, count, params, args) \
  result __real_##name params; \
  result __wrap_##name params { \
    ++draw_meter::counts[draw_meter::count]; \
    return __real_##name args; \
  }
COUNTED(void, lv_obj_set_local_style_prop, STYLES,
        (lv_obj_t * o, lv_style_prop_t p, lv_style_value_t v, lv_style_selector_t s), (o, p, v, s))
COUNTED(lv_result_t, lv_inv_area, MARKS, (lv_display_t * d, const lv_area_t *a), (d, a))
COUNTED(lv_obj_t *, lv_obj_class_create_obj, OBJECTS, (const lv_obj_class_t *c, lv_obj_t *p), (c, p))
COUNTED(void, lv_layout_apply, LAYOUTS, (lv_obj_t * o), (o))
COUNTED(lv_result_t, lv_obj_send_event, EVENTS, (lv_obj_t * o, lv_event_code_t c, void *p), (o, c, p))
COUNTED(void, lv_text_get_size_attributes, TEXTS,
        (lv_point_t * r, const char *t, const lv_font_t *f, lv_text_attributes_t *a), (r, t, f, a))
#undef COUNTED
}
