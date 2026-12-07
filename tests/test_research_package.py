"""Synthetic ZIP fixtures test transfer validation; none are live research evidence."""
import hashlib
from pathlib import Path
import stat
import tempfile
import unittest
import zipfile
from tools.verify_research_package import REQUIRED, verify_archive


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'synthetic-package.zip'
        self.files = {name: b'SYNTHETIC TEST SCAFFOLD\n' for name in REQUIRED - {'SHA256SUMS'}}

    def write(self, files=None, manifest=None, extra=None):
        files = self.files if files is None else files
        if manifest is None:
            manifest = ''.join(hashlib.sha256(v).hexdigest() + '  ' + k + '\n' for k, v in sorted(files.items()))
        with zipfile.ZipFile(self.path, 'w') as z:
            for k, v in files.items(): z.writestr(k, v)
            z.writestr('SHA256SUMS', manifest)
            if extra is not None:
                name, content = extra
                if isinstance(name, str):
                    info = zipfile.ZipInfo(name)
                    info.filename = name  # preserve hostile backslashes even on Windows
                    name = info
                z.writestr(name, content)
        return hashlib.sha256(self.path.read_bytes()).hexdigest()

    def test_valid_fixture_without_execution_or_modification(self):
        digest = self.write()
        before = self.path.read_bytes()
        result = verify_archive(self.path, digest)
        self.assertTrue(result['manifest_verified'])
        self.assertFalse(result['research_audit_executed'])
        self.assertFalse(result['integration_performed'])
        self.assertEqual(before, self.path.read_bytes())

    def test_unpinned_fixture_rejected_by_default(self):
        self.write()
        with self.assertRaisesRegex(ValueError, 'package SHA256 mismatch'): verify_archive(self.path)

    def test_changed_member_rejected(self):
        manifest = ''.join('0'*64 + '  ' + name + '\n' for name in sorted(self.files))
        digest = self.write(manifest=manifest)
        with self.assertRaisesRegex(ValueError, 'file SHA256 mismatch'): verify_archive(self.path, digest)

    def test_missing_file_rejected(self):
        files = dict(self.files)
        files.pop('INTEGRATION.md')
        digest = self.write(files=files)
        with self.assertRaisesRegex(ValueError, 'required'): verify_archive(self.path, digest)

    def test_unlisted_file_rejected(self):
        digest = self.write(extra=('unlisted.txt', b'unlisted'))
        with self.assertRaisesRegex(ValueError, 'cover every'): verify_archive(self.path, digest)

    def test_traversal_absolute_and_windows_paths_rejected(self):
        for name in ['../escape', '/escape', 'C:/escape', 'research/../../escape', 'research\\escape']:
            with self.subTest(name=name):
                digest = self.write(extra=(name, b'unsafe'))
                with self.assertRaisesRegex(ValueError, 'unsafe'): verify_archive(self.path, digest)

    def test_case_collision_rejected(self):
        digest = self.write(extra=('integration.md', b'collision'))
        with self.assertRaisesRegex(ValueError, 'colliding'): verify_archive(self.path, digest)

    def test_symlink_rejected(self):
        link = zipfile.ZipInfo('link')
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        digest = self.write(extra=(link, b'outside'))
        with self.assertRaisesRegex(ValueError, 'links'): verify_archive(self.path, digest)

    def test_duplicate_manifest_rejected(self):
        manifest = ''.join(hashlib.sha256(v).hexdigest() + '  ' + k + '\n' for k,v in sorted(self.files.items()))
        manifest += manifest.splitlines()[0] + '\n'
        digest = self.write(manifest=manifest)
        with self.assertRaisesRegex(ValueError, 'duplicate manifest'): verify_archive(self.path, digest)

    def test_malformed_manifest_rejected(self):
        digest = self.write(manifest='invalid checksum\n')
        with self.assertRaisesRegex(ValueError, 'malformed'): verify_archive(self.path, digest)


if __name__ == '__main__': unittest.main()
