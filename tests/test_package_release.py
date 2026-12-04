"""Exercise release identity, repeatability and rejection of stale or forged ZIPs."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('package_verifier', ROOT / 'scripts/verify_package.py')
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)


class ReleasePackageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='armada-release-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for directory in ('scripts', 'dist', 'py_modules/armada_compat', 'docs'):
            (self.root / directory).mkdir(parents=True)
        for filename in ('package.py', 'verify_package.py'):
            shutil.copyfile(ROOT / 'scripts' / filename, self.root / 'scripts' / filename)
        for filename in ('plugin.json', 'main.py', 'LICENSE', 'README.md', 'CHANGELOG.md', 'dist/index.js', 'scripts/install.py'):
            (self.root / filename).write_text('{}' if filename == 'plugin.json' else 'fixture\n')
        self.package = {'version': '0.0.2', 'armadaCompatTarget': 'native'}
        self.write_metadata()

    def write_metadata(self):
        (self.root / 'package.json').write_text(json.dumps(self.package))
        (self.root / 'package-lock.json').write_text(json.dumps({'version': '0.0.2', 'packages': {'': {'version': '0.0.2'}}}))
        (self.root / 'py_modules/armada_compat/common.py').write_text('VERSION = "0.0.2"\nBUILD_STATE = "release"\n')

    def build(self):
        result = subprocess.run([sys.executable, str(self.root / 'scripts/package.py')], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def rewrite_manifest(self, key, value):
        archive = self.root / 'artifacts/armada-compat-v0.0.2.zip'
        with zipfile.ZipFile(archive) as bundle:
            files = {name: bundle.read(name) for name in bundle.namelist()}
        manifest = json.loads(files['armada-compat/build-manifest.json'])
        manifest[key] = value
        files['armada-compat/build-manifest.json'] = json.dumps(manifest).encode()
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as bundle:
            for name, data in files.items():
                bundle.writestr(name, data)
        (self.root / 'artifacts/SHA256SUMS').write_text(hashlib.sha256(archive.read_bytes()).hexdigest() + '  ' + archive.name + '\n')

    def test_native_and_container_packages_have_distinct_release_identity(self):
        for target, filename in [('native', 'armada-compat-v0.0.2.zip'), ('droidspaces', 'armada-compat-ds-v0.0.2.zip')]:
            with self.subTest(target=target):
                self.package['armadaCompatTarget'] = target
                self.write_metadata()
                result = self.build()
                self.assertEqual(Path(result['path']).name, filename)
                self.assertEqual((result['build_state'], result['version'], result['target']), ('release', '0.0.2', target))
                self.assertTrue(verifier.verify(self.root)['ok'])

    def test_repackaging_ignores_source_modification_times(self):
        first = self.build()
        os.utime(self.root / 'README.md', (1700000000, 1700000000))
        self.assertEqual(self.build()['sha256'], first['sha256'])

    def test_mismatched_version_or_build_state_is_rejected(self):
        cases = [('package-lock.json', '{"version":"0.0.1","packages":{"":{"version":"0.0.2"}}}'),
                 ('py_modules/armada_compat/common.py', 'VERSION="0.0.1"\nBUILD_STATE="release"\n'),
                 ('py_modules/armada_compat/common.py', 'VERSION="0.0.2"\nBUILD_STATE="development"\n')]
        for filename, contents in cases:
            with self.subTest(filename=filename, contents=contents):
                self.write_metadata()
                (self.root / filename).write_text(contents)
                with self.assertRaisesRegex(ValueError, 'mismatch'):
                    verifier.release_metadata(self.root)

    def test_stale_source_is_rejected(self):
        self.build()
        (self.root / 'README.md').write_text('changed after packaging')
        with self.assertRaisesRegex(ValueError, 'Stale package'):
            verifier.verify(self.root)

    def test_archive_digest_and_checksum_filename_are_checked(self):
        result = self.build()
        checksum = self.root / 'artifacts/SHA256SUMS'
        checksum.write_text(result['sha256'] + '  wrong-variant.zip\n')
        with self.assertRaisesRegex(ValueError, 'SHA256 or filename'):
            verifier.verify(self.root)
        self.build()
        archive = Path(result['path'])
        archive.write_bytes(archive.read_bytes() + b'tampered')
        with self.assertRaisesRegex(ValueError, 'SHA256 or filename'):
            verifier.verify(self.root)

    def test_forged_release_metadata_is_rejected_even_with_a_valid_digest(self):
        for key, value in [('build_state', 'development'), ('version', '0.0.1'), ('target', 'droidspaces')]:
            with self.subTest(key=key):
                self.build()
                self.rewrite_manifest(key, value)
                with self.assertRaisesRegex(ValueError, 'Invalid release metadata'):
                    verifier.verify(self.root)

    def test_unknown_target_and_prerelease_version_are_rejected(self):
        for key, value in [('armadaCompatTarget', 'unknown'), ('version', '0.0.2-dev')]:
            with self.subTest(key=key):
                self.package = {'version': '0.0.2', 'armadaCompatTarget': 'native', key: value}
                self.write_metadata()
                with self.assertRaisesRegex(ValueError, 'Invalid release'):
                    verifier.release_metadata(self.root)


if __name__ == '__main__':
    unittest.main()