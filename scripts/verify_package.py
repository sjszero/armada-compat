"""Reject incomplete, stale, linked or over-broad development packages."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile
ROOT=Path(__file__).resolve().parents[1]


def sources(root=ROOT):
    files=[root/name for name in ['plugin.json','package.json','main.py','LICENSE','README.md','dist/index.js','scripts/install.py']]
    files+=sorted((root/'py_modules').rglob('*.py'))
    files+=sorted((root/'docs').rglob('*.md'))
    files+=sorted((root/'docs/images').glob('*.png'))
    for file in files:
        if file.is_symlink() or not file.is_file() or any((root/parent).is_symlink() for parent in file.relative_to(root).parents if str(parent)!='.'):
            raise ValueError('Unsafe package source: '+str(file))
    return files


def verify(root=ROOT):
    archive=root/'artifacts/armada-compat-dev.zip'
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    expected=(root/'artifacts/SHA256SUMS').read_text().split()[0]
    if digest!=expected:raise ValueError('Package SHA256 mismatch')
    expected_files={str(file.relative_to(root)):file for file in sources(root)}
    with zipfile.ZipFile(archive) as bundle:
        names=bundle.namelist()
        if len(names)!=len(set(names)) or bundle.testzip() is not None:raise ValueError('Duplicate/corrupt ZIP')
        wanted={'armada-compat/'+name for name in expected_files}|{'armada-compat/build-manifest.json'}
        if set(names)!=wanted:raise ValueError('Unexpected or missing package files')
        manifest=json.loads(bundle.read('armada-compat/build-manifest.json'))
        if manifest['build_state']!='development' or manifest['schema_version']!=1:raise ValueError('Invalid build state')
        for entry in bundle.infolist():
            relative=PurePosixPath(entry.filename)
            if relative.is_absolute() or '..' in relative.parts or stat.S_ISLNK(entry.external_attr>>16):
                raise ValueError('Unsafe ZIP path')
            if entry.file_size>20*1024*1024:raise ValueError('Oversized package member')
        for name,file in expected_files.items():
            content=bundle.read('armada-compat/'+name)
            if content!=file.read_bytes():raise ValueError('Stale package: '+name)
            if manifest['files'][name]!=hashlib.sha256(content).hexdigest():raise ValueError('Manifest mismatch: '+name)
    return {'ok':True,'sha256':digest,'files':len(names),'bytes':archive.stat().st_size}


if __name__=='__main__':print(json.dumps(verify(),indent=2))