"""A measuring firmware's own part (docs/SIMULATOR.md, "Measuring a board"): how fast a board's chip, its memory, LVGL's
every kind of drawing and its panel are. tools/measure_board.py builds a board's own firmware with this beside it, reads
what it says and writes simulator/boards/<board>.json. No board's YAML names it, so no screen anybody uses has it.

    speed_probe:
      starts_after: 20s   # the first measurement, once the screen is up
"""
import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.const import CONF_ID

CODEOWNERS = ["@MaxGramser"]
DEPENDENCIES = ["esp32", "lvgl"]

speed_probe_ns = cg.esphome_ns.namespace("speed_probe")
SpeedProbe = speed_probe_ns.class_("SpeedProbe", cg.Component)
LoopEnd = speed_probe_ns.class_("LoopEnd", cg.Component)

CONF_STARTS_AFTER = "starts_after"
CONF_LOOP_END = "loop_end_id"

# What draw_counts.cpp counts, for this build and for the preview's (web/wasm/build.py).
WRAPS = ("lv_obj_set_local_style_prop", "lv_inv_area", "lv_obj_class_create_obj", "lv_layout_apply", "lv_obj_send_event",
         "lv_text_get_size_attributes")
# ESPHome's timers run before the components in a round of the loop, outside either end's loop().
SCHEDULER = "_ZN7esphome9Scheduler4callEj"

CONFIG_SCHEMA = cv.Schema({
    cv.GenerateID(): cv.declare_id(SpeedProbe),
    cv.GenerateID(CONF_LOOP_END): cv.declare_id(LoopEnd),
    cv.Optional(CONF_STARTS_AFTER, default="20s"): cv.positive_time_period_milliseconds,
}).extend(cv.COMPONENT_SCHEMA)


async def to_code(config):
    for wrap in (*WRAPS, SCHEDULER):
        cg.add_build_flag(f"-Wl,--wrap={wrap}")
    probe = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(probe, config)
    cg.add(probe.set_starts_after(config[CONF_STARTS_AFTER]))
    end = cg.new_Pvariable(config[CONF_LOOP_END])
    await cg.register_component(end, {})
