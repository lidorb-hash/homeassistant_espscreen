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

The upstream PR template targets `dev`, not `main`. Current inspected dev: `e8987186136d508f32169f83c18d484265e6a23a`, 276 upstream commits beyond the old common base. The old Hebrew translation misses 277 current English keys, contains 47 obsolete keys, and 12 previously translated English values have changed. Translation remains unchecked. Reconcile the latest English source, review all changed placeholders/plurals, and regenerate the firmware preview and editor static output using the current upstream generators.

The integration audit attempts a source-only three-way application, excluding generated artifacts, obsolete draft file/tests, fork pinning, install scripts and private beta workflows, without changing upstream or the published beta. Review its conflict report before creating a feature branch from current dev; resolve overlapping changes manually and rebuild generated outputs. Include upstream test results and remaining limitations in the actual PR.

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
