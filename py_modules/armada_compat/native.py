"""Native ArmadaOS paths and unprivileged Steam tool registration."""

import json
import os
import pwd
import re
import subprocess
from pathlib import Path

NATIVE_HOME = Path("/var/home/armada")
MANAGED_TOOLS = Path("/var/lib/armada-compat-tools")
SYSTEM_TOOLS = Path("/usr/share/steam/compatibilitytools.d")

# This fixed, isolated worker writes only with the Steam user's credentials.
# Never let a root backend create links through a user-replaceable home tree.
REGISTER_WORKER = r"""
import json, os, pathlib, sys
root, target = map(pathlib.Path, sys.argv[1:3])
remove = sys.argv[3] == 'remove'
if root.stat().st_uid != os.geteuid():
    raise ValueError('Steam owner changed; registration stopped')
parent = root / 'compatibilitytools.d'
if parent.is_symlink():
    raise ValueError('Steam tool directory must not be a symbolic link')
parent.mkdir(mode=0o755, exist_ok=True)
link = parent / target.name
created = False
if remove:
    if link.is_symlink() and os.readlink(link) == str(target):
        link.unlink()
else:
    try:
        link.symlink_to(target, target_is_directory=True)
        created = True
    except FileExistsError:
        if not link.is_symlink() or os.readlink(link) != str(target):
            raise ValueError('Steam registration exists; refusing overwrite')
print(json.dumps({'path': str(link), 'created': created}))
"""


def register_tool(steam_root, target, remove=False):
    """Register a root-managed tool as Steam's owner, without running the tool."""
    root, target = Path(steam_root).resolve(), Path(target)
    if not target.is_absolute() or not re.fullmatch(
        r"armada-[A-Za-z0-9._+-]{1,230}", target.name
    ):
        raise ValueError("SEC_PATH：兼容工具注册路径无效")
    uid = root.stat().st_uid
    if uid == 0:
        raise ValueError("SEC_OWNER：Steam 必须由普通用户拥有")
    account = pwd.getpwuid(uid)
    credentials = {}
    if os.geteuid() == 0:
        credentials = {
            "user": uid,
            "group": account.pw_gid,
            "extra_groups": os.getgrouplist(account.pw_name, account.pw_gid),
        }
    elif os.geteuid() != uid:
        raise ValueError("SEC_OWNER：不能以其他用户身份注册兼容工具")
    try:
        result = subprocess.run(
            [
                "/usr/bin/python3",
                "-I",
                "-c",
                REGISTER_WORKER,
                str(root),
                str(target),
                "remove" if remove else "register",
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
            cwd="/",
            env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
            **credentials,
        )
    except subprocess.CalledProcessError as error:
        raise ValueError(
            "Steam 工具注册失败：" + error.stderr.strip()[-1000:]
        ) from error
    return json.loads(result.stdout)
