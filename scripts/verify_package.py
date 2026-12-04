"""Reject incomplete, stale, linked or over-broad release packages."""
import ast
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def release_metadata(root=ROOT):
    package = json.loads((root / 'package.json').read_text())
    version = package['version']
    target = package['armadaCompatTarget']
    if not isinstance(version, str) or not re.fullmatch(r'(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)', version):
        raise ValueError('Invalid release version')
    if target not in ('native', 'droidspaces'):
        raise ValueError('Invalid release target')
    lock = json.loads((root / 'package-lock.json').read_text())
    if lock['version'] != version or lock['packages']['']['version'] != version:
        raise ValueError('Package lock version mismatch')
    constants = {}
    for node in ast.parse((root / 'py_modules/armada_compat/common.py').read_text()).body:
        if isinstance(node, ast.Assign):
            for name in node.targets:
                if isinstance(name, ast.Name) and name.id in ('VERSION', 'BUILD_STATE'):
                    constants[name.id] = ast.literal_eval(node.value)
    if constants != {'VERSION': version, 'BUILD_STATE': 'release'}:
        raise ValueError('Backend release metadata mismatch')
    return {'build_state': 'release', 'schema_version': 1, 'version': version, 'target': target}


def archive_name(metadata):
    variant = '-ds' if metadata['target'] == 'droidspaces' else ''
    return f"armada-compat{variant}-v{metadata['version']}.zip"


def sources(root=ROOT):
    files = [root / name for name in ['plugin.json', 'package.json', 'main.py', 'LICENSE', 'README.md', 'CHANGELOG.md', 'dist/index.js', 'scripts/install.py']]
    files += sorted((root / 'py_modules').rglob('*.py'))
    files += sorted((root / 'docs').rglob('*.md'))
    files += sorted((root / 'docs/images').glob('*.png'))
    for file in files:
        if file.is_symlink() or not file.is_file() or any((root / parent).is_symlink() for parent in file.relative_to(root).parents if str(parent) != '.'):
            raise ValueError('Unsafe package source: ' + str(file))
    return files


def verify(root=ROOT):
    metadata = release_metadata(root)
    archive = root / 'artifacts' / archive_name(metadata)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    checksums = (root / 'artifacts/SHA256SUMS').read_text().splitlines()
    if len(checksums) != 1 or checksums[0].split() != [digest, archive.name]:
        raise ValueError('Package SHA256 or filename mismatch')
    expected_files = {str(file.relative_to(root)): file for file in sources(root)}
    with zipfile.ZipFile(archive) as bundle:
        names = bundle.namelist()
        if len(names) != len(set(names)) or bundle.testzip() is not None:
            raise ValueError('Duplicate/corrupt ZIP')
        wanted = {'armada-compat/' + name for name in expected_files} | {'armada-compat/build-manifest.json'}
        if set(names) != wanted:
            raise ValueError('Unexpected or missing package files')
        manifest = json.loads(bundle.read('armada-compat/build-manifest.json'))
        if {key: manifest.get(key) for key in metadata} != metadata:
            raise ValueError('Invalid release metadata')
        if set(manifest['files']) != set(expected_files):
            raise ValueError('Invalid manifest file list')
        for entry in bundle.infolist():
            relative = PurePosixPath(entry.filename)
            if relative.is_absolute() or '..' in relative.parts or stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError('Unsafe ZIP path')
            if entry.file_size > 20 * 1024 * 1024:
                raise ValueError('Oversized package member')
        for name, file in expected_files.items():
            content = bundle.read('armada-compat/' + name)
            if content != file.read_bytes():
                raise ValueError('Stale package: ' + name)
            if manifest['files'][name] != hashlib.sha256(content).hexdigest():
                raise ValueError('Manifest mismatch: ' + name)
    return {'ok': True, **metadata, 'path': str(archive), 'sha256': digest, 'files': len(names), 'bytes': archive.stat().st_size}


if __name__ == '__main__':
    print(json.dumps(verify(), indent=2))
