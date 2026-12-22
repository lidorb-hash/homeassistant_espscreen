"""Prepare a private, offline beta copy of a Tessera exported screen ZIP.

Never uploads, flashes, or alters a source ZIP or the production add-on.
Requires PyYAML. A dry run writes nothing; --out creates a fresh directory.
"""
import argparse
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import zipfile

import yaml

UPSTREAM = 'https://github.com/MaxGramser/homeassistant_espscreen'
FORK = 'https://github.com/lidorb-hash/homeassistant_espscreen'
BOARDS = ('guition', 'jc8012p4a1v3')
STR = 'tag:yaml.org,2002:str'
LIMIT = 256 * 1024


class MigrationError(ValueError):
    pass


def mapping(node):
    if not isinstance(node, yaml.MappingNode) or node.tag != 'tag:yaml.org,2002:map':
        raise MigrationError('Expected a plain YAML mapping')
    result = {}
    for key, value in node.value:
        if not isinstance(key, yaml.ScalarNode) or key.tag != STR or key.value in result:
            raise MigrationError('Unsupported or duplicate YAML mapping key')
        result[key.value] = value
    return result


def read_yaml(text, *, local_override=False):
    # Reject shared/recursive aliases and duplicate keys; never instantiate tags.
    if any(isinstance(t, (yaml.tokens.AnchorToken, yaml.tokens.AliasToken)) for t in yaml.scan(text)):
        raise MigrationError('YAML aliases need manual review')
    node = yaml.compose(text)
    def check(n, key=None):
        if isinstance(n, yaml.MappingNode):
            for k, v in mapping(n).items():
                check(v, k)
        elif isinstance(n, yaml.SequenceNode):
            for v in n.value:
                check(v)
        if n.tag == '!extend':
            if not local_override:
                raise MigrationError('!extend outside local override; check main profile or secrets locally')
            if key != 'id' or not isinstance(n, yaml.ScalarNode) or not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_]*', n.value):
                raise MigrationError('Expected id: !extend identifier in local override')
            return
        if n.tag.startswith('!') and n.tag not in ('!include', '!secret'):
            raise MigrationError('Unsupported custom YAML tag; manual review required')
    if node is None:
        return yaml.compose('{}')
    check(node)
    return node


def scalar(node, tag=STR):
    if not isinstance(node, yaml.ScalarNode) or node.tag != tag:
        raise MigrationError('Expected a literal YAML value')
    return node.value


def put(node, key, value):
    new = yaml.ScalarNode(STR, value, style='"')
    for i, (k, _) in enumerate(node.value):
        if k.value == key:
            node.value[i] = (k, new)
            return
    node.value.append((yaml.ScalarNode(STR, key), new))


def walk(node):
    yield node
    if isinstance(node, yaml.MappingNode):
        for v in mapping(node).values():
            yield from walk(v)
    elif isinstance(node, yaml.SequenceNode):
        for v in node.value:
            yield from walk(v)


def read_export(path):
    files = {}
    folder = None
    with zipfile.ZipFile(path) as z:
        if len(z.infolist()) > 6:
            raise MigrationError('Unexpected archive layout')
        for entry in z.infolist():
            name = PurePosixPath(entry.filename)
            if (len(name.parts) != 2 or name.is_absolute() or '\\' in entry.filename
                    or any(p in ('.', '..') for p in name.parts)
                    or not re.fullmatch(r'[a-zA-Z0-9_-]+', name.parts[0])
                    or entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16)
                    or entry.flag_bits & 1 or entry.file_size > LIMIT):
                raise MigrationError('Unsafe or unsupported archive entry')
            folder = folder or name.parts[0]
            if name.parts[0] != folder or name.name in files:
                raise MigrationError('Expected one screen with unique files')
            files[name.name] = z.read(entry).decode('utf-8')
    if not folder or set(files) - {folder + '.yaml', folder + '.local.yaml', 'secrets.yaml', folder + '.plugins.yaml'}:
        raise MigrationError('Unexpected screen export members')
    if folder + '.yaml' not in files or 'secrets.yaml' not in files:
        raise MigrationError('Missing profile or secrets file')
    return folder, files


def prepare(archive, board, commit):
    if board not in BOARDS or not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise MigrationError('Require a supported board and exact 40-character commit')
    name, files = read_export(archive)
    profile = read_yaml(files[name + '.yaml'])
    root = mapping(profile)
    if set(root) - {'substitutions', 'esphome', 'packages', 'api', 'ota', 'wifi', 'captive_portal'}:
        raise MigrationError('Nonstandard profile sections need manual review')
    for key in ('substitutions', 'esphome', 'packages', 'api', 'ota', 'wifi'):
        if key not in root:
            raise MigrationError('Profile is missing a required standard section')
    sub = mapping(root['substitutions'])
    if 'FONT_DIR' in sub:
        raise MigrationError('Custom font source needs manual review')
    packages = mapping(root['packages'])
    if set(packages) - {'display', 'local_overrides'} or name + '.plugins.yaml' in files:
        raise MigrationError('Plugin/custom package needs manual review before beta')
    display = mapping(packages.get('display'))
    if set(display) - {'url', 'ref', 'files', 'refresh'}:
        raise MigrationError('Custom package parameters need manual review')
    if scalar(display.get('url')).rstrip('/').removesuffix('.git') not in (UPSTREAM, FORK):
        raise MigrationError('Unexpected original source repository')
    board_files = display.get('files')
    if not isinstance(board_files, yaml.SequenceNode) or [scalar(x) for x in board_files.value] != [f'packages/{board}.yaml']:
        raise MigrationError('Exported board does not match selected board')
    scalar(display.get('ref'))
    local_name = name + '.local.yaml'
    if 'local_overrides' in packages:
        if scalar(packages['local_overrides'], '!include') != local_name or local_name not in files:
            raise MigrationError('Missing or unexpected local override')
    local_text = files.get(local_name, '{}\n')
    local = read_yaml(local_text, local_override=True)
    local_map = mapping(local)
    if local_name in files and 'local_overrides' not in packages and local_map:
        raise MigrationError('Unattached local override needs manual review')
    if set(local_map) & {'esphome', 'api', 'ota', 'wifi', 'packages', 'external_components', 'captive_portal'}:
        raise MigrationError('Override changes managed device/source configuration')
    if 'substitutions' in local_map and set(mapping(local_map['substitutions'])) & {
        'FONT_DIR', 'GITHUB_REF', 'TESSERA_SOURCE_REPOSITORY', 'LANGUAGE', 'DEVICE_NAME',
        'DEVICE_FRIENDLY_NAME', 'SCREEN_FIRMWARE_VERSION', 'LVGL_ROTATION', 'CHIP_REVISION'}:
        raise MigrationError('Override conflicts with protected beta settings')
    includes = [n for n in walk(profile) if n.tag == '!include'] + [n for n in walk(local) if n.tag == '!include']
    if len(includes) != int('local_overrides' in packages) or any(scalar(n, '!include') != local_name for n in includes):
        raise MigrationError('Nested/external includes need manual review')
    # Require a retained encrypted API and an OTA password, not a fresh identity.
    encryption = mapping(mapping(root['api']).get('encryption'))
    if 'key' not in encryption:
        raise MigrationError('Existing API key is missing')
    ota = root['ota']
    if not isinstance(ota, yaml.SequenceNode) or not any(
        isinstance(n, yaml.MappingNode) and 'platform' in mapping(n)
        and scalar(mapping(n)['platform']) == 'esphome' and 'password' in mapping(n)
        for n in ota.value):
        raise MigrationError('Existing OTA password is missing')
    wanted = {scalar(n, '!secret') for root_node in (profile, local) for n in walk(root_node) if n.tag == '!secret'}
    if any(not re.fullmatch(r'[A-Za-z0-9_]+', key) for key in wanted):
        raise MigrationError('Unsupported secret name')
    secret_nodes = mapping(read_yaml(files['secrets.yaml']))
    if wanted - secret_nodes.keys():
        raise MigrationError('Export lacks required named secrets')
    # Only referenced, literal secrets; do not copy the rest of HA secrets.
    for key in wanted:
        if not isinstance(secret_nodes[key], yaml.ScalarNode) or secret_nodes[key].tag.startswith('!'):
            raise MigrationError('Secret is not a literal value')
    selected = yaml.MappingNode('tag:yaml.org,2002:map', [
        (yaml.ScalarNode(STR, key), secret_nodes[key]) for key in sorted(wanted)])
    put(packages['display'], 'url', FORK)
    put(packages['display'], 'ref', commit)
    put(root['substitutions'], 'GITHUB_REF', commit)
    put(root['substitutions'], 'TESSERA_SOURCE_REPOSITORY', FORK.removeprefix('https://github.com/'))
    put(root['substitutions'], 'LANGUAGE', 'he')
    return {name + '.yaml': yaml.serialize(profile), local_name: local_text, 'secrets.yaml': yaml.serialize(selected)}


def write_private(out, files):
    out = Path(out)
    out.mkdir(mode=0o700)  # exclusive, no existing output (even an empty directory)
    try:
        for name, content in files.items():
            fd = os.open(out / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(content)
    except BaseException:
        shutil.rmtree(out)
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('--board', choices=BOARDS, required=True)
    p.add_argument('--commit', required=True)
    p.add_argument('--out', type=Path, help='Fresh private directory. Omit for dry run.')
    args = p.parse_args()
    try:
        files = prepare(args.archive, args.board, args.commit)
        if args.out:
            write_private(args.out, files)
    except MigrationError as exc:
        p.exit(1, f'Not migrated: {exc}\n')
    except (OSError, UnicodeError, ValueError, zipfile.BadZipFile, yaml.YAMLError):
        # Parser errors can include the actual source line and secret; never log them.
        p.exit(1, 'Not migrated: invalid or unreadable export/output. No firmware was changed.\n')
    print('PASS: beta profile validation; ' + ('private copy prepared' if args.out else 'dry run only'))
    print('No firmware was built or flashed. Keep the original export private.')


if __name__ == '__main__':
    main()
