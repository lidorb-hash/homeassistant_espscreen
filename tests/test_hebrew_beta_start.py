import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from hebrew_beta_start import prepare_start, RECEIPT
from hebrew_beta_scope import only_target
from prepare_hebrew_profile import MigrationError
from test_prepare_hebrew_profile import PROFILE, SECRETS, SHA

MANIFEST = {'repository': 'lidorb-hash/homeassistant_espscreen', 'commit': SHA}


class BetaStartTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.imports = self.root / 'imports'
        self.imports.mkdir()
        self.dest = self.root / 'beta-profiles'
        self.options = self.root / 'options.json'
        self.archive = self.imports / 'screen.zip'
        self.write_options()
        with zipfile.ZipFile(self.archive, 'w') as z:
            z.writestr('example/example.yaml', PROFILE)
            z.writestr('example/example.local.yaml', '{}\n')
            z.writestr('example/secrets.yaml', SECRETS)

    def write_options(self, archive='screen.zip', board='jc8012p4a1v3'):
        self.options.write_text(json.dumps({'beta_import_archive': archive, 'beta_import_board': board}))

    def start(self, manifest=MANIFEST):
        return prepare_start(self.options, self.imports, self.dest, manifest)

    def test_explicit_local_import_and_restart(self):
        original = self.archive.read_bytes()
        self.assertEqual(self.start(), 'example')
        self.assertEqual(self.archive.read_bytes(), original)
        self.assertEqual((self.dest / RECEIPT).stat().st_mode & 0o777, 0o600)
        self.assertNotIn('fake-unrelated', (self.dest / 'secrets.yaml').read_text())
        profile = self.dest / 'example.yaml'
        before = profile.read_bytes()
        # Original may now be moved to private backup; restart never reimports.
        self.archive.unlink()
        self.write_options(archive='')
        self.assertEqual(self.start(), 'example')
        self.assertEqual(profile.read_bytes(), before)

    def test_no_implicit_import_or_wrong_board(self):
        self.write_options(archive='')
        with self.assertRaises(MigrationError):
            self.start()
        self.assertFalse(self.dest.exists())
        self.write_options(board='guition')
        with self.assertRaises(MigrationError):
            self.start()
        self.assertFalse(self.dest.exists())

    def test_existing_profile_never_replaced(self):
        self.start()
        before = (self.dest / 'example.yaml').read_bytes()
        self.write_options('different.zip')
        with self.assertRaises(MigrationError):
            self.start()
        self.write_options()
        with self.assertRaises(MigrationError):
            self.start({**MANIFEST, 'commit': 'f' * 40})
        self.assertEqual((self.dest / 'example.yaml').read_bytes(), before)

    def test_on_restart_reject_changed_source_or_extra_profile(self):
        self.start()
        p = self.dest / 'example.yaml'
        original = p.read_text()
        p.write_text(original.replace(SHA, 'f' * 40))
        with self.assertRaises(MigrationError):
            self.start()
        p.write_text(original)
        (self.dest / 'other.yaml').write_text('{}')
        with self.assertRaises(MigrationError):
            self.start()

    def test_reject_paths_and_symlinks(self):
        self.write_options('../screen.zip')
        with self.assertRaises(MigrationError):
            self.start()
        self.write_options('link.zip')
        (self.imports / 'link.zip').symlink_to(self.archive)
        with self.assertRaises(MigrationError):
            self.start()
        self.assertFalse(self.dest.exists())

    def test_scope_fails_closed(self):
        screens = [{'node': 'example'}, {'node': 'second'}, {'node': None}]
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(only_target(screens), [])
        with patch.dict(os.environ, {'TESSERA_BETA_TARGET_NODE': 'example'}):
            self.assertEqual(only_target(screens), [{'node': 'example'}])


if __name__ == '__main__':
    unittest.main()

