"""Beta-only entrypoint: import one exported profile locally before starting the manager."""
import json
import os
from pathlib import Path
import re
import sys

import yaml
from prepare_hebrew_profile import prepare, write_private, MigrationError, read_yaml, mapping, scalar
import source_config

RECEIPT = '.hebrew-beta-import.json'


def node_from(profile):
    root = mapping(read_yaml(profile))
    name = scalar(mapping(root['esphome'])['name'])
    if name == '${DEVICE_NAME}':
        name = scalar(mapping(root['substitutions'])['DEVICE_NAME'])
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,29}', name):
        raise MigrationError('Cannot identify the selected device unambiguously')
    return name


def read_record(path):
    if path.is_symlink() or not path.is_file():
        raise MigrationError('Invalid beta import receipt')
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, dict) or set(value) != {'archive', 'board', 'commit', 'node', 'profile'}:
        raise MigrationError('Invalid beta import receipt')
    return value


def prepare_start(options_path, import_root, target, manifest):
    """Return the selected node; never change the production configuration or overwrite a beta profile."""
    if not manifest or manifest['repository'] != 'lidorb-hash/homeassistant_espscreen':
        raise MigrationError('Missing pinned beta source')
    options = json.loads(Path(options_path).read_text(encoding='utf-8'))
    if not isinstance(options, dict):
        raise MigrationError('Invalid beta options')
    archive, board = options.get('beta_import_archive', ''), options.get('beta_import_board', 'jc8012p4a1v3')
    if not isinstance(archive, str) or (archive and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,120}\.zip', archive)):
        raise MigrationError('Provide only the locally stored ZIP filename')
    if board not in ('jc8012p4a1v3', 'guition'):
        raise MigrationError('Select a confirmed Guition board')
    target = Path(target)
    if target.is_symlink():
        raise MigrationError('Unexpected beta profile directory')
    if target.exists():
        record = read_record(target / RECEIPT)
        if (record['commit'] != manifest['commit'] or record['board'] != board
                or (archive and archive != record['archive'])):
            raise MigrationError('Beta profile already exists; a different source requires a new reviewed migration')
        name = record['profile']
        if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_-]+\.yaml', name):
            raise MigrationError('Invalid imported profile name')
        profiles = [p for p in target.glob('*.yaml') if p.name != 'secrets.yaml' and not p.name.endswith('.local.yaml')]
        if len(profiles) != 1 or profiles[0].name != name or profiles[0].is_symlink():
            raise MigrationError('Expected the one imported beta screen only')
        root = mapping(read_yaml(profiles[0].read_text(encoding='utf-8')))
        pkg = mapping(mapping(root['packages'])['display'])
        sub = mapping(root['substitutions'])
        board_files = pkg.get('files')
        if (scalar(pkg['url']) != 'https://github.com/' + manifest['repository']
                or scalar(pkg['ref']) != manifest['commit']
                or scalar(sub['GITHUB_REF']) != manifest['commit']
                or scalar(sub['TESSERA_SOURCE_REPOSITORY']) != manifest['repository']
                or not isinstance(board_files, yaml.SequenceNode)
                or [scalar(x) for x in board_files.value] != [f'packages/{board}.yaml']
                or node_from(profiles[0].read_text(encoding='utf-8')) != record['node']):
            raise MigrationError('The imported source or device identity changed')
        print('Beta profile already imported; leaving it unchanged.')
        return record['node']

    if not archive:
        raise MigrationError('No beta import selected; add the exported ZIP and configure its filename first')
    import_root = Path(import_root)
    original = import_root / archive
    if import_root.is_symlink() or original.is_symlink() or not original.is_file():
        raise MigrationError('Selected local ZIP is missing or unsafe')
    files = prepare(original, board, manifest['commit'])
    profile = next(name for name in files if name.endswith('.yaml') and name != 'secrets.yaml' and not name.endswith('.local.yaml'))
    node = node_from(files[profile])
    record = {'archive': archive, 'board': board, 'commit': manifest['commit'], 'node': node, 'profile': profile}
    files[RECEIPT] = json.dumps(record, sort_keys=True) + '\n'
    write_private(target, files)
    print('Beta profile imported locally. No device firmware has been modified.')
    return node


def main():
    try:
        board = json.loads(Path('/data/options.json').read_text())['beta_import_board']
        if board not in ('guition', 'jc8012p4a1v3'):
            raise MigrationError('Unknown test board')
        data = Path('/data/pr605-e9c18c6') / board
        data.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.environ.update(SCREEN_DATA=str(data), ESPHOME_CONFIG=str(data/'profiles'), PR605_BOARD=board)
        node = prepare_start('/data/options.json', '/homeassistant/tessera_hebrew_beta_import',
                             data/'profiles', source_config.BETA)
    except MigrationError as error:
        print('Beta startup blocked: ' + str(error), file=sys.stderr)
        return 1
    except Exception:
        # Never print a parsing exception or profile data (may contain credentials).
        print('Beta startup blocked: invalid local configuration or export.', file=sys.stderr)
        return 1
    # Default to Hebrew instead of inheriting an English Home Assistant locale.
    # An explicit language change in this isolated app remains the user's choice.
    try:
        fd = os.open(data/'language.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump({'version': 1, 'language': 'he', 'clock': '24', 'numbers': 'auto'}, f)
    except FileExistsError:
        pass
    os.environ['TESSERA_BETA_TARGET_NODE'] = node
    os.execv(sys.executable, [sys.executable, '/app/server.py'])


if __name__ == '__main__':
    raise SystemExit(main())
