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
  This is not the compiled flash cost.
- The five shared text roles and the optional large title now select 30 extra glyphs from the Noto Hebrew faces
  only for a Hebrew firmware language. The add-on's script table has the same characters, and the preview generator
  will include them when the Hebrew translation exists. No language file is enabled yet; the extra glyph list is
  empty in every currently selectable language. The pinned ESPHome 2026.11.1 font source checks and rasterizes each
  extra face's explicitly listed codepoints, so an empty extra contributes no glyphs. Tests check both weights,
  language selection, the six roles and logical-order text filtering. Firmware and WASM binaries are not rebuilt yet.

- The conditional Hebrew build flag now enables LVGL 9.6.0 BiDi, and the shared direction helper selects AUTO for
  Hebrew roots, overlays and direct drawing. AUTO is not an explicit RTL layout direction, so it does not reverse the
  grid or flex layout. The preview compiles BiDi for all languages and selects direction from its actual language.
- A native C probe of the pinned LVGL 9.6.0 `lv_bidi.c`, linked with its own UTF-8 helpers and standard-library memory
  shims, produced the expected visual order for Hebrew words, mixed Latin name and temperature. It also exposed a
  blocker: `דוד פועל (12:30)` became `(30:12)` in the visual output; dates separated by slashes, negative values and
  percentages also moved or reversed in some contexts. This is an algorithm probe, not a render or full LVGL build.
  Explicit U+200E LEFT-TO-RIGHT MARK surrounding numeric runs fixed all 13 mixed test inputs in the follow-up probe;
  the pinned LVGL text code recognizes U+200E as a non-rendered marker. Removing the colon from the global neutral
  characters was tried and rejected because it broke other strings, including a parenthesized time before Hebrew.
- `screen_text_runs.h` now inserts these marks in a display copy, without reordering the original UTF-8. The shared
  tile, page header, detail, settings and effects labels use it, as does `draw_text::label` for unselected direct text.
  The adapter is idempotent and leaves non-Hebrew text unchanged. It does not change editable text or roller values.
  The C++ unit test covers 23 strings, repeated marking and malformed UTF-8. The probe runs the actual adapter and
  the pinned LVGL algorithm: 7 of 11 raw cases fail, all 17 adapted cases pass.
  Reproduce with `python3 tools/probe_hebrew_bidi.py /path/to/lvgl-9.6.0`; `--require-unmarked` also fails on raw failures.

- A non-selectable Hebrew draft in `screen_manager/translations/drafts/he.json` now covers all 636 screen texts and all 801 add-on texts, including the add-on's 92 screen messages.
  The editor draft covers all 3,194 messages across all 70 groups. Tests require all English keys, placeholders,
  plural forms and the reserved-character checks for Vue I18n. The web UI is not yet mirrored or rendered in Hebrew.
  The calendar and number defaults come from the project's CLDR script, with distinct two-character weekdays.
  The Hebrew state words are provisional until refreshed against Home Assistant. The three integer plural forms
  (one, two, other) agree across the firmware, add-on and editor rules. The translation width checker now measures
  Hebrew glyph runs with the Noto fallback rather than missing glyphs in Roboto. The draft's automated checks
  verify coverage, placeholders, plural forms, backticked identifiers, glyphs, representative tile widths and native compilation of the generated
  translation table, not a full screen build.

- A candidate Hebrew keyboard is now implemented as an explicitly selectable layout in `keyboard.h`, with 27 letter
  forms, Hebrew punctuation and a language key to switch between it and QWERTY without altering logical text.
  The native keyboard test passed on six board shapes across both layouts and all three pages; the glyph test passed.
  The ordinary callers still select QWERTY. The caret planner now takes the position table of the pinned LVGL
  BiDi algorithm for each Hebrew line and the field hit-test uses the same logical boundary offsets.
  The native test and the probe with the unmodified LVGL C algorithm passed (pure Hebrew, mixed Latin/numbers,
  time with punctuation, masked text, keyboard-only and text-entity planners). Reproduce with
  `python3 tools/probe_hebrew_caret.py /path/to/lvgl-9.6.0`. The widths in that probe are synthetic.
  Real glyph advances, clipping, ambiguous run boundaries, touch and round trips through Home Assistant remain
  to be validated. The firmware and preview have not been rebuilt.
- The editor RTL source audit found that setting HTML direction alone would mirror CSS grid column indices while
  `TileCard.vue` and `DevicePage.vue` still use physical column numbers. `Sidebar.vue` and `Drawer.vue` compute
  widths from fixed physical edges; `LayoutView.vue` assumes nonnegative LTR scrollLeft and `PageMap.vue` uses
  physical X coordinates. The shell and inspector must mirror separately from these coordinate surfaces; technical
  strings need LTR isolation. No built editor assets have been changed.

## Isolated editor bench (2026-12-19)

- The read-only GitHub Actions bench first built the unchanged editor: 173 test files / 1,579 tests passed. The RTL shell changes in `2e43b24d` then passed 174 files / 1,582 tests, lint, TypeScript and Vite in run [50538734923](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50538734923).
- The bench sets the document and Reka provider direction, mirrors the navigation and inspector shell and measures panel drags from the appropriate fixed edge. Page rows, device grids and map scroll coordinates retain LTR; the page header inherits the editor direction. Technical pre/code content remains LTR. The direction tests cover locale fallback, pointer widths and physical arrow keys.
- The 55 built files were downloaded from the successful run; changed blobs match their Git object hashes. The Hebrew draft is copied to the active translation directory **only in this isolated bench branch** so the source matches the generated editor. No firmware binary was rebuilt; the included WASM preview is not a new Hebrew firmware build. The RTL stylesheet has not yet had a real-browser geometry or visual check. Do not deploy to the home or merge this bench into a release before those checks.

- Real Chrome geometry run [50539628315](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50539628315) passed the Hebrew and English desktop and Hebrew phone cases: both panel sides, keyboard resizing, unchanged physical cell order, and the mobile sheet. The captured screenshots showed the mixed-script SVG top bar inheriting LTR and the floating LayoutBot key sitting over the mirrored sidebar. This follow-up sets base direction per text run in the SVG and measures its ink from the physical left, and uses a logical inline-end for the floating assistant. New checks inspect actual SVG character coordinates and assistant position. The follow-up has not yet passed its own browser run.

- The second real-browser run [50540017005](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50540017005) passed the mixed SVG character order and floating assistant checks. The screenshots exposed a clipped zoom control: align it to logical inline-end rather than the physical right. Marquee labels now follow the first strong Hebrew/Latin character, including logical scroll direction and duplicated text. The bench adds a square 480×480 Guition ESP32-S3-4848S040 catalog fixture with mixed-script switch labels and zoom interaction checks; this is an editor mockup, not physical glass. A new read-only workflow builds the S3 target in English and Hebrew with placeholder secrets and reports OTA-slot and Xtensa literal margins, beside the existing ESP32-P4 V3 benchmark. No installable binaries are published.

## Ruled out

Copying English's translation file alone, or reversing strings on the server, is not a complete fix. Reversal would
break mixed text, numbers and values that have to round-trip to Home Assistant. The existing Roboto fonts cannot
supply Hebrew glyphs without another font.

## Candidates

- Check the newly wired Hebrew fallback in real generated glyph tables, including baseline and flash measurements.
  The translation check already reads the script list from the core; measure Hebrew widths with the fallback face
  before adding the language.
- Validate the new adapter in real renders, including text width, ellipsis and alignment. Audit remaining specialized
  labels and controls, cursor behavior and round trips. Keep strings in logical Unicode order. Mirror navigation and
  editor controls intentionally after testing direction.
- Review the complete draft, verify state words against Home Assistant and test real UI renders
  before promoting the language. The Hebrew keyboard candidate needs visual input and cursor tests before a caller selects it.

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
