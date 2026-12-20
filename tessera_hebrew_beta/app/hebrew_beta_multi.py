"""Opt-in addition of one S3 profile to an existing P4 beta, retaining its source pin."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

import yaml

from hebrew_beta_start import RECEIPT, node_from, read_record, prepare_start
from prepare_hebrew_profile import MigrationError, mapping, read_yaml, scalar, walk, prepare, STR

SECOND_RECEIPT = '.hebrew-beta-second-import.json'
FILENAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,120}\.zip')
PROFILE = re.compile(r'[A-Za-z0-9_-]+\.yaml')


def read_regular(path):
    if path.is_symlink() or not path.is_file():
        raise MigrationError('Missing or unsafe beta profile file')
    return path.read_text(encoding='utf-8')


def atomic_text(path, text):
    if path.is_symlink():
        raise MigrationError('Unsafe beta output file')
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix='.hebrew-beta-write-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        dirfd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def validate_record(target, record, manifest, board):
    name = record['profile']
    if (record['commit'] != manifest['commit'] or record['board'] != board
            or not isinstance(name, str) or not PROFILE.fullmatch(name)
            or name == 'secrets.yaml' or not isinstance(record['archive'], str)
            or not FILENAME.fullmatch(record['archive'])):
        raise MigrationError('Unexpected beta profile receipt')
    text = read_regular(target / name)
    root = mapping(read_yaml(text))
    pkg = mapping(mapping(root['packages'])['display'])
    sub = mapping(root['substitutions'])
    files = pkg.get('files')
    if (scalar(pkg['url']) != 'https://github.com/' + manifest['repository']
            or scalar(pkg['ref']) != manifest['commit']
            or scalar(sub['GITHUB_REF']) != manifest['commit']
            or scalar(sub['TESSERA_SOURCE_REPOSITORY']) != manifest['repository']
            or not isinstance(files, yaml.SequenceNode)
            or [scalar(x) for x in files.value] != [f'packages/{board}.yaml']
            or node_from(text) != record['node']):
        raise MigrationError('The imported source or device identity changed')


def profiles(target):
    return {p.name for p in target.glob('*.yaml')
            if p.name != 'secrets.yaml' and not p.name.endswith('.local.yaml')}


def namespace(files, name, node):
    secrets = mapping(read_yaml(files['secrets.yaml']))
    prefix = 'beta2_' + hashlib.sha256(node.encode()).hexdigest()[:16] + '_'
    renames = {key: prefix + key for key in secrets}
    for filename in (name, name.removesuffix('.yaml') + '.local.yaml'):
        root = read_yaml(files[filename])
        changed = False
        for item in walk(root):
            if item.tag == '!secret':
                item.value = renames[scalar(item, '!secret')]
                changed = True
        if changed:
            files[filename] = yaml.serialize(root)
    return {renames[key]: value for key, value in secrets.items()}


def same_scalar(a, b):
    return isinstance(a, yaml.ScalarNode) and a.tag == b.tag and a.value == b.value


def merge_secrets(target, second):
    path = target / 'secrets.yaml'
    root = read_yaml(read_regular(path))
    old = mapping(root)
    changed = False
    for key, value in sorted(second.items()):
        if key in old:
            if not same_scalar(old[key], value):
                raise MigrationError('Second profile secret namespace conflicts')
        else:
            root.value.append((yaml.ScalarNode(STR, key), value))
            changed = True
    return yaml.serialize(root) if changed else None


def prepare_two(options_path, import_root, target, manifest):
    if not manifest or manifest['repository'] != 'lidorb-hash/homeassistant_espscreen':
        raise MigrationError('Missing pinned beta source')
    opts = json.loads(Path(options_path).read_text(encoding='utf-8'))
    if not isinstance(opts, dict):
        raise MigrationError('Invalid beta options')
    second = opts.get('beta_import_second_archive', '')
    if not isinstance(second, str) or (second and not FILENAME.fullmatch(second)):
        raise MigrationError('Specify only the second screen ZIP filename')
    target, import_root = Path(target), Path(import_root)
    if target.is_symlink():
        raise MigrationError('Unexpected beta profile directory')
    # Maintain compatibility for existing single-screen users, without changing their files.
    if not second and not (target / SECOND_RECEIPT).exists():
        return (prepare_start(options_path, import_root, target, manifest),)
    if not target.is_dir() or opts.get('beta_import_board', 'jc8012p4a1v3') != 'jc8012p4a1v3':
        raise MigrationError('Second import requires an existing P4 beta profile')
    primary = read_record(target / RECEIPT)
    validate_record(target, primary, manifest, 'jc8012p4a1v3')
    if opts.get('beta_import_archive') not in ('', None, primary['archive']):
        raise MigrationError('Keep the original P4 archive selection unchanged')
    receipt_path = target / SECOND_RECEIPT
    if receipt_path.exists() or receipt_path.is_symlink():
        record = read_record(receipt_path)
        validate_record(target, record, manifest, 'guition')
        if (second and second != record['archive']) or record['node'] == primary['node'] or record['profile'] == primary['profile']:
            raise MigrationError('Second profile identity changed')
        if profiles(target) != {primary['profile'], record['profile']}:
            raise MigrationError('Expected exactly the two imported profiles')
        return (primary['node'], record['node'])
    archive = import_root / second
    if import_root.is_symlink() or archive.is_symlink() or not archive.is_file():
        raise MigrationError('Second local ZIP is missing or unsafe')
    files = prepare(archive, 'guition', manifest['commit'])
    name = next(n for n in files if n.endswith('.yaml') and n != 'secrets.yaml' and not n.endswith('.local.yaml'))
    node = node_from(files[name])
    if name == primary['profile'] or node == primary['node']:
        raise MigrationError('Second profile duplicates the existing screen')
    if profiles(target) - {primary['profile'], name}:
        raise MigrationError('Unexpected beta profile in directory')
    extra = namespace(files, name, node)
    merged = merge_secrets(target, extra)
    local = name.removesuffix('.yaml') + '.local.yaml'
    # Preflight every file before writing. Interrupted imports can be retried
    # with the same ZIP; byte-identical files are retained. Original profile is
    # never written, and its secret values are preserved.
    for filename in (name, local):
        path = target / filename
        if (path.exists() or path.is_symlink()) and read_regular(path) != files[filename]:
            raise MigrationError('Second profile file already exists with different content')
    record = {'archive': second, 'board': 'guition', 'commit': manifest['commit'], 'node': node, 'profile': name}
    if merged is not None:
        atomic_text(target / 'secrets.yaml', merged)
    for filename in (local, name):
        if not (target / filename).exists():
            atomic_text(target / filename, files[filename])
    atomic_text(receipt_path, json.dumps(record, sort_keys=True) + '\n')
    print('Second beta profile imported locally. No device firmware has been modified.', flush=True)
    return (primary['node'], node)
