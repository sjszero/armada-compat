"""Bounded local reads, atomic state and Steam's text KeyValues format."""
import json
import os
import re
import stat
import tempfile
import fcntl
import threading
import secrets
from contextlib import contextmanager
from pathlib import Path

VERSION = "0.0.2"
BUILD_STATE = "release"
MAX_TEXT = 2 * 1024 * 1024


def text(path, limit=MAX_TEXT, tail=False):
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                return ""
            if tail:
                f.seek(max(0, os.fstat(f.fileno()).st_size - limit))
            return f.read(limit).decode("utf-8", "replace")
    except OSError:
        return ""


def read_json(path, default=None):
    try:
        return json.loads(text(path, 32 * 1024 * 1024))
    except (ValueError, TypeError):
        return {} if default is None else default


SCHEMA_VERSION = 1
_MISSING = object()
_lock_guard = threading.Lock()
_thread_locks = {}
_held = threading.local()


@contextmanager
def directory_fd(path, create=False, private=False):
    """Pin each directory; privileged writes never traverse user-writable parents."""
    path = Path(os.path.abspath(path))
    # Non-root component workers cannot gain privileges through a user's home alias.
    if os.geteuid() != 0:
        path = path.parent.resolve() / path.name
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        parts = path.parts[1:]
        for index, part in enumerate(parts):
            if create:
                try:
                    os.mkdir(part, mode=0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            final = index == len(parts) - 1
            if os.geteuid() == 0 and (info.st_uid != 0 or
                    (info.st_mode & 0o022 and not (not final and info.st_mode & stat.S_ISVTX))):
                raise ValueError('SEC_PATH：root 拒绝写入其他用户可替换的目录')
        if private:
            if os.fstat(fd).st_uid != os.geteuid():
                raise ValueError('SEC_OWNER：状态目录属主不匹配')
            os.fchmod(fd, 0o700)
        yield fd
    finally:
        os.close(fd)


def regular_info(fd, owner=False):
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError('配置文件类型或大小无效：拒绝特殊文件与硬链接')
    if owner and info.st_uid != os.geteuid():
        raise ValueError('SEC_OWNER：文件属主不匹配')
    return info


@contextmanager
def file_lock(path):
    """Reentrant thread lock plus a stable flock held across read/modify/replace."""
    path = Path(os.path.abspath(path))
    key = str(path)
    with _lock_guard:
        lock = _thread_locks.setdefault(key, threading.RLock())
    with lock:
        held = getattr(_held, 'paths', {})
        if key in held:
            yield held[key]
            return
        with directory_fd(path.parent, create=True) as parent:
            fd = os.open('.' + path.name + '.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW |
                         os.O_NONBLOCK | os.O_CLOEXEC, 0o600, dir_fd=parent)
            try:
                regular_info(fd, owner=True)
                os.fchmod(fd, 0o600)
                fcntl.flock(fd, fcntl.LOCK_EX)
                held[key] = parent
                _held.paths = held
                try:
                    yield parent
                finally:
                    held.pop(key, None)
                    fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)


def read_object(path, limit=32 * 1024 * 1024):
    """Strict no-follow bounded JSON read. Corrupt state is never silently reset."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except FileNotFoundError:
        return {}
    except OSError as error:
        raise ValueError('配置文件类型或大小无效：' + str(path)) from error
    try:
        with os.fdopen(fd, 'rb') as source:
            info = regular_info(source.fileno())
            if info.st_size > limit:
                raise ValueError('配置文件类型或大小无效：' + str(path))
            body = source.read(limit + 1)
            if len(body) > limit:
                raise ValueError('配置文件类型或大小无效：' + str(path))
            value = json.loads(body)
    except (OSError, UnicodeError, ValueError) as error:
        raise ValueError('配置无法读取，类型或大小无效，请修复后重试：' + str(path)) from error
    if not isinstance(value, dict):
        raise ValueError('配置必须为对象：' + str(path))
    return value


def read_state(path, limit=32 * 1024 * 1024):
    value = read_object(path, limit)
    version = value.pop('schema_version', 0)
    if type(version) is not int or version not in (0, SCHEMA_VERSION):
        raise ValueError('STATE_SCHEMA：不支持的状态版本；保留原文件，请使用匹配版本或从备份恢复')
    # v0 -> v1: payload is unchanged; version is persisted on the next successful write.
    return value


def atomic_json(path, data, original=_MISSING, preserve=False):
    path = Path(path)
    body = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()
    with file_lock(path) as parent:
        previous = None
        try:
            info = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError('配置文件类型或大小无效：拒绝链接或特殊文件')
            if os.geteuid() == 0 and info.st_uid != 0:
                raise ValueError('SEC_OWNER：root 状态文件属主不匹配')
            previous = info
        except FileNotFoundError:
            pass
        if original is not _MISSING and read_object(path) != original:
            raise ValueError('Armada 配置刚被其他程序修改，请刷新后重试')
        tmp = '.state-' + secrets.token_hex(12)
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                     0o600, dir_fd=parent)
        try:
            with os.fdopen(fd, 'wb') as output:
                if preserve and previous:
                    os.fchown(output.fileno(), previous.st_uid, previous.st_gid)
                    os.fchmod(output.fileno(), stat.S_IMODE(previous.st_mode) & 0o777)
                output.write(body)
                output.flush()
                os.fsync(output.fileno())
            if original is not _MISSING and read_object(path) != original:
                raise ValueError('Armada 配置刚被其他程序修改，请刷新后重试')
            os.replace(tmp, path.name, src_dir_fd=parent, dst_dir_fd=parent)
            os.fsync(parent)
        finally:
            try:
                os.unlink(tmp, dir_fd=parent)
            except FileNotFoundError:
                pass


def state_json(path, data):
    # Only plugin-owned state gets this marker, never Armada's external schema.
    atomic_json(path, {**data, 'schema_version': SCHEMA_VERSION})


def update_state(path, change):
    with file_lock(path):
        value = read_state(path)
        result = change(value)
        state_json(path, value)
        return result


def appid(value):
    value = str(value)
    if not re.fullmatch(r"[1-9][0-9]{0,9}", value) or int(value) > 4294967295:
        raise ValueError("无效的游戏 AppID")
    return value


def vdf(source):
    # Comments and escaped quotes must be handled before interpreting braces.
    tokens = []
    pattern = r'"((?:\\.|[^"\\])*)"|(?P<brace>[{}])|(?P<comment>//[^\n]*)|(?P<bare>[^\s"{}]+)'
    for match in re.finditer(pattern, source):
        if match.group("comment"):
            continue
        if match.group(1) is not None:
            tokens.append(re.sub(r'\\([\\"])', r'\1', match.group(1)))
        elif match.group("brace"):
            tokens.append(match.group("brace"))
        elif match.group("bare"):
            tokens.append(match.group("bare"))
    index = 0

    def parse(depth=0):
        nonlocal index
        if depth > 40:
            raise ValueError("VDF nesting limit")
        result = {}
        while index < len(tokens):
            key = tokens[index]
            index += 1
            if key == "}":
                return result
            if key == "{" or index >= len(tokens):
                raise ValueError("Malformed VDF")
            value = tokens[index]
            index += 1
            result[key] = parse(depth + 1) if value == "{" else value
        return result
    return parse()


def read_vdf(path):
    try:
        return vdf(text(path))
    except ValueError:
        return {}


def find_key(obj, key):
    if not isinstance(obj, dict):
        return None
    for name, value in obj.items():
        if name.lower() == key.lower():
            return value
        found = find_key(value, key)
        if found is not None:
            return found
    return None


def beneath(path, parent):
    try:
        Path(path).resolve().relative_to(Path(parent).resolve())
        return True
    except (ValueError, OSError):
        return False