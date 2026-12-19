# Hebrew text on the screens

## Symptom

Hebrew is not yet a screen language. Adding translated strings alone would not make a Hebrew name or a mixed Hebrew
and numeric label readable on the glass. The editor and the add-on have separate translation paths.

## What we know (2026-12-19)

- At `f4f30b3d`, the Unicode character maps of both bundled text fonts, Roboto-400.ttf and Roboto-500.ttf, contain
  zero mapped characters in U+0590 through U+05FF. The Hebrew letters cannot be drawn with those fonts.
- The language-specific font lists in `packages/core.yaml` and `screen_manager/app/drawn_text.py` only name Cyrillic.
  The add-on's drawable-text filter therefore also needs Hebrew support. Keep the original logical text for values
  sent back to Home Assistant.
- The firmware builds a single language table, while the browser preview builds all the tables
  (`components/smart_display/screen_text_gen.py`). Both drawing paths must agree.
- Noto Sans Hebrew Regular and Bold, version 3.000, are now stored in `fonts/`, unmodified from the system Noto fonts
  package (upstream: https://github.com/notofonts/hebrew). Each has all 27 Hebrew letter forms, geresh, gershayim and
  the shekel sign; `tests/test_hebrew_fonts.py` checks the font maps. Their combined source size is 54,048 bytes.
  This is not the compiled flash cost. Neither font is wired into firmware yet; the current build is unchanged.

## Ruled out

Copying English's translation file alone, or reversing strings on the server, is not a complete fix. Reversal would
break mixed text, numbers and values that have to round-trip to Home Assistant. The existing Roboto fonts cannot
supply Hebrew glyphs without another font.

## Candidates

- Use the Hebrew-only fallback glyphs for the existing font roles, conditional on the screen language, retaining
  the existing fonts for Latin characters. Check how the pinned ESPHome font generator and the host font generator
  handle the fallback. Keep the same glyph policy in the add-on and the translation check.
- Evaluate LVGL's bidirectional rendering on the pinned version and enable it in both firmware and the host preview
  if the result is correct. Keep strings in logical Unicode order. Choose direction for labels and alignment without
  reversing the page layout accidentally; mirror navigation and editor controls intentionally.
- Add a Hebrew translation file with the Hebrew plural forms, CLDR calendar, and Home Assistant's translated state
  words. The editor, firmware generator, add-on and validation tool must agree. A Hebrew keyboard is a separate
  keyboard layout and needs its own input and cursor tests.

## Deciding experiment

Build a Hebrew-labeled test screen and the same screen in the host preview. Draw the following logical strings through
the ordinary tile and label paths, not a special card:

- `שלום עולם`
- `טמפרטורה 24.5°C`
- `מזגן AC 2`
- `דוד פועל (12:30)`
- `מחיר 120 ₪`

Check the Hebrew reading order, Latin and numeric runs, punctuation, final letters, truncation and alignment. Before
enabling the language, check dynamic names, state labels, calendar and keyboard round trips, compare the English
build to its baseline, and measure the flash size on a 4 MB board as well as the larger boards. An actual board test
and an editor preview test are both needed. No hardware build or visual validation has been done yet.

## Pointers

`docs/TRANSLATING.md`, `docs/RESPONSIVE.md`, `docs/KEYBOARD.md`, `packages/core.yaml`,
`screen_manager/app/drawn_text.py`, `screen_manager/app/i18n.py`, `components/smart_display/screen_text_gen.py`,
`web/src/i18n.ts`, `web/wasm/`, `tools/i18n.py`, `tests/test_language_region.py`, and
`tests/test_hebrew_fonts.py`.
