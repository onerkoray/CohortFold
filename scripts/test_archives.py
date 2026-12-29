"""Synthetic regression controls for the offline release verifier."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_archives import read_zip, validate, parity


def indexed(data):
    rows = ''.join(hashlib.sha256(b).hexdigest() + '  ' + k + '\n' for k, b in data.items())
    return dict(data, SHA256SUMS=rows.encode('ascii'))


class Controls(unittest.TestCase):
    def archive(self, files, symlink=False):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / 'fixture.zip'
            with zipfile.ZipFile(path, 'w') as z:
                for name, data in indexed(files).items():
                    info = zipfile.ZipInfo('demo/' + name)
                    info.create_system = 3
                    info.external_attr = (0o120777 if symlink else 0o100644) << 16
                    z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
            return read_zip(path, 'demo')

    def test_valid_package(self):
        self.assertEqual(self.archive({'a': b'1'}), indexed({'a': b'1'}))

    def test_symlink(self):
        with self.assertRaises(ValueError):
            self.archive({'a': b'1'}, symlink=True)

    def test_case_alias(self):
        with self.assertRaises(ValueError):
            self.archive({'a': b'1', 'A': b'2'})

    def test_paths(self):
        for name in ['../file', 'a//b', 'a/./b', 'a\\b', '.git/config', '.env',
                     'notes.pdf', 'private.key', 'target/file', 'a.', 'snapshot.zlv']:
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.archive({name: b'demo'})

    def test_missing_extra_changed_or_duplicate(self):
        files = indexed({'a': b'1'})
        for other in [{'SHA256SUMS': files['SHA256SUMS']}, dict(files, b=b''),
                      dict(files, a=b'2'), dict(files, SHA256SUMS=files['SHA256SUMS']*2)]:
            with self.assertRaises(ValueError):
                validate(other)

    def test_web_drift(self):
        files = {'VERSION': b'1.0.0-rc.2', 'web/.kit-icons': b'', 'web/kit.json': b''}
        for prefix, items in [('engine/', indexed({'a': b'1'})), ('web/', indexed({'a': b'2'}))]:
            files.update({prefix + k: v for k, v in items.items()})
        with self.assertRaisesRegex(ValueError, 'source/web content mismatch'):
            parity(files, indexed({'a': b'3'}), '1.0.0-rc.2')


if __name__ == '__main__':
    unittest.main()
