"""Installer policy audit plus an executed non-root refusal check."""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
source=(ROOT/'scripts/install.py').read_text()
tree=ast.parse(source)
for node in ast.walk(tree):
    if isinstance(node,(ast.Import,ast.ImportFrom)):
        modules=[alias.name for alias in node.names] if isinstance(node,ast.Import) else [node.module or '']
        if any(name.split('.')[0] in {'subprocess','urllib','requests','socket'} for name in modules):
            raise SystemExit('Installer must not download, execute commands or restart services')
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id in {'eval','exec'}:
        raise SystemExit('Installer cannot execute dynamic source')
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr in {'system','popen','execv','execve','spawnv'}:
        raise SystemExit('Installer cannot execute external commands')
options={'user':65534,'group':65534,'extra_groups':[]} if os.geteuid()==0 else {}
result=subprocess.run([sys.executable,str(ROOT/'scripts/install.py')],capture_output=True,text=True,timeout=10,**options)
if result.returncode==0 or 'requires sudo/root' not in result.stderr+result.stdout:
    raise SystemExit('Non-root installation did not fail safely: '+result.stdout+result.stderr)
print(json.dumps({'ok':True,'non_root_install_refused':True,'network_and_command_execution':False}))