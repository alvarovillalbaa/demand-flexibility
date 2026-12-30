"""Negative controls. No published file is modified."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import study


class ReplayControls(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name).resolve()

    def test_confined_paths(self):
        for name in ('', '.', '..', '../out', '/etc', 'a/../b', '.git/config', 'a//b'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                study.relative(name)

    def test_symlink_and_missing_input(self):
        root = self.directory
        (root / 'nested').mkdir()
        (root / 'redirect').symlink_to('nested')
        (root / 'nested/data').write_text('input')
        with self.assertRaises(ValueError):
            study.read(root, 'missing')
        with self.assertRaises(ValueError):
            study.read(root, 'redirect/data')
        with self.assertRaises(ValueError):
            study.read(root, 'redirect', 'other')

    def test_altered_input_is_not_exported(self):
        original = study.read
        out = self.directory / 'export'

        def altered(root, name, link=None):
            data = original(root, name, link)
            return data + b'!' if root == study.ROOT else data

        with patch.object(study, 'read', altered), self.assertRaisesRegex(ValueError, 'content mismatch'):
            study.stage(out)
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_changed_manifest(self):
        original = study.read

        def altered(root, name, link=None):
            data = original(root, name, link)
            return data + b' ' if name == 'bindings.json' else data

        with patch.object(study, 'read', altered), self.assertRaisesRegex(ValueError, 'freeze mismatch'):
            study.replay()

    def test_existing_directory_and_checkout_are_protected(self):
        with self.assertRaisesRegex(ValueError, 'destination exists'):
            study.stage(self.directory)
        with self.assertRaisesRegex(ValueError, 'outside the checkout'):
            study.stage(study.ROOT / 'export')


if __name__ == '__main__':
    unittest.main()
