# Draft: Add Hebrew localization and right-to-left text support

**Private-to-the-review-process draft in the user's review branch (not an opened PR).** Prepared 2026-12-21. This branch is public; do not include credentials, personal configuration or network data. Intended base: upstream `dev`. Recheck its head before submission. Do not submit until the required validation and explicit user approval.

## Proposed submission text (English)

### What changes

Add Hebrew as an editor, manager and screen language. Use logical-order UTF-8, language-specific Hebrew glyphs with the OFL notice, RTL editor chrome (without mirroring configured tile coordinates), mixed Hebrew/Latin/numeric display handling and Hebrew input/caret support. Retain English/default language behavior and current upstream screen features. Include localization, native, keyboard, editor-direction and firmware-preview regression coverage.

The Hebrew locale remains marked as not fully linguistically reviewed. The contribution deliberately excludes the user's private/beta-specific configuration, version or source pinning, camera-port workaround and multi-screen deployment experiment.

### Related request

The upstream clock-validation bug [#602](https://github.com/MaxGramser/homeassistant_espscreen/issues/602) is separate from this feature. It was independently reproduced before upstream incorporated relevant clock and cover fixes; it was still open without comments at the last check. No Hebrew wishlist item has been verified. Before submitting, search the official [wishlist](https://tessera-maxgramser.on-forge.com/wishlist); link an existing matching wish if applicable. No new public wishlist entry or comment is authorized.

### Validation

**Historical evidence only (not current CI):**
- Old beta: user reported 10/10 focused physical acceptance checks on Guition JC8012P4A1 V3 (ESP32-P4, 1280×800) only, source `2b8462d5d12562fc33be5ee2b1c319790ab0366c`. No physical validation of the current upstream integration or the S3.
- Earlier source `82fb0917`: four English/Hebrew firmware builds compiled on the P4 and Guition ESP32-S3-4848S040; corrected Hebrew source `aaa892006a94eba119f7d44869477fba4eff4a1c` passed both Hebrew builds and focused checks ([run 50658100200](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50658100200)). S3 evidence is compilation only.
- Earlier candidate full checks still had three clock-related failures, independently reproduced in upstream ([comparison](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50664745265)). The storage sanitizer once reported a heap-use-after-free; 20 later original sanitizer-enabled runs did not reproduce it ([diagnostic](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50671136312)). This does not prove a fix.
- Earlier cover runtime test failure matched an untouched upstream rebuild ([control](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50696180925)). Upstream subsequently corrected the expected glyph and clock checks in its own commits. No fork-specific test expectation change is required.

**Current target and remaining required validation:**

At preparation, upstream dev was `36f3908d26c4f3cd5a0e557ad32e6ab1e2abe573`; integration remains `5f1c737ade5984a87f2249725fb2ecc92f6f6a6c`. The reconciliation workflow has not run against the current target. Its ordinary push runs were not created, including the owner-authenticated commit. Therefore current CI, WASM/editor build and hardware checks are **not verified** and this draft is **not ready for submission**.

The staged review locale matches 4,876 indexed English entries (including metadata; arrays indexed), preserving all 4,864 retained entries from the prior Hebrew file, adding 12 and removing 3. This structure/placeholder check is not the upstream locale validator or a linguistic review. See [review notes](HEBREW_UPSTREAM_REVIEW.md).

Replace the pending items below with exact run links and results before submission:
- [ ] Guarded integration on the current dev; only intentional Hebrew source changes.
- [ ] Unchanged upstream and integrated candidate full checks, including original clock guards; compare actual results and investigate sanitization if it recurs.
- [ ] Original translation validator, fonts/glyphs, native text/caret/run/keyboard, editor direction/lint/types.
- [ ] Unmodified original WASM suite including Hebrew renderer coverage; atomic preview/editor generation and freshness.
- [ ] Four firmware compilations: P4 EN/HE and S3 EN/HE, with sizes recorded for the exact candidate.
- [ ] Physical test (separate from build evidence): P4 current candidate and S3 only with user permission; if not tested explicitly disclose.
- [ ] New room-picker and room-aware auto-layout behavior in EN/HE, including mixed room names, empty room list, adding/selecting/clearing rooms, layout offer placeholders, and zoom dock direction/physical grid geometry.
- [ ] Full native-language review/metadata decision.

- [ ] This pull request targets `dev`.
- [ ] I linked a related bug or website wish when applicable.
- [ ] I described relevant tests and limitations.

## Before opening

Obtain the user's explicit permission before posting this PR, commenting publicly, submitting a wishlist item, publishing firmware, modifying installed software, or performing physical validation. Use the exact final source commit and actual evidence. Do not mark the checkboxes merely to submit.
