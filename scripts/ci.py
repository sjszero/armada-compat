"""Run the same release gates locally and in CI; stop on the first failed gate."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
# Backend has no PyPI runtime dependencies. Reject accidental unaudited additions.
internal={'armada_compat'}
for file in [ROOT/'main.py',*sorted((ROOT/'py_modules').rglob('*.py'))]:
    for node in ast.walk(ast.parse(file.read_text())):
        if isinstance(node,ast.Import):names=[item.name.split('.')[0] for item in node.names]
        elif isinstance(node,ast.ImportFrom) and not node.level:names=[(node.module or '').split('.')[0]]
        else:continue
        for name in names:
            if name not in sys.stdlib_module_names|internal:
                raise SystemExit(f'Unaudited Python runtime dependency: {name} in {file.name}')
gates=[['npm','run','typecheck'],['npm','test'],[sys.executable,'scripts/audit_install.py'],
       ['npm','audit','--audit-level=moderate','--fetch-retries=0','--fetch-timeout=15000'],
       ['npm','run','build'],[sys.executable,'scripts/package.py'],[sys.executable,'scripts/verify_package.py']]
report=[]
cache=ROOT/'.test-cache';cache.mkdir(exist_ok=True)
for command in gates:
    print('\nGATE '+' '.join(command),flush=True)
    started=time.monotonic();result=subprocess.run(command,cwd=ROOT)
    report.append({'command':command,'returncode':result.returncode,'seconds':round(time.monotonic()-started,2)})
    (cache/'release-checks.json').write_text(json.dumps(report,indent=2))
    if result.returncode:raise SystemExit(result.returncode)
print('All software release gates passed. Hardware/game support still requires the documented target tests.')