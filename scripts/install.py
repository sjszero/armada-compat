"""Explicit root installer. Never replaces an existing plugin or restarts services."""
import ctypes
import errno
import json
import os
import secrets
import shutil
import stat
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def install(root=ROOT, parent=None, data=Path('/var/lib/armada-compat')):
    if os.geteuid()!=0:
        raise PermissionError('Installation requires sudo/root; no files changed.')
    root=Path(root)
    if not (root/'dist/index.js').is_file():
        raise ValueError('Missing frontend; run npm run build first.')
    if parent is None:
        parent=Path('/home/Gold/homebrew/plugins')
        if not parent.is_dir():parent=Path('/usr/share/decky-plugins')
    parent=Path(parent).resolve()
    libc=ctypes.CDLL(None,use_errno=True)
    if not hasattr(libc,'renameat2'):
        raise RuntimeError('renameat2 required for safe no-replace installation')
    libc.renameat2.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint]
    libc.renameat2.restype=ctypes.c_int
    parent_fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    stage=None
    try:
        info=os.fstat(parent_fd)
        if info.st_uid!=0 or info.st_mode&0o022:
            raise ValueError('Decky plugin directory must be root-owned and not group/world-writable')
        try:
            os.stat('armada-compat',dir_fd=parent_fd,follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError('Plugin already installed; refusing overwrite (including links).')
        name='.armada-install-'+secrets.token_hex(12)
        os.mkdir(name,mode=0o700,dir_fd=parent_fd)
        stage=Path(f'/proc/self/fd/{parent_fd}')/name
        plugin=stage/'armada-compat';plugin.mkdir(mode=0o755)
        files=[root/name for name in ['main.py','plugin.json','package.json','LICENSE','README.md','dist/index.js']]
        files+=sorted((root/'py_modules').rglob('*.py'))
        files+=sorted((root/'docs').rglob('*.md'))
        files+=sorted((root/'docs/images').glob('*.png'))
        if (root/'build-manifest.json').exists():files.append(root/'build-manifest.json')
        for source in files:
            # The administrator must trust this package and Decky's local owner.
            # Still refuse source links/special files to avoid accidental disclosure.
            fd=os.open(source,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
            with os.fdopen(fd,'rb') as stream:
                meta=os.fstat(stream.fileno())
                if not stat.S_ISREG(meta.st_mode) or meta.st_nlink!=1:
                    raise ValueError('Unsafe install source: '+str(source))
                target=plugin/source.relative_to(root)
                target.parent.mkdir(parents=True,exist_ok=True,mode=0o755)
                with target.open('xb') as output:
                    shutil.copyfileobj(stream,output);output.flush();os.fsync(output.fileno())
                target.chmod(0o644)
        # Reuse the reviewed backend's state-directory policy.
        sys.path.insert(0,str(root/'py_modules'))
        from armada_compat.common import directory_fd
        with directory_fd(data,create=True,private=True):pass
        if libc.renameat2(-100,os.fsencode(plugin),parent_fd,b'armada-compat',1)!=0:
            code=ctypes.get_errno()
            if code==errno.EEXIST:raise FileExistsError('Plugin appeared during installation; refusing overwrite')
            raise OSError(code,os.strerror(code))
        os.fsync(parent_fd)
    finally:
        if stage is not None:shutil.rmtree(stage)
        os.close(parent_fd)
    return {'installed':str(parent/'armada-compat'),'note':'Reload plugins in Decky. Steam/session was not restarted.'}


if __name__=='__main__':
    try:print(json.dumps(install()))
    except Exception as error:raise SystemExit(str(error))
