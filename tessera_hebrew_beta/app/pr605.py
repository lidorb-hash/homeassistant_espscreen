"""Compile an ephemeral, private copy against the exact PR checkout in the image."""
import os
from pathlib import Path
import yaml
import atomic
from source_config import BETA
from prepare_hebrew_profile import read_yaml, mapping, scalar
from hebrew_beta_start import node_from

def staged(profile):
    p = Path(profile)
    board = os.environ['PR605_BOARD']
    tree = read_yaml(p.read_text(encoding='utf8'))
    root = mapping(tree)
    packages = mapping(root['packages'])
    pkg = mapping(packages['display'])
    sub = mapping(root['substitutions'])
    if (board not in ('guition', 'jc8012p4a1v3')
            or node_from(p.read_text()) != os.environ['TESSERA_BETA_TARGET_NODE']
            or scalar(pkg['url']) != 'https://github.com/' + BETA['repository']
            or scalar(pkg['ref']) != BETA['commit']
            or scalar(sub['GITHUB_REF']) != BETA['commit']
            or scalar(sub['LANGUAGE']) != 'he'
            or 'FONT_DIR' in sub or 'external_components' in root
            or set(packages) - {'display', 'local_overrides'}
            or [scalar(x) for x in pkg['files'].value] != [f'packages/{board}.yaml']):
        raise ValueError('PR605 source, language or board mismatch')
    display = root['packages']
    display.value = [(k, yaml.ScalarNode('!include', f'/opt/pr605/{board}.yaml') if k.value == 'display' else v)
                     for k, v in display.value]
    dest = p.with_name('.pr605-build.local.yaml')
    atomic.write_text(dest, yaml.serialize(tree))
    return dest
