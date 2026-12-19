"""Verify generated beta profiles and write credential-free remote validation fixtures."""
import argparse
import json
from pathlib import Path
import sys
import yaml

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--addon', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.addon / 'app'))
    import core
    import source_config
    import firmware

    manifest = source_config.BETA
    assert manifest and core.ref() == manifest['commit']
    assert core.start_channel('ec8ae0ed_esp_screen_manager') is None
    assert core.channel() is None
    assert core.REPO.endswith('/MaxGramser/homeassistant_espscreen')
    assert 'MaxGramser/homeassistant_espscreen/releases/' in firmware.idf_constraints()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / 'secrets.yaml').write_text('wifi_ssid: "check-wifi"\nwifi_password: "check-wifi-password"\n')
    for board in ('guition', 'jc8012p4a1v3'):
        name = 'hebrew-' + board
        profile = core.installation_yaml({'board': board, 'name': name, 'friendly_name': 'Hebrew bench', 'language': 'he'})
        parsed = yaml.load(profile, Loader=firmware.LenientLoader)
        sub = parsed['substitutions']
        package = parsed['packages']['display']
        assert sub['LANGUAGE'] == 'he'
        assert sub['GITHUB_REF'] == package['ref'] == manifest['commit']
        assert sub['TESSERA_SOURCE_REPOSITORY'] == manifest['repository']
        assert package['url'] == 'https://github.com/' + manifest['repository']
        assert package['files'] == [f'packages/{board}.yaml']
        assert firmware.profile_meta(profile)['screen'] is True
        assert not firmware.profile_meta(profile.replace(package['url'], core.REPO))['screen']
        # Randomly generated test keys and dummy Wi-Fi are never exported.
        (args.out / (name + '.yaml')).write_text(profile, encoding='utf-8')
        (args.out / (name + '.local.yaml')).write_text('{}\n', encoding='utf-8')
        print('PASS pinned beta profile:', board, manifest['commit'])

    source_config.BETA = None
    core.set_channel(None)
    baseline = core.installation_yaml({'board': 'guition', 'name': 'stable-check', 'friendly_name': 'Stable', 'language': 'en'})
    parsed = yaml.load(baseline, Loader=firmware.LenientLoader)
    assert parsed['packages']['display']['url'] == core.REPO
    assert parsed['packages']['display']['ref'] == 'main'
    assert 'TESSERA_SOURCE_REPOSITORY' not in parsed['substitutions']
    assert 'GITHUB_REF' not in parsed['substitutions']
    print('PASS upstream defaults unchanged')

if __name__ == '__main__':
    main()
