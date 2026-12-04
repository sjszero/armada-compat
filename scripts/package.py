"""Create a deterministic release ZIP with version, target and file hashes."""
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import zipfile
from verify_package import ROOT, archive_name, release_metadata, sources, verify

metadata = release_metadata()
files = {str(path.relative_to(ROOT)): path.read_bytes() for path in sources()}
manifest = {**metadata, 'files': {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())}}
files['build-manifest.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
out = ROOT / 'artifacts'
out.mkdir(exist_ok=True)
archive = out / archive_name(metadata)
fd, temporary = tempfile.mkstemp(prefix='.package-', suffix='.zip', dir=out)
os.close(fd)
try:
    with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED) as bundle:
        for name, data in sorted(files.items()):
            entry = zipfile.ZipInfo('armada-compat/' + name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o644) << 16
            entry.compress_type = zipfile.ZIP_DEFLATED
            bundle.writestr(entry, data)
    with zipfile.ZipFile(temporary) as bundle:
        if bundle.testzip() is not None:
            raise ValueError('ZIP validation failed')
    os.replace(temporary, archive)
finally:
    Path(temporary).unlink(missing_ok=True)
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
(out / 'SHA256SUMS').write_text(digest + '  ' + archive.name + '\n')
print(json.dumps(verify(), indent=2))