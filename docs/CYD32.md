# CYD ESP32-2432S032C, 3.2 inch

The 3.2-inch "Cheap Yellow Display" with a capacitive touch panel: an ESP32-WROOM-32 with 4 MB of flash and no PSRAM, a
320 × 240 ST7789V display and a GT911 touch panel, in `packages/boards/cyd-2432s032c.yaml`. What it shares with the
2.8-inch CYD is `packages/hardware/sunton-cyd.yaml`.

## Which board it is

The back says only **ESP32-2432S032**, and three boards carry that name:

| Board | Touch panel | How to tell |
| --- | --- | --- |
| ESP32-2432S032**C** | GT911, capacitive | a small orange flat cable from the glass with a chip marked GT911 |
| ESP32-2432S032R | XPT2046, resistive | the chip U3 is on the board, beside the BOOT key |
| ESP32-2432S032N | none | neither |

This board file is for the C only.

The firmware of the 2.8-inch CYD starts on this board and draws its picture, but **the glass stays dark and touch does
nothing**: the backlight is on another pin.

## What differs from the 2.8-inch CYD

| | ESP32-2432S028 | ESP32-2432S032C |
| --- | --- | --- |
| Display controller | ILI9341 (some ST7789V or ILI9342) | ST7789V, colours inverted |
| Backlight | GPIO21 | GPIO27 |
| Touch | XPT2046 over SPI, calibrated on the first start | GT911 over I2C (SDA GPIO33, SCL GPIO32), nothing to calibrate |
| GPIO21 | the backlight | the GT911's interrupt, not used |
| GPIO25 | the touch panel's clock | the GT911's reset, not used |

The display's pins, the RGB LED (GPIO4, 16 and 17) and the BOOT key (GPIO0) are the same.

Of the pins on its connectors GPIO22 is free; GPIO21 belongs to the touch panel.

The GT911's interrupt is left out on purpose: with one, ESPHome stops polling the panel, and no touch came in.

## Tried on the board

On one board, 2027-01-02, with an ESP32 of revision 3.1:

- The backlight, the colours and the whole picture, lying down: good to the eye, steady and without stripes.
- Touch: taps reach the tile under the finger, with nothing to calibrate.
- The firmware takes 93 % of a slot, as on the 2.8-inch CYD.

Not tried yet: standing up, a long run, the speaker, the microSD slot and the battery.

