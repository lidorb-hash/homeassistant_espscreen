# Hebrew beta hardware acceptance (bench only)

This is a development checklist, not a release or a flash instruction. No
production add-on, device, credentials or entity configuration is modified by
the bench workflows.

## Verified builds

| Board | Renderer resolution | Chip | Hebrew OTA image | Slot capacity |
|---|---|---|---:|---:|
| Guition JC8012P4A1 V3 | 1280 × 800 landscape | ESP32-P4 | 3,927,104 B | 8,126,464 B |
| Guition ESP32-S3-4848S040 | 480 × 480 | ESP32-S3 | 3,003,424 B | 8,126,464 B |

- [P4 compile reports](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50540282687) (both compile jobs passed; translation check was subsequently corrected).
- [S3 compile reports](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50540813377).
- [Translation checks](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50540434175).
- [Browser checks](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50540813221).
- [Real WASM frame checks](https://github.com/lidorb-hash/homeassistant_espscreen/actions/runs/50545225014).

Both renderer profiles preserve Hebrew names, embedded Latin text, time,
temperature and currency labels without clipping in the test layout. The
simulator does not prove touch, Wi-Fi, runtime heap, camera, audio, rotation or
actual device reliability. Layout coordinates and icon positions were preserved.

## Release blocker: route the beta source explicitly

The default Screen Manager `core.REPO` and generated remote board package
URLs still target upstream. Installing a fork's app alone is therefore not a
verified end-to-end Hebrew upgrade. Before testing a device, prepare and validate
an isolated beta add-on/profile that uses one pinned fork commit for its board
package, external component code and font assets. Keep upstream ESP-IDF release
constraint downloads working. Do not use the CI bench binaries: they are compiled
with dummy credentials and deliberately not exported.

## Before hardware testing

- Record the currently installed app and per-screen firmware versions, board and
  orientation, actual update slot capacity and chip revision if available.
- Make and verify a restorable Home Assistant backup including the existing
  Tessera app data; export the existing screen profile and local overrides,
  retaining its API/OTA keys locally. Do not paste credentials into issues or CI.
- Establish a USB recovery method and an exact known-good configuration for the
  same board; take screenshots of current dashboard and settings.
- Build the pinned beta using actual device configuration locally. Check sizes
  against the actual device partitions before any flash or OTA.
- Test only the 10.1-inch V3 first. Keep the other screen unchanged as a control.

## Hardware acceptance matrix (repeat on the 4-inch only after the V3 passes)

- [ ] Cold boot and reconnect to existing Home Assistant; touch and orientation correct.
- [ ] Hebrew names, final letters, mixed names (`מזגן AC 2`), time (`12:30`), `24.5°C`, currency (`120 ₪`).
- [ ] Tile text fit and scrolling, settings, navigation, details and keyboard.
- [ ] Existing light/switch and climate control, status updates and save/send.
- [ ] English fallback and locale change; no unwanted reordering of configured tile positions.
- [ ] Screen-specific features already used (e.g. cameras, doorbell or audio).
- [ ] Wi-Fi interruption/reconnect, screen reboot, runtime free heap and PSRAM, monitor logs.
- [ ] Return to known-good firmware/profile if a critical check fails.

No public release until both board acceptance runs and translation review are
complete. No changes to upstream are implied by this document.
