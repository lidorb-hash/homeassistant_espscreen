# First Hebrew beta P4 field report — 2026-12-20

Status: partial hardware acceptance; not a release approval.

Board: Guition JC8012P4A1 V3, 10.1-inch, 1280 × 800 landscape, ESP32-P4. Isolated manager: Tessera Hebrew Beta 0.4.124, published snapshot source commit `2b8462d5d12562fc33be5ee2b1c319790ab0366c`. Original screen firmware reported as 0.77.0 before testing. The user reported the local build completed and subsequently that the following physical-screen checks passed. The exact local build log, installed image hash, chip revision and actual partition sizes were not supplied; this report does not independently verify those details.

| User-reported check | Result |
| --- | --- |
| Hebrew tile labels | Pass |
| Right-to-left sentences | Pass |
| Mixed Hebrew and English (`מזגן AC 2`) | Pass |
| Times, numbers and temperatures | Pass |
| Light switching | Pass |
| Climate control | Pass |
| Page navigation | Pass |
| Door camera display | Not verified |
| Touch response | Pass |
| Hebrew persists after screen restart | Pass |

Result: 9 of 10 focused checks reported passing, 1 not verified. No reported failures in this set. The broader [hardware acceptance checklist](HEBREW_BETA_ACCEPTANCE.md) remains open: camera, other used device-specific features, Wi-Fi interruption/reconnection, layout fit, English fallback, runtime stability, rollback and full physical S3 acceptance have not been reported as completed. Keep the second screen on its original firmware until the next controlled test. Do not publish as stable or enable automatic beta upgrades based on this report alone. No credentials, screen identity, or private network details included.
