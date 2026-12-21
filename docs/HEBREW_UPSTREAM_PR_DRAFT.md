# Draft: Add Hebrew localization and right-to-left text support

**Prepared in the user's review branch, not an opened PR.** Updated 2026-12-21. This branch is public; never include credentials or home-network/configuration details. Target upstream `dev`; recheck the head before submission. Automated validation is complete for the pinned candidate; physical validation and explicit user approval remain pending.

## Proposed submission text (English)

### What changes

Add Hebrew as an editor, manager and screen language. Use logical-order UTF-8, language-specific Hebrew glyphs with OFL attribution, direction-aware editor chrome (without mirroring configured tile coordinates), mixed Hebrew/Latin/numeric display handling and Hebrew input/caret support. Retain English/default language behavior and the current upstream room-picker and room-aware auto-layout behavior. Include localization, native, keyboard, editor-direction and firmware-preview regression coverage.

The Hebrew locale remains marked as not fully linguistically reviewed. The contribution excludes user/beta-specific configuration, version/source pinning, camera-port workarounds and the multi-screen deployment experiment. No version bump or release is proposed here.

### Related request

The separate upstream clock-validation bug [#602](https://github.com/MaxGramser/homeassistant_espscreen/issues/602) was reproduced independently before upstream's own clock and cover fixes. It remains open without maintainer comments observed as of 2026-12-21. Current upstream and candidate checks both pass. No Hebrew wishlist item has been verified; check the [official wishlist](https://tessera-maxgramser.on-forge.com/wishlist) before submission and link an existing matching wish if applicable. No new public wish or comment has been authorized.

### Validation

Validated upstream dev `36f3908d26c4f3cd5a0e557ad32e6ab1e2abe573` against integrated candidate `e9c18c617e6727bf9a59e46734185d4c4bd9fcbb` (source `bb8f7330606d46166094feee944ca42ccbd7226c`). [GitHub Actions run 50847309377](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50847309377): Success, 8/8 jobs, 47m 15s. [Compare to dev](https://github.com/MaxGramser/homeassistant_espscreen/compare/dev...lidorb-hash:homeassistant_espscreen:hebrew-upstream-integration?expand=1) reported that branches could be automatically merged on 2026-12-21; this is not a completed PR or merge.

- Original candidate project checks: 18 passed, 1 warned, 0 failed; Python 2,925 tests (19 skipped), C++ 131/131. Untouched upstream baseline: 18 passed, 1 warned, 0 failed; Python 2,920 tests (19 skipped), C++ 129/129. Both passed their translation, packages, board-shape, editor test/lint/type/build, WASM and generated bundle freshness checks. The warning is unchanged firmware numbering; maintainer release/version decision is outstanding. GitHub Actions also issued Node.js deprecation warnings.
- Original translation validator, fonts, native text/caret/keyboard/mixed runs and editor-direction/type tests passed; preview and editor generation succeeded. The current candidate incorporates upstream's official clock and cover corrections, not fork-specific changes to make existing checks pass. Previous intermittent storage sanitizer heap-use-after-free was not reproduced in 20 earlier runs or reported as a failure in this successful run; that is not proof of a fix.
- Four firmware builds and literal margins passed with ESPHome 2026.11.1 (8,126,464 B available per profile):

| Board | English | Hebrew |
| --- | ---: | ---: |
| Guition ESP32-S3-4848S040 (480×480) | 3,733,184 B (45.9%) | 3,764,496 B (46.3%) |
| Guition JC8012P4A1 V3 ESP32-P4 (1280×800) | 4,680,624 B (57.6%) | 4,720,928 B (58.1%) |

- The old P4 beta only (source `2b8462d5d12562fc33be5ee2b1c319790ab0366c`) had 10/10 user-reported focused physical acceptance checks. **No physical validation of the current candidate or of the S3.** The table is compile evidence only. Earlier Hebrew build results are retained in [review notes](HEBREW_UPSTREAM_REVIEW.md).
- The staged locale matched 4,876 indexed English entries including metadata and arrays, preserved 4,864 retained entries, added 12 and removed 3; placeholder and original translation validation passed. Linguistic review remains pending (`checked: false`).

### Remaining verification and submission gates

- [x] Guarded integration and normal preview/editor generation on pinned dev; original candidate and untouched upstream checks pass.
- [x] Original translations, native and editor focused checks; four EN/HE firmware builds, sizes recorded.
- [ ] User-approved physical test on current candidate (P4 and S3), with configuration backup and rollback; do not modify the installed beta without explicit permission. Test boot, EN fallback, RTL/mixed labels, font punctuation, keyboard/caret/touch, navigation, light/climate, grid coordinates and zoom dock, new/existing/empty/cleared room picker, room-aware auto-layout, and reboot persistence. Record exact board/build and outcomes individually. If not performed explicitly disclose.
- [ ] Full native-language review and translation metadata decision.
- [ ] Recheck upstream dev and compare, and verify related wishlist if applicable immediately before submission.
- [ ] Obtain explicit approval before opening even a draft PR; no public posting, release or issue response is authorized yet.

## Before opening

Use the actual PR template, target `dev`, link related bug/wish only where applicable and describe actual validation/limitations. Do not mark unmet physical or linguistic checks as passed. No change to upstream, main, installed software or hardware is authorized by this draft.
