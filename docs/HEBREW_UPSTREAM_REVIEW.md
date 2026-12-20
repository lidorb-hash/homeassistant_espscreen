# Hebrew / right-to-left support — upstream review preparation

Prepared on 2026-12-20. This is a working review brief, not an open pull request, not a release and not an installation guide. The installed Hebrew beta remains on its immutable source pin. The separate two-screen experiment is not part of this proposal.

## Proposed contribution

- Hebrew locale for the editor, add-on and firmware, using logical UTF-8 text end to end.
- Right-to-left editor shell with physical layout coordinates, page grid and technical identifiers kept stable.
- Language-specific Hebrew glyphs (Noto Sans Hebrew with its accompanying OFL notice); no extra Hebrew glyphs in other language builds.
- LVGL text direction and numeric-run handling, including times, temperature and mixed Hebrew/Latin labels.
- Hebrew keyboard and caret placement work, subject to further physical validation.
- Automatic translation coverage/placeholder checks, native text tests, editor direction checks and preview tests.

The proposed contribution retains Tessera's existing licensing and attribution. Fork-specific source pinning, packaging, isolated profile import, separate camera port, personal layout/configuration and the multi-screen beta experiment are deliberately excluded. No home-network data or credentials are included.

## Evidence from the existing beta

The tested source is `2b8462d5d12562fc33be5ee2b1c319790ab0366c` (manager baseline 0.4.124, original screen firmware reported as 0.77.0). This is not evidence that a future integration on upstream dev passes.

- The 10.1-inch Guition JC8012P4A1 V3 (ESP32-P4, 1280×800 landscape): the user reported 10/10 focused physical checks passed (Hebrew labels, RTL, mixed text, time/numbers/temperature, light switching, climate, navigation, touch, persistence after reboot and live camera). The beta's separate camera port required a local firewall rule; this is not an upstream camera feature change.
- Guition ESP32-S3-4848S040 (480×480): English and Hebrew firmware compiled successfully on the prior baseline; no physical Hebrew test yet.
- Previous bench: English/Hebrew editor browser geometry, WASM renderer, native text/keyboard tests, translation checks, and ARM64 beta packaging passed on the old baseline. See the linked [acceptance checklist](HEBREW_BETA_ACCEPTANCE.md) and historical workflow links there. The full localization review, broader device stability, keyboard touch and small-board flash margin are still open.

## Upstream integration gate (must be completed before submission)

The upstream PR template targets `dev`, not `main`. Current inspected dev: `e8987186136d508f32169f83c18d484265e6a23a`, 276 upstream commits beyond the old common base. The old Hebrew translation misses 277 current English keys, contains 47 obsolete keys, and 12 previously translated English values have changed. A refreshed [Hebrew translation candidate](../review/he-dev-candidate.json) is now staged for that exact dev snapshot. It includes all missing/changed translations and omits obsolete keys; the committed file was checked against the 4,821 flattened English entries for matching keys and placeholder names. Translation remains unchecked pending linguistic and native-format review. Integrate it into the actual language directory and regenerate the firmware preview and editor static output using the current upstream generators.

The integration audit attempts a source-only three-way application, excluding generated artifacts, obsolete draft file/tests, fork pinning, install scripts and private beta workflows, without changing upstream or the published beta. The [audit run](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50654657359) completed and reported conflicts in `packages/core.yaml`, `web/src/components/LayoutBot.vue`, `web/src/components/LayoutBotKey.vue`, `web/wasm/firmware_preview.cpp`, and `web/wasm/generate_host_ui.py`. Three old marquee/topbar paths no longer exist in dev (`web/src/components/MarqueeText.vue`, `web/src/components/TopbarSvg.vue`, `web/tests/marquee.spec.ts`); port their intent to the current architecture rather than restore obsolete files. Resolve overlapping changes manually and rebuild generated outputs before opening a PR. Include upstream test results and remaining limitations in the actual PR.

Suggested PR title: Add Hebrew localization and right-to-left text support

Suggested PR body:

### What changes
Hebrew becomes available in the editor and on supported firmware. The implementation adds script-specific fonts, bidi-aware display text and Hebrew keyboard support, without reversing logical strings or configured tile coordinates.

### Related request
Search the official Tessera wishlist for an existing Hebrew / RTL wish. No matching item was verified in the visible public listing. Do not invent a wish link. If needed, coordinate with the maintainer before submitting a new feature wish.

### Validation
Attach the exact integrated-branch results. Describe the prior P4 physical test and S3 compile-only result separately; do not claim the S3 was tested on hardware or that all boards are supported until validated. Keep translation metadata unchecked until a speaker reviews the full current file.

- [ ] Targets upstream `dev` on a freshly integrated branch.
- [ ] Related wishlist link, if applicable.
- [ ] Current tests and limitations documented.

No automatic firmware upgrades, no merge, and no publication to upstream are authorized by this preparation alone.


## Integration candidate automation

A separate branch, [hebrew-upstream-integration](https://github.com/lidorb-hash/homeassistant_espscreen/tree/hebrew-upstream-integration), was created from the exact upstream dev commit above. The [integration and validation run](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50655852302) is designed to apply only the reusable feature patch, resolve the known five conflicts while preserving upstream behavior, use the refreshed locale, regenerate current translation headers and land the isolated source candidate. It excludes obsolete DOM/SVG preview paths and the old architecture-specific Hebrew smoke scripts. The preview stage rebuilds current WASM/font packs and editor output, followed by the upstream check suite. Four separate builds are requested for Guition S3 and JC8012P4A1 V3, EN and HE. None of those jobs constitutes a physical test. The run must be inspected for actual results; a queued or failed job is not a passed test. No changes are made to the published beta or upstream branches.

First integration run: all five known conflicts were resolved, and `git diff --check` caught a trailing space in the copied font license. No source commit was landed by that run. The follow-up normalizes only trailing whitespace in the license and starts the same validation again.

The corrected integration preparation succeeded and landed source commit `82fb0917` (52 changed files) on the isolated branch. Firmware and preview jobs are pending. An additional review item is to ensure `web/wasm/generated` is committed alongside `web/src/wasm` and the editor bundle; the current run's landing step must be audited against the upstream `web/wasm/land.py` contract. Re-port the Hebrew-specific WASM ink smoke test to the current profile-aware renderer before submission.

## Validation follow-up

The source candidate at `82fb0917` compiled successfully for JC8012P4A1 V3 in both languages with ESPHome 2026.11.1. English: 4,672,016 / 8,126,464 bytes (57.5%). Hebrew: 4,712,464 / 8,126,464 bytes (58.0%), 3,414,000 bytes free. Each job reported five checks passed, zero warnings/errors. These are build results, not physical tests of the new source. The S3 jobs are still running at this update.

The first preview job stopped at the original translation validator: three new clock-page phrases used U+05BE, a glyph that is not in the current font character set. The staged locale now uses supported punctuation and natural alternatives with identical placeholders. The [follow-up run](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50657388858) will validate the correction, integrate the adapted actual-renderer test for both profiles, and use the upstream `web/wasm/land.py` procedure to land the complete generated preview and editor assets only after the preview tests pass. The broader upstream check suite follows. None of these pending checks is counted as passed. Repeat final firmware checks on the corrected source before submission.

Upstream dev moved to `70bc45c0dfdc21b09e349b645d1d2ede0d2c905e` ("Firmware preview: rebuilt for e898718") while the checks were running. Its inspected 14 changed files were generated preview/editor assets only. Reconcile that generated commit (and any subsequent upstream source changes) before submitting a PR.

The follow-up `refine` job passed: the upstream translation validator reported `12 languages, 4861 texts: 0 problems`. Source commit `aaa892006a94eba119f7d44869477fba4eff4a1c` was landed on the isolated integration branch with three changed files (locale, profile-aware WASM test, test registration). Preview build and checks remain pending.

Both earlier Guition S3 builds at `82fb0917` are now also green, including the host_probe plugin. English: 3,725,040 / 8,126,464 bytes (45.8%); Hebrew: 3,756,272 / 8,126,464 bytes (46.2%), 4,370,192 bytes free. Both report six passed, zero warned/failed. All four earlier build jobs are therefore successful. The [corrected-source two-board Hebrew recompile and focused checks](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50658100200) are running against `aaa892006a94eba119f7d44869477fba4eff4a1c`. The earlier build results are not physical validation or proof that the revised source passes until the reruns finish.

The corrected-source [focus job](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50658100200/job/156314531044) completed successfully on `aaa892006a94eba119f7d44869477fba4eff4a1c`: translation validation (12 languages, 4,861 texts, zero problems), five Hebrew font tests, two keyboard glyph tests, native screen text/caret/run/keyboard tests, four editor-direction tests, lint and Vue/TypeScript checks passed. The logs include Node.js deprecation warnings, not test failures. The integration branch was verified to still point to that source at the time of inspection. In the [preview job](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50657388858/job/156312813865), the WASM build and all upstream WASM tests including the Hebrew test step completed successfully; the upstream atomic landing step was still running. The two corrected Hebrew firmware jobs remained in progress, and the full upstream checks had not yet completed. No newly integrated firmware has been physically tested; do not submit yet.

The preview job subsequently completed successfully, including its original atomic landing procedure. Integration head `20cf2618caf70a5fe4b0282e698532beeb12d971` (Firmware preview: rebuilt for aaa8920) is one generated-only commit ahead of the corrected source. A GitHub comparison confirms changed generated paths, including `web/wasm/generated`, `web/src/wasm`, and `screen_manager/app/static` together; no source changes were shown. The full original project checks job is now running. The corrected Hebrew firmware builds remain in progress; no physical results changed.

## Upstream comparison before final validation

Verified current original [dev](https://github.com/MaxGramser/homeassistant_espscreen/tree/dev) at `70bc45c0dfdc21b09e349b645d1d2ede0d2c905e`. Cross-fork comparison against the integration candidate `20cf2618caf70a5fe4b0282e698532beeb12d971` shows three commits ahead and one behind, with merge base `e8987186136d508f32169f83c18d484265e6a23a`. The one upstream commit changes exactly 14 generated asset paths, not source. Most paths overlap the newer candidate rebuild; the two new upstream hashed preview binaries are superseded by candidate-specific hashed binaries and should not be separately copied into the static bundle. Reconcile on the isolated integration branch only after current jobs pass and after verifying upstream has not advanced again. Preserve all source changes, use the candidate's internally consistent generated tree for those regenerated assets, confirm the resulting tree and ancestry, then rerun appropriate checks on the reconciled commit. A successful comparison is not the same as a completed merge. No branch reconciliation has been performed at this point.

The corrected-source [P4 Hebrew firmware job](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50658100200/job/156314530880) now passed on `aaa892006a94eba119f7d44869477fba4eff4a1c`, using ESPHome 2026.11.1 and LANGUAGE=he. Firmware size: 4,712,464 / 8,126,464 bytes (58.0%; 3,414,000 bytes free). All five checks passed, zero warned/failed in the project check summary (runner printed Node deprecation warnings). This is compile evidence only, not a new physical test.

The corrected-source [Guition S3 Hebrew firmware job](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50658100200/job/156314530643) passed on the same `aaa892006a94eba119f7d44869477fba4eff4a1c`, ESPHome 2026.11.1 and LANGUAGE=he. Firmware size: 3,756,272 / 8,126,464 bytes (46.2%; 4,370,192 bytes free). The host_probe plugin build passed as well; six project checks passed, zero warned/failed. Both corrected Hebrew firmware jobs and the focus job are now successful. This is build evidence only; the S3 has not been physically validated. The full original project checks job remains pending completion.

## Physical acceptance plan for the integrated candidate (not yet authorized)

Retain the historical [beta acceptance checklist](HEBREW_BETA_ACCEPTANCE.md) as evidence for the old beta; do not reuse its checked results or firmware sizes as current hardware evidence. The integration candidate deliberately excludes fork-specific source pinning and the experimental multi-screen deployment. Before any hardware trial, the final reconciled commit must pass CI and an isolated, pinned test build must be prepared; verify that the board package, components, fonts, and manager are sourced from that same commit instead of silently pointing to upstream. No firmware flashing, local system modification, or release is authorized by this checklist.

- Record exact candidate source, board, installed known-good firmware, manager version, update partition and recovery procedure; export profiles and verify a restorable backup locally. Never include local addresses, credentials, entity IDs or configuration in the PR.
- With the user's explicit permission, test one screen at a time, keeping the other screen and production add-on on the current known-good configuration. Test the JC8012P4A1 V3 first, then the ESP32-S3-4848S040 after the P4 passes. Stop on critical regression and restore the tested known-good configuration.
- For each candidate device record pass/fail/not tested and exact source: boot/reconnect, touch/orientation, Hebrew final letters and mixed Hebrew/Latin/numeric/time/temperature, text fit and RTL layout without coordinate changes, keyboard/caret editing and save/reopen, navigation and controls, climate and timed boiler control if present, camera if configured, Wi-Fi reconnect, reboot persistence, English fallback, and runtime memory/stability. Include screenshots or logs only after checking that they disclose no personal data.
- A full linguistic review of the current Hebrew locale is separate from matching keys, placeholders and drawable glyphs. Leave translation metadata unchecked until reviewed.

Re-read the original [PR template](https://github.com/MaxGramser/homeassistant_espscreen/blob/dev/.github/pull_request_template.md); it requires targeting dev, related wishlist/bug link when applicable, and accurate validation with exact hardware and build-versus-physical distinction. After current checks and reconciliation, update the suggested PR text above with final run links and exact limitations. Do not open a public PR or submit a wishlist entry without explicit authorization.

Independent structural spot check of the integrated English and Hebrew locale files at candidate head: 4,867 flattened entries each (4,861 texts plus six metadata entries), no missing or extra keys. Hebrew metadata is still `checked: false`. Of the 48 equal English/Hebrew text values, the inspected list consists of technical names, units, placeholders, punctuation, time-format markers and size labels. One additional English-only instruction uses the actual ESPHome Device Builder navigation names with ASCII separators. These are not evidence of a full linguistic review; preserve actual menu names and check their rendered direction while testing. No locale/source changes were made during this spot check.


## Full-check failure and controlled follow-up (2026-12-20)

The [original full project checks](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50657388858/job/156316981068) on the generated candidate `20cf2618caf70a5fe4b0282e698532beeb12d971` finished with **16 passed, one warning and two failed check groups**. Python: 2,909 tests, eight failures and 19 skips. C++ 131/131, packages, translations, editor tests/lint/types/build, WASM and editor bundle freshness passed. Board shapes for the manager failed (generated data stale); firmware version numbers were warned, not raised, and remain unchanged pending maintainer release decisions.

The eight failures were the alert reference fixture, missing card scopes in clock-page draw callbacks, stale clock header filename, missing Hebrew caret-test reference in its header, clock-view card shape, stale board shapes, an AddressSanitizer heap-use-after-free in the storage-link host test, and a theme guard mistaking Unicode scalar limits for a literal colour. The clock/storage/fixture failures cannot yet be attributed to upstream or the Hebrew work based on the candidate log alone. In particular the sanitizer report is a real unresolved failure, not waived or dismissed as flaky. The latest original dev is still `70bc45c0dfdc21b09e349b645d1d2ede0d2c905e`, and the candidate is still three commits ahead/one behind; no reconciliation or version bump performed.

A new [controlled follow-up workflow](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50664745265) was queued from review commit `7606ca7e66d378670882e219280867aa5d4f6772`. It runs the unchanged original project suite on the pinned untouched upstream dev snapshot for comparison. A separate job attempts only the following candidate changes: name the existing caret test in its header; add the exact Unicode scalar validation expression to the project's existing non-colour numeric exceptions (same convention as tile_icon.h, without removing or loosening the colour guard); regenerate the board-shape database and alert fixture using the original generators; run the corresponding original targeted tests; and commit only verified changes to the isolated integration branch, after checking its expected head. The workflow then rebuilds the full preview using the upstream atomic landing procedure and reruns the entire original check suite. No test is suppressed and the workflow does not modify main, upstream, the published beta or firmware version numbers. These corrections and reruns have **not** yet been confirmed successful; inspect actual jobs and the resulting commits. Compare baseline failures before deciding whether unrelated clock/storage changes belong in this PR. If any sanitizer failure remains, reproduce and investigate it before submission. Recheck generated changes against the intended source scope; do not submit unrelated upstream housekeeping merely because a generator ran.

Prior successful firmware and focus results remain valid only for the exact sources cited above. The new integrated candidate has never been tested physically; the P4 physical results refer solely to the old beta, and the S3 has only build evidence. No public PR or release opened.
