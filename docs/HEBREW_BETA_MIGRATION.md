# Preparing a private beta profile (no device changes)

The Screen Manager has a screen files ZIP export. It includes device keys and
referenced Wi-Fi secrets. Keep that export on the owner's computer, not in GitHub,
chat or a CI artifact. Make a full restorable Home Assistant backup as well.

Use an exact **verified beta addon source commit** (from the beta artifact's
`app/hebrew_beta_source.json`), not the branch head or a moving tag.
The first verified source-gate artifact corresponds to
`c3c1ef6d75e63684bbb171be9aaf62b59b41807a`. This is an app bundle and remote
code-generation result, not a tested flash or a native ARM image.

## Offline dry run

With Python and PyYAML installed, on your own computer:

```sh
python tools/prepare_hebrew_profile.py /private/path/screen-export.zip \
  --board jc8012p4a1v3 --commit c3c1ef6d75e63684bbb171be9aaf62b59b41807a
```

Use `guition` for the 480×480 Guition screen instead. When the dry run passes,
adding `--out /private/path/beta-profile` creates a NEW directory, with owner-only
permissions. It preserves the existing API encryption key, OTA password, Wi-Fi
references, screen identity, orientation and accepted local override. It
pins the fork package, components and fonts to one commit and sets Hebrew.
The original ZIP is not changed. Only referenced secrets are copied. Custom
packages, plugin exports, nested includes and conflicting source settings
are stopped for manual review. Comments in the copied profile can be
reformatted; the original ZIP retains them.

## Next gate (not completed)

Provide a controlled local import into the isolated beta addon's
`/data/beta-profiles` directory and validate the addon container on aarch64.
The tool currently only prepares a staging directory; it does not transfer
files into Home Assistant. Export and import the dashboard separately using
Tessera's layout feature after the beta is paired. Do not run both managers
against a live screen; keep the second screen unchanged for comparison.

Do not flash or publish until the hardware acceptance procedure is ready.
