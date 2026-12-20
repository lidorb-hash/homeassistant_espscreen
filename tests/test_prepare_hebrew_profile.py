from pathlib import Path
import tempfile
import unittest
import zipfile
import yaml

from prepare_hebrew_profile import prepare, write_private, MigrationError, read_yaml, mapping, scalar, FORK

SHA = '1234567890abcdef1234567890abcdef12345678'
PROFILE = """# fake test profile
substitutions:
  DEVICE_NAME: example
  DEVICE_FRIENDLY_NAME: Example
  LANGUAGE: en
  LVGL_ROTATION: '90'
esphome:
  name: ${DEVICE_NAME}
  friendly_name: ${DEVICE_FRIENDLY_NAME}
packages:
  display:
    url: https://github.com/MaxGramser/homeassistant_espscreen
    ref: screens-v0.4.124
    files: [packages/jc8012p4a1v3.yaml]
    refresh: 0s
  local_overrides: !include example.local.yaml
api:
  encryption:
    key: !secret api_key
ota:
  - platform: esphome
    password: !secret ota_password
wifi:
  ssid: !secret wifi_ssid
  password: !secret wifi_password
  power_save_mode: none
captive_portal:
"""
SECRETS = 'api_key: fake-api\nota_password: fake-ota\nwifi_ssid: fake-wifi\nwifi_password: fake-password\nunused: fake-unrelated\n'


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / 'export.zip'

    def export(self, profile=PROFILE, local='{}\n', secrets=SECRETS, extra=None):
        with zipfile.ZipFile(self.path, 'w') as z:
            z.writestr('example/example.yaml', profile)
            z.writestr('example/example.local.yaml', local)
            z.writestr('example/secrets.yaml', secrets)
            if extra:
                z.writestr(extra, '{}\n')

    def test_identity_and_secret_filter(self):
        self.export(local='substitutions:\n  CUSTOM_LABEL: hello\n')
        original = self.path.read_bytes()
        out = prepare(self.path, 'jc8012p4a1v3', SHA)
        before = mapping(read_yaml(PROFILE))
        after = mapping(read_yaml(out['example.yaml']))
        self.assertEqual(out['example.local.yaml'], 'substitutions:\n  CUSTOM_LABEL: hello\n')
        for key in ('api', 'ota', 'wifi', 'esphome'):
            self.assertEqual(yaml.serialize(before[key]), yaml.serialize(after[key]))
        sub = mapping(after['substitutions'])
        self.assertEqual(scalar(sub['LANGUAGE']), 'he')
        self.assertEqual(scalar(sub['LVGL_ROTATION']), '90')
        self.assertEqual(scalar(sub['GITHUB_REF']), SHA)
        self.assertEqual(scalar(sub['TESSERA_SOURCE_REPOSITORY']), FORK.removeprefix('https://github.com/'))
        pkg = mapping(mapping(after['packages'])['display'])
        self.assertEqual(scalar(pkg['url']), FORK)
        self.assertEqual(scalar(pkg['ref']), SHA)
        self.assertEqual(set(yaml.safe_load(out['secrets.yaml'])), {'api_key','ota_password','wifi_ssid','wifi_password'})
        dest = self.root / 'private'
        write_private(dest, out)
        self.assertEqual(dest.stat().st_mode & 0o777, 0o700)
        self.assertEqual((dest / 'secrets.yaml').stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            write_private(dest, out)
        self.assertEqual(self.path.read_bytes(), original)

    def test_both_boards(self):
        self.export(profile=PROFILE.replace('jc8012p4a1v3.yaml', 'guition.yaml'))
        self.assertIn('example.yaml', prepare(self.path, 'guition', SHA))
        with self.assertRaises(MigrationError):
            prepare(self.path, 'jc8012p4a1v3', SHA)

    def test_reject_unknown_source_and_unpinned_commit(self):
        self.export(profile=PROFILE.replace('MaxGramser/homeassistant_espscreen', 'someone/another'))
        with self.assertRaises(MigrationError):
            prepare(self.path, 'jc8012p4a1v3', SHA)
        self.export()
        with self.assertRaises(MigrationError):
            prepare(self.path, 'jc8012p4a1v3', 'main')

    def test_reject_source_override_and_missing_secret(self):
        self.export(local='substitutions:\n  GITHUB_REF: main\n')
        with self.assertRaises(MigrationError):
            prepare(self.path, 'jc8012p4a1v3', SHA)
        self.export(secrets=SECRETS.replace('api_key: fake-api\n',''))
        with self.assertRaises(MigrationError):
            prepare(self.path, 'jc8012p4a1v3', SHA)

    def test_reject_plugin_and_path_traversal(self):
        for entry in ('example/example.plugins.yaml', '../../evil.yaml'):
            self.export(extra=entry)
            with self.assertRaises(MigrationError):
                prepare(self.path, 'jc8012p4a1v3', SHA)

    def test_reject_duplicates_and_extra_include(self):
        self.export(profile=PROFILE.replace('  LANGUAGE: en','  LANGUAGE: en\n  LANGUAGE: he'))
        with self.assertRaises(MigrationError):
            prepare(self.path, 'jc8012p4a1v3', SHA)
        self.export(local='foo: !include other.yaml')
        with self.assertRaises(MigrationError):
            prepare(self.path, 'jc8012p4a1v3', SHA)

if __name__ == '__main__':
    unittest.main()

