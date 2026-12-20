import json
import os
import unittest
from unittest.mock import patch
import zipfile
import yaml
from test_hebrew_beta_start import BetaStartTests, MANIFEST
from test_prepare_hebrew_profile import PROFILE, SECRETS
from hebrew_beta_start import RECEIPT
from hebrew_beta_multi import prepare_two, SECOND_RECEIPT
from hebrew_beta_scope import only_target
from prepare_hebrew_profile import MigrationError


class MultiTests(BetaStartTests):
    def second(self, node='small', name='small', board='guition', secrets=SECRETS.replace('fake-api', 'small-api').replace('fake-ota', 'small-ota')):
        path = self.imports / 'small.zip'
        profile = PROFILE.replace('example', name).replace('DEVICE_NAME: ' + name, 'DEVICE_NAME: ' + node).replace('jc8012p4a1v3.yaml', board + '.yaml')
        with zipfile.ZipFile(path, 'w') as z:
            z.writestr(f'{name}/{name}.yaml', profile)
            z.writestr(f'{name}/{name}.local.yaml', 'substitutions:\n  LABEL: !secret wifi_ssid\n')
            z.writestr(f'{name}/secrets.yaml', secrets)
        self.options.write_text(json.dumps({'beta_import_archive': 'screen.zip', 'beta_import_board':'jc8012p4a1v3','beta_import_second_archive':'small.zip'}))
        return path

    def two(self, manifest=MANIFEST):
        return prepare_two(self.options, self.imports, self.dest, manifest)

    def test_add_second_and_restart(self):
        self.assertEqual(self.start(), 'example')
        primary = (self.dest / 'example.yaml').read_bytes()
        local = (self.dest / 'example.local.yaml').read_bytes()
        original_secret = yaml.safe_load((self.dest / 'secrets.yaml').read_text())
        archive = self.second()
        before = archive.read_bytes()
        self.assertEqual(self.two(), ('example', 'small'))
        self.assertEqual((self.dest / 'example.yaml').read_bytes(), primary)
        self.assertEqual((self.dest / 'example.local.yaml').read_bytes(), local)
        merged = yaml.safe_load((self.dest / 'secrets.yaml').read_text())
        self.assertEqual({k:merged[k] for k in original_secret}, original_secret)
        self.assertIn('small-api', merged.values())
        self.assertNotIn('!secret api_key', (self.dest / 'small.yaml').read_text())
        self.assertEqual(archive.read_bytes(), before)
        self.assertEqual((self.dest / SECOND_RECEIPT).stat().st_mode & 0o777, 0o600)
        archive.unlink()
        self.archive.unlink()
        self.write_options(archive='')
        self.assertEqual(self.two(), ('example', 'small'))
        self.assertEqual((self.dest / 'example.yaml').read_bytes(), primary)

    def test_wrong_board_and_duplicate(self):
        self.start()
        original = (self.dest / 'secrets.yaml').read_bytes()
        for kwargs in ({'node':'example'}, {'name':'example'}, {'board':'jc8012p4a1v3'}):
            self.second(**kwargs)
            with self.assertRaises(MigrationError):
                self.two()
            self.assertEqual((self.dest / 'secrets.yaml').read_bytes(), original)
            self.assertFalse((self.dest / SECOND_RECEIPT).exists())

    def test_interrupted_import_recovers(self):
        self.start()
        self.second()
        import hebrew_beta_multi as m
        original = m.atomic_text
        def interrupt(path, content):
            if path.name == SECOND_RECEIPT:
                raise OSError('interrupted')
            original(path, content)
        with patch.object(m, 'atomic_text', side_effect=interrupt):
            with self.assertRaises(OSError):
                self.two()
        self.assertEqual(self.two(), ('example', 'small'))

    def test_existing_file_conflict(self):
        self.start()
        self.second()
        old = (self.dest / 'secrets.yaml').read_bytes()
        (self.dest / 'small.local.yaml').write_text('custom: true')
        with self.assertRaises(MigrationError):
            self.two()
        self.assertEqual((self.dest / 'secrets.yaml').read_bytes(), old)

    def test_scope_two_only(self):
        with patch.dict(os.environ, {'TESSERA_BETA_TARGET_NODES':'example,small'}, clear=True):
            self.assertEqual(only_target([{'node':'example'}, {'node':'small'}, {'node':'other'}]), [{'node':'example'}, {'node':'small'}])


if __name__ == '__main__':
    unittest.main()
