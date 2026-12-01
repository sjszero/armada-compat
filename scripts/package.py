"""Create an allowlisted internal development package with a content manifest."""
import hashlib
import json
import os
import tempfile
import zipfile
from pathlib import Path
from verify_package import ROOT, sources, verify
files=sources()
out=ROOT/'artifacts';out.mkdir(exist_ok=True)
manifest={'build_state':'development','schema_version':1,'files':{str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}}
archive=out/'armada-compat-dev.zip'
fd,name=tempfile.mkstemp(prefix='.package-',suffix='.zip',dir=out);os.close(fd)
try:
    with zipfile.ZipFile(name,'w',zipfile.ZIP_DEFLATED) as bundle:
        for file in files:bundle.write(file,'armada-compat/'+str(file.relative_to(ROOT)))
        bundle.writestr('armada-compat/build-manifest.json',json.dumps(manifest,indent=2))
    with zipfile.ZipFile(name) as bundle:
        if bundle.testzip() is not None:raise ValueError('ZIP validation failed')
    os.replace(name,archive)
finally:Path(name).unlink(missing_ok=True)
digest=hashlib.sha256(archive.read_bytes()).hexdigest()
(out/'SHA256SUMS').write_text(digest+'  '+archive.name+chr(10))
print(json.dumps({'build_state':'development','path':str(archive),**verify()},indent=2))
