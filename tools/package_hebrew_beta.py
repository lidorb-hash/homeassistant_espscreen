"""Build a local addon directory, not a firmware image, from a checked-out SHA."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = 'lidorb-hash/homeassistant_espscreen'


def replace_once(path, old, new):
    text = path.read_text(encoding='utf-8')
    if text.count(old) != 1:
        raise ValueError(f'Unexpected source format: {path.name}: {old!r}')
    path.write_text(text.replace(old, new), encoding='utf-8')


def package(out, commit):
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if head != commit:
        raise ValueError('Bundle source must match the checked-out commit')
    if out.exists():
        raise ValueError('Output directory must not exist')
    if not (ROOT / 'screen_manager/app/static/index.html').is_file():
        raise ValueError('Build the editor first')
    shutil.copytree(ROOT / 'screen_manager', out, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', 'secrets.yaml'))
    cfg = out / 'config.yaml'
    replace_once(cfg, 'name: Tessera Screen Manager\n', 'name: Tessera Hebrew Beta\n')
    replace_once(cfg, 'slug: esp_screen_manager\n', 'slug: esp_screen_hebrew_beta\n')
    replace_once(cfg, 'boot: auto\n', 'boot: manual\n')
    replace_once(cfg, 'panel_title: Tessera\n', 'panel_title: Tessera Hebrew Beta\n')
    replace_once(cfg, '  8098/tcp: 8098\n', '  18098/tcp: 18098\n')
    replace_once(cfg, '  8098/tcp: Camera', '  18098/tcp: Camera')
    replace_once(cfg, 'homeassistant_config:rw', 'homeassistant_config:ro')
    replace_once(cfg, 'options: {}\nschema: {}', 'options:\n  beta_import_archive: ""\n  beta_import_board: jc8012p4a1v3\nschema:\n  beta_import_archive: str\n  beta_import_board: list(jc8012p4a1v3|guition)')
    for name in ('prepare_hebrew_profile.py', 'hebrew_beta_start.py', 'hebrew_beta_scope.py'):
        shutil.copy2(ROOT / 'tools' / name, out / 'app' / name)
    # Confine exactly the packaged beta copy, leaving the upstream app unchanged.
    server = out / 'app/server.py'
    replace_once(server, 'import core\n', 'import core\nfrom hebrew_beta_scope import only_target\n')
    replace_once(server, "self._verified_screens = {item['id']: item for item in discover_screens(items, ha.states, ha.devices, ha.areas)}",
                 "self._verified_screens = {item['id']: item for item in only_target(discover_screens(items, ha.states, ha.devices, ha.areas))}")
    replace_once(server, 'self._screens_key, self._screens = key, discover_screens(items, ha.states, ha.devices, ha.areas)',
                 'self._screens_key, self._screens = key, only_target(discover_screens(items, ha.states, ha.devices, ha.areas))')
    replace_once(server, "return discover(self.ha.registry, self.ha.states, self.ha.devices, self.ha.areas, list(getattr(self.ha, 'words_by_language', {}).values()))",
                 "screens, entities = discover(self.ha.registry, self.ha.states, self.ha.devices, self.ha.areas, list(getattr(self.ha, 'words_by_language', {}).values()))\n        return only_target(screens), entities")
    docker = out / 'Dockerfile'
    replace_once(docker, 'ENTRYPOINT []', 'ENV ESPHOME_CONFIG=/data/beta-profiles SCREEN_CAMERA_PORT=18098\nENTRYPOINT []')
    replace_once(docker, 'CMD ["python3", "/app/server.py"]', 'CMD ["python3", "/app/hebrew_beta_start.py"]')
    manifest = {'repository': REPOSITORY, 'commit': commit}
    (out / 'app/hebrew_beta_source.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    (out / 'README.md').write_text(
        '# Tessera Hebrew Beta (hardware testing only)\n\n'
        f'Source: {REPOSITORY}@{commit}\n\n'
        'Separate addon slug, local device profiles and camera port. No device credentials are packaged. '
        'Do not run alongside the normal manager during a device test. '
        'Back up the original addon and profiles, verify USB recovery and stop the original manager first. '
        'Use only the confirmed board; never upload the CI placeholder profile. '
        'First start requires a local screen export ZIP and explicit board selection. '
        'Hardware acceptance is pending.\n', encoding='utf-8')
    print(f'Packaged {out.name} at {commit}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--commit', required=True)
    args = parser.parse_args()
    package(args.out.resolve(), args.commit)
