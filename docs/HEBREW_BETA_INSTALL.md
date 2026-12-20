# Hebrew beta: isolated installation and acceptance

**Do not install a candidate artifact.** Use only the artifact named
`tessera-hebrew-beta-arm64-validated` from a successful
[Hebrew beta source and packaging gate](https://github.com/lidorb-hash/homeassistant_espscreen/actions),
and only after agreeing on a physical test/recovery plan. This is a local addon
bundle, not a public release or a firmware image.

The beta is built with its own addon slug, manual boot, local data, camera port
18098, and read-only access to HA configuration. The app requires a local
screen export ZIP before the first start. Only the selected, imported device
is returned by its screen discovery. Nevertheless it has Home Assistant API
access; stop the original manager before the test and do not use both to
manage the same device. Leave the second screen's firmware alone.

## Before installing

1. Record the installed app version and firmware version of the selected V3
   screen. Make a restorable HA backup including the stable app. Confirm USB
   recovery and a known-good firmware/profile for the exact hardware.
2. Export the screen's files ZIP from the original manager. This contains
   keys and Wi-Fi credentials; keep it local, never post it to GitHub or chat.
   Export its dashboard/layout separately. The beta profile migration does not
   migrate the dashboard. The original files and layout remain unchanged.
3. The ZIP is copied (not expanded) to the Home Assistant configuration folder
   under `tessera_hebrew_beta_import`. The addon reads that folder read-only.
   Custom plugins, nested includes and unsupported profile shapes fail closed.
   Review them manually rather than silently discarding them.

## First controlled start (after the hardware test is approved)

- Install the validated bundle as a **local** Home Assistant app, with the
  addon folder at the local apps root. Do not uninstall the official app.
- Set `beta_import_archive` to the ZIP's filename and `beta_import_board` to
  `jc8012p4a1v3` for the first screen, or `guition` for the small screen when
  the V3 has passed. The first start imports just that profile into the beta's
  own data directory and sets Hebrew as the default. No flash is automatic.
- Stop the official manager, start the beta, and inspect its log and UI.
  Confirm the selected device only, correct source commit, Hebrew locale,
  proper board, and the expected profile identity. Do not flash if any differ.
- Once the local import succeeded, move the credential-containing ZIP out of
  the HA configuration folder to a private backup. The beta receipt prevents
  reimport. A restart with the same source retains existing beta data.
- Import the separately exported layout in the beta editor when ready. Follow
  the hardware checklist before any Save & send or firmware update.

## Updates and rollback

The official addon's updates are separate and cannot retarget the beta's
profile through its normal channel management. The beta source is pinned
to an immutable commit; no automatic pull from a moving branch. Future
beta upgrades must be reviewed against upstream, rebuilt/tested, and migrate
their existing profile to the new pin explicitly; a changed pin is rejected
at startup until a migration is prepared. This is intentionally not an
automatic updater.

To return to the original app, stop the beta, restore the exact known-good
device firmware/profile if it has been flashed, then restart the official
app and verify connectivity and layout. Merely stopping the beta does not
restore firmware already flashed. Do not delete the beta or current backup
until rollback is verified.
