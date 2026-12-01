"""Optional, per-prefix DLL/font payloads. No downloaded code or Wine is executed.

All mutations run as the prefix owner, even when Decky's backend is root.
Persistent receipts double as recovery journals; uninstall merges individual
registry values and refuses to overwrite files changed by another program.
"""
import concurrent.futures
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import pwd
import re
import selectors
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from .common import appid, state_json as atomic_json, read_state, text
from .component_catalog import ASSETS, BASE_URL, COMPONENTS, FONT_NAMES, public_catalog
from .steam import Steam
from .tools import MIRRORS, Tools, tls_context

MAX_FILE = 256 * 1024**2
OVERRIDES = r'Software\\Wine\\DllOverrides'
FONT_KEYS = (r'Software\\Microsoft\\Windows NT\\CurrentVersion\\Fonts',
             r'Software\\Microsoft\\Windows\\CurrentVersion\\Fonts')


def checked_path(base, relative, directory=False):
    """Refuse symlinked parents; leaf DLL symlinks are backed up, never followed."""
    parts = PurePosixPath(relative).parts
    if not parts or relative.startswith('/') or any(p in ('.', '..') for p in parts):
        raise ValueError('拒绝不安全的组件路径')
    current = Path(base)
    if current.is_symlink():
        raise ValueError('拒绝符号链接前缀')
    for part in parts if directory else parts[:-1]:
        current = current / part
        if current.is_symlink() or (current.exists() and not current.is_dir()):
            raise ValueError('组件路径的父目录不是普通目录')
    return Path(base).joinpath(*parts)


def read_bytes(path, limit=MAX_FILE):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError('组件文件类型或大小不受支持')
        result = f.read(limit + 1)
        if len(result) > limit:
            raise ValueError('组件文件过大')
        return result


def fingerprint(path):
    if path.is_symlink():
        return {'kind': 'link', 'target': os.readlink(path)}
    if not path.exists():
        return {'kind': 'absent'}
    return {'kind': 'file', 'sha256': hashlib.sha256(read_bytes(path)).hexdigest()}


def put(path, content, mode=0o644):
    fd, name = tempfile.mkstemp(prefix='.armada-component-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
            os.fchmod(f.fileno(), mode)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def section(source, key):
    pattern = r'^\[' + re.escape(key) + r'\][^\n]*\n(?P<body>.*?)(?=^\[|\Z)'
    matches = list(re.finditer(pattern, source, re.M | re.S))
    if len(matches) > 1:
        raise ValueError('注册表含重复节，拒绝自动修改')
    return matches[0] if matches else None


def registry_value(source, key, name):
    match = section(source, key)
    prefix = json.dumps(name, ensure_ascii=False) + '='
    values = [line for line in match.group('body').splitlines() if line.startswith(prefix)] if match else []
    if len(values) > 1:
        raise ValueError('注册表含重复键，拒绝自动修改')
    return values[0] if values else None


def registry_set(source, key, name, line):
    match = section(source, key)
    if not match:
        return source if line is None else source.rstrip('\n') + '\n\n[' + key + ']\n' + line + '\n'
    prefix = json.dumps(name, ensure_ascii=False) + '='
    body = [value for value in match.group('body').splitlines(keepends=True) if not value.startswith(prefix)]
    if line is not None:
        body.insert(0, line + '\n')
    return source[:match.start('body')] + ''.join(body) + source[match.end('body'):]


def running_prefix(prefix, ident, proc=Path('/proc')):
    """Read only. Never stops a game, wineserver or system service."""
    for folder in proc.glob('[0-9]*'):
        try:
            if folder.stat().st_uid != os.geteuid():
                continue
            name = text(folder / 'comm', 256).strip().lower()
            try:
                environment = read_bytes(folder / 'environ', 256 * 1024)
            except (OSError, ValueError):
                if name.startswith(('wine', 'wineserver')):
                    return True  # Wine process cannot be inspected: fail closed.
                continue
            values = dict(item.split(b'=', 1) for item in environment.split(b'\0') if b'=' in item)
            if any(values.get(key, b'').decode(errors='replace') == ident for key in (b'SteamAppId', b'SteamGameId', b'STEAM_COMPAT_APP_ID')):
                return True
            for key in (b'WINEPREFIX', b'STEAM_COMPAT_DATA_PATH'):
                value = values.get(key, b'').decode(errors='replace')
                if value and Path(value).resolve() in (prefix, prefix.parent):
                    return True
        except (OSError, ValueError):
            continue
    return False


def cancelled_check(cancelled):
    if cancelled():
        raise RuntimeError('组件任务已取消；已开始的修改将回滚')


class PrefixComponents:
    def __init__(self, steam, cache=None):
        self.steam = steam
        self.cache = Path(cache) if cache else Path.home() / '.cache/armada-compat-components'

    def locate(self, ident):
        ident = appid(ident)
        game = next((g for g in self.steam.games() if g['appid'] == ident), {'appid': ident, 'name': 'App ' + ident})
        candidates = [library / 'compatdata' / ident / 'pfx' for library in self.steam.libraries()]
        prefixes = [p for p in candidates if p.exists() or p.is_symlink()]
        if len(prefixes) > 1:
            raise ValueError('发现多个同 AppID 前缀，请先整理游戏库；不会猜测安装目标')
        prefix = prefixes[0] if prefixes else candidates[0]
        # Reject links anywhere below the discovered Steam library.
        library = next(p for p in self.steam.libraries() if prefix == p / 'compatdata' / ident / 'pfx')
        checked_path(library, 'compatdata/' + ident + '/pfx', directory=True)
        return game, prefix

    def validate(self, prefix):
        if prefix.is_symlink() or not prefix.is_dir():
            raise ValueError('尚无 Proton 前缀。请先用所选 Proton 启动一次 Windows 游戏，再退出游戏')
        if prefix.stat().st_uid != os.geteuid() or os.geteuid() == 0:
            raise ValueError('必须以非 root 的前缀属主执行组件操作')
        for name in ('system.reg', 'user.reg'):
            source = read_bytes(checked_path(prefix, name), 16 * 1024**2).decode('utf-8')
            if not source.startswith('WINE REGISTRY Version 2'):
                raise ValueError('Wine 注册表不完整，拒绝写入')
        source = text(prefix / 'system.reg', 16 * 1024**2)
        arch = re.search(r'^#arch=(win32|win64)$', source, re.M)
        if not arch:
            raise ValueError('无法确认前缀位数，拒绝猜测 DLL 目录')
        for directory in ('system32', 'syswow64') if arch[1] == 'win64' else ('system32',):
            target = checked_path(prefix, 'drive_c/windows/' + directory, directory=True)
            if not target.is_dir():
                raise ValueError('Wine 系统目录不完整，请先正常启动并退出 Windows 游戏')
        return arch[1]

    def state_dir(self, prefix, component=None, create=False):
        relative = '.armada-compat-components' + ('/' + component if component else '')
        path = checked_path(prefix, relative, directory=True)
        if create:
            path.mkdir(parents=True, exist_ok=True, mode=0o700)
        return path

    def receipt(self, prefix, component):
        file = self.state_dir(prefix, component) / 'receipt.json'
        if not file.exists() and not file.is_symlink():
            return None
        value = read_state(file, 2 * 1024**2)
        if value.get('component') != component or value.get('prefix_identity') != [prefix.stat().st_dev, prefix.stat().st_ino]:
            raise ValueError('组件台账与当前前缀不匹配，已拒绝恢复')
        if value.get('revision') != 1 or not isinstance(value.get('files'), list) or not isinstance(value.get('registry'), list):
            raise ValueError('组件台账格式不受支持')
        allowed = self.expected_paths(COMPONENTS[component], value.get('arch'))
        if {f.get('path') for f in value['files']} != set(allowed):
            raise ValueError('组件台账含非白名单文件或缺少文件')
        expected_registry = {(r['hive'], r['key'], r['name'], r['after']) for r in self.registry_plan(COMPONENTS[component], value['arch'])}
        actual_registry = {(r.get('hive'), r.get('key'), r.get('name'), r.get('after')) for r in value['registry']}
        if actual_registry != expected_registry:
            raise ValueError('组件台账含非白名单注册表键')
        for index, f in enumerate(value['files']):
            if f.get('backup') != str(index):
                raise ValueError('组件备份路径不受支持')
        return value

    @staticmethod
    def expected_paths(spec, arch):
        if arch not in ('win32', 'win64'):
            raise ValueError('前缀位数不受支持')
        if spec.get('font'):
            return {'drive_c/windows/Fonts/' + spec['font']: ('font', spec['font'])}
        result = {}
        for machine in ('win32', 'win64') if arch == 'win64' else ('win32',):
            folder = 'system32' if arch == 'win32' or machine == 'win64' else 'syswow64'
            for dll in spec['dlls'] + (spec.get('extra64', ()) if machine == 'win64' else ()):
                result['drive_c/windows/' + folder + '/' + dll + '.dll'] = (machine, dll + '.dll')
        return result

    @staticmethod
    def registry_plan(spec, arch):
        if spec.get('font'):
            return [dict(hive='system.reg', key=key, name=name + ' (TrueType)',
                         after=json.dumps(name + ' (TrueType)') + '=' + json.dumps(spec['font']))
                    for key in FONT_KEYS for name in FONT_NAMES]
        return [dict(hive='user.reg', key=OVERRIDES, name=name,
                     after=json.dumps(name) + '="native,builtin"')
                for name in spec['dlls'] + (spec.get('extra64', ()) if arch == 'win64' else ())]

    def snapshot(self, ident):
        game, prefix = self.locate(ident)
        result = dict(game=game, prefix=str(prefix), ready=False, reason='', arch='', components=public_catalog())
        try:
            result['arch'] = self.validate(prefix)
            if running_prefix(prefix, appid(ident)):
                raise ValueError('目标游戏或 Wine 进程仍在运行，请退出后刷新；插件不会停止进程')
            result['ready'] = True
        except FileNotFoundError:
            result['reason'] = '前缀尚未初始化：请先用所选 Proton 正常启动一次 Windows 游戏，退出游戏后再刷新'
        except (OSError, ValueError) as error:
            result['reason'] = '前缀未就绪：' + str(error)
        for item in result['components']:
            item.update(state='available', detail='尚未由本插件安装；此状态不代表 Proton 缺少该组件')
            if not result['ready']:
                continue
            try:
                receipt = self.receipt(prefix, item['id'])
                if receipt:
                    findings = self.findings(prefix, receipt)
                    item.update(state='installed' if receipt['status'] == 'installed' and not findings else 'changed',
                                detail='已安装且文件与注册表校验通过' if not findings and receipt['status'] == 'installed' else '需检查 / 恢复：' + '；'.join(findings[:2] or ['上次操作未完成']))
            except (OSError, ValueError, KeyError, TypeError) as error:
                item.update(state='changed', detail=str(error))
        return result

    def download(self, asset, progress, cancelled):
        filename, size, digest = ASSETS[asset]
        if not re.fullmatch('[0-9a-f]{64}', digest):
            raise ValueError('缺少可验证 SHA-256，拒绝安装')
        self.cache.mkdir(parents=True, exist_ok=True, mode=0o700)
        directory = checked_path(self.cache, 'assets', directory=True)
        directory.mkdir(exist_ok=True, mode=0o700)
        target = checked_path(directory, digest + '.archive')
        if target.is_file() and not target.is_symlink() and target.stat().st_size == size and fingerprint(target).get('sha256') == digest:
            cancelled_check(cancelled)
            progress('cached', size, size, '已校验本机缓存')
            return target
        url = BASE_URL + filename
        routes = [{'id': 'github', 'name': 'GitHub 直连', 'prefix': ''}, *MIRRORS]
        progress('measuring', 0, 0)
        probe = Tools(self.steam, self.cache)
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(routes)) as pool:
            results = list(pool.map(lambda route: probe._probe_route(url, route), routes))
        rates = {r['id']: r['bytes_per_second'] if r['ok'] else -1 for r in results}
        routes.sort(key=lambda route: -rates[route['id']])
        errors = []
        for route in routes:
            cancelled_check(cancelled)
            fd, temporary = tempfile.mkstemp(prefix='.download-', dir=directory)
            try:
                hasher = hashlib.sha256()
                done = 0
                started = time.monotonic()
                last = 0
                request = urllib.request.Request(route.get('prefix', '') + url, headers={'User-Agent': 'Armada-Compat/dev'})
                with os.fdopen(fd, 'wb') as out:
                    fd = -1
                    with urllib.request.urlopen(request, timeout=8, context=tls_context()) as response:
                        if not response.url.startswith('https://'):
                            raise ValueError('拒绝降级到 HTTP')
                        while True:
                            cancelled_check(cancelled)
                            if time.monotonic() - started > 600:
                                raise TimeoutError('组件下载超过十分钟')
                            block = response.read1(128 * 1024)
                            if not block:
                                break
                            done += len(block)
                            if done > size:
                                raise ValueError('组件下载超过固定大小')
                            hasher.update(block)
                            out.write(block)
                            if time.monotonic() - last > 0.25:
                                progress('downloading', done, size, route['name'])
                                last = time.monotonic()
                    out.flush()
                    os.fsync(out.fileno())
                if done != size or hasher.hexdigest() != digest:
                    raise ValueError('下载大小 / SHA-256 不匹配，未写入游戏前缀')
                os.replace(temporary, target)
                progress('downloaded', size, size, route['name'])
                return target
            except (OSError, ValueError) as error:
                errors.append(route['name'] + ': ' + str(error)[:160])
            finally:
                if fd >= 0:
                    os.close(fd)
                Path(temporary).unlink(missing_ok=True)
        raise RuntimeError('所有组件下载地址失败：' + '；'.join(errors))

    def payload(self, archive, spec, arch, cancelled):
        expected = self.expected_paths(spec, arch)
        wanted = {value: key for key, value in expected.items()}
        found = {}
        total = 0
        def select(name, size, stream):
            nonlocal total
            cancelled_check(cancelled)
            parts = PurePosixPath(name).parts
            if name.startswith('/') or any(p == '..' for p in parts) or '\\' in name or len(parts) > 12:
                raise ValueError('组件归档包含不安全路径')
            total += size
            if size > MAX_FILE or total > 512 * 1024**2:
                raise ValueError('组件解包超出限额')
            key = ('font', parts[-1]) if spec.get('font') else ((parts[-2], parts[-1].lower()) if len(parts) >= 2 else None)
            if key not in wanted:
                return
            destination = wanted[key]
            if destination in found:
                raise ValueError('组件归档存在重复文件')
            data = stream.read(MAX_FILE + 1)
            if len(data) != size:
                raise ValueError('组件文件长度不正确')
            if spec.get('font'):
                if data[:4] != b'ttcf':
                    raise ValueError('字体文件格式不正确')
            else:
                if len(data) < 64 or data[:2] != b'MZ':
                    raise ValueError('运行库不是有效 PE 文件')
                offset = struct.unpack_from('<I', data, 60)[0]
                if offset + 6 > len(data) or data[offset:offset+4] != b'PE\0\0':
                    raise ValueError('运行库 PE 头不完整')
                machine = struct.unpack_from('<H', data, offset + 4)[0]
                if machine != (0x14c if key[0] == 'win32' else 0x8664):
                    raise ValueError('运行库架构与目录不一致')
            found[destination] = data
        if spec.get('font'):
            with zipfile.ZipFile(archive) as z:
                members = z.infolist()
                if len(members) > 2048:
                    raise ValueError('组件归档文件过多')
                for member in members:
                    if member.is_dir():
                        continue
                    if stat.S_ISLNK(member.external_attr >> 16):
                        raise ValueError('组件归档含符号链接')
                    with z.open(member) as stream:
                        select(member.filename, member.file_size, stream)
        else:
            with tarfile.open(archive, 'r:xz') as z:
                for index, member in enumerate(z):
                    if index > 2048:
                        raise ValueError('组件归档文件过多')
                    if member.isdir():
                        continue
                    if not member.isfile():
                        raise ValueError('组件归档含链接或特殊文件')
                    with z.extractfile(member) as stream:
                        select(member.name, member.size, stream)
        if set(found) != set(expected):
            raise ValueError('组件缺少必需文件：' + '、'.join(sorted(set(expected) - set(found))[:4]))
        return found

    def findings(self, prefix, receipt):
        result = []
        for entry in receipt['files']:
            if fingerprint(checked_path(prefix, entry['path'])) != entry['after']:
                result.append('文件已变化：' + entry['path'].split('/')[-1])
        sources = {h: read_bytes(checked_path(prefix, h), 16 * 1024**2).decode('utf-8') for h in {r['hive'] for r in receipt['registry']}}
        for entry in receipt['registry']:
            if registry_value(sources[entry['hive']], entry['key'], entry['name']) != entry['after']:
                result.append('注册表已变化：' + entry['name'])
        return result

    def restore(self, prefix, component, receipt):
        """Preflight every conflict and backup before changing even one value."""
        directory = self.state_dir(prefix, component)
        sources = {h: read_bytes(checked_path(prefix, h), 16 * 1024**2).decode('utf-8') for h in {r['hive'] for r in receipt['registry']}}
        for entry in receipt['files']:
            current = fingerprint(checked_path(prefix, entry['path']))
            if current not in (entry['before'], entry['after']):
                raise ValueError('其他程序已修改 ' + entry['path'] + '；为保护后续改动，已拒绝撤销')
            if entry['before']['kind'] == 'file':
                backup = checked_path(directory, entry['backup'])
                if fingerprint(backup) != entry['before']:
                    raise ValueError('原文件备份损坏，已拒绝撤销')
        for entry in receipt['registry']:
            current = registry_value(sources[entry['hive']], entry['key'], entry['name'])
            if current not in (entry['before'], entry['after']):
                raise ValueError('其他程序已修改注册表 ' + entry['name'] + '；已拒绝撤销')
            sources[entry['hive']] = registry_set(sources[entry['hive']], entry['key'], entry['name'], entry['before'])
        # Retain the journal until every restoration has succeeded; retry is idempotent.
        for entry in receipt['files']:
            path = checked_path(prefix, entry['path'])
            if fingerprint(path) == entry['before']:
                continue
            before = entry['before']
            if before['kind'] == 'file':
                put(path, read_bytes(checked_path(directory, entry['backup'])), entry['mode'])
            elif before['kind'] == 'link':
                temporary = path.with_name('.armada-restore-' + path.name)
                if temporary.exists() or temporary.is_symlink():
                    raise ValueError('恢复临时路径已存在')
                os.symlink(before['target'], temporary)
                os.replace(temporary, path)
            elif before['kind'] == 'absent':
                path.unlink(missing_ok=True)
            else:
                raise ValueError('原文件类型不受支持')
        for hive, source in sources.items():
            target = checked_path(prefix, hive)
            put(target, source.encode('utf-8'), stat.S_IMODE(target.stat().st_mode))
        shutil.rmtree(directory)

    def perform(self, action, ident, component, progress=lambda *a: None, cancelled=lambda: False):
        if action not in ('install', 'remove', 'verify') or component not in COMPONENTS:
            raise ValueError('未知组件或操作')
        ident = appid(ident)
        _, prefix = self.locate(ident)
        arch = self.validate(prefix)
        if running_prefix(prefix, ident):
            raise ValueError('请先退出目标游戏 / Wine 进程，再安装、检查或撤销组件')
        directory = self.state_dir(prefix, create=True)
        lock_path = checked_path(directory, '.lock')
        fd = os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise ValueError('此游戏已有组件任务正在运行') from error
            receipt = self.receipt(prefix, component)
            if action == 'verify':
                if not receipt:
                    raise ValueError('没有本插件的安装台账，无法证明组件完整')
                findings = self.findings(prefix, receipt)
                if receipt['status'] != 'installed':
                    findings.append('上次操作未完成，请撤销后重新安装')
                if findings:
                    raise ValueError('校验未通过：' + '；'.join(findings[:8]))
                return dict(component=component, hashes_checked=len(receipt['files']), note='组件文件和注册表均通过校验；这不代表游戏兼容性已验证。')
            if action == 'remove':
                if not receipt:
                    raise ValueError('此组件未由本插件安装，不会卸载 Proton 自带或其他工具安装的组件')
                progress('restoring', 0, 0)
                self.restore(prefix, component, receipt)
                return dict(component=component, note='已撤销本插件的组件安装，恢复原 DLL 和对应注册表值；其他组件与存档保留。')
            if receipt:
                raise ValueError('此组件已有安装 / 恢复台账，请先检查或撤销，避免覆盖原备份')
            spec = COMPONENTS[component]
            archive = self.download(spec['asset'], progress, cancelled)
            progress('extracting', 0, 0)
            payload = self.payload(archive, spec, arch, cancelled)
            cancelled_check(cancelled)
            if self.validate(prefix) != arch or running_prefix(prefix, ident):
                raise ValueError('前缀或运行状态已变化，未写入组件')
            size = sum(len(v) for v in payload.values())
            if shutil.disk_usage(prefix).free < size * 2 + 32 * 1024**2:
                raise ValueError('剩余空间不足，需为原文件备份和组件保留空间')
            backup = self.state_dir(prefix, component, create=True)
            record = dict(component=component, revision=1, arch=arch, status='installing',
                          prefix_identity=[prefix.stat().st_dev, prefix.stat().st_ino],
                          asset_sha256=ASSETS[spec['asset']][2], installed_at=int(time.time()), files=[], registry=[])
            try:
                for index, (relative, data) in enumerate(sorted(payload.items())):
                    path = checked_path(prefix, relative)
                    if not path.parent.exists():
                        checked_path(prefix, str(path.parent.relative_to(prefix)), directory=True).mkdir(parents=True, exist_ok=True)
                    before = fingerprint(path)
                    mode = stat.S_IMODE(path.lstat().st_mode) & 0o777 if before['kind'] == 'file' else 0o644
                    if before['kind'] == 'file':
                        put(backup / str(index), read_bytes(path), mode)
                    record['files'].append(dict(path=relative, backup=str(index), before=before, mode=mode,
                                                after={'kind': 'file', 'sha256': hashlib.sha256(data).hexdigest()}))
                sources = {h: read_bytes(checked_path(prefix, h), 16 * 1024**2).decode('utf-8') for h in {r['hive'] for r in self.registry_plan(spec, arch)}}
                for entry in self.registry_plan(spec, arch):
                    entry['before'] = registry_value(sources[entry['hive']], entry['key'], entry['name'])
                    record['registry'].append(entry)
                    sources[entry['hive']] = registry_set(sources[entry['hive']], entry['key'], entry['name'], entry['after'])
                atomic_json(backup / 'receipt.json', record)
            except BaseException:
                shutil.rmtree(backup)
                raise
            try:
                progress('applying', 0, 0)
                for entry in record['files']:
                    cancelled_check(cancelled)
                    path = checked_path(prefix, entry['path'])
                    if fingerprint(path) != entry['before']:
                        raise ValueError('原文件在安装期间被修改')
                    put(path, payload[entry['path']])
                cancelled_check(cancelled)
                if running_prefix(prefix, ident):
                    raise ValueError('游戏在安装期间启动，正在回滚')
                for hive in sources:
                    path = checked_path(prefix, hive)
                    # Merge into the latest hive so unrelated late edits survive.
                    source = read_bytes(path, 16 * 1024**2).decode('utf-8')
                    for entry in (r for r in record['registry'] if r['hive'] == hive):
                        if registry_value(source, entry['key'], entry['name']) != entry['before']:
                            raise ValueError('注册表在安装期间被修改')
                        source = registry_set(source, entry['key'], entry['name'], entry['after'])
                    put(path, source.encode('utf-8'), stat.S_IMODE(path.stat().st_mode))
                progress('checking', 0, 0)
                problems = self.findings(prefix, record)
                if problems:
                    raise ValueError('安装后校验失败：' + '；'.join(problems[:4]))
                record['status'] = 'installed'
                atomic_json(backup / 'receipt.json', record)
            except BaseException as original:
                try:
                    self.restore(prefix, component, record)
                except Exception as recovery:
                    raise RuntimeError(str(original) + '；恢复未完成，备份已保留，请检查后撤销：' + str(recovery)) from original
                raise
            return dict(component=component, files=len(payload), bytes=size, hashes_checked=len(payload),
                        note='组件已安装并校验；仅当前 AppID 生效，可在本页撤销。请实际启动游戏确认效果。')
        finally:
            os.close(fd)


class Components:
    """Decky facade. Root performs discovery only; Python drops uid before writes."""
    def __init__(self, steam):
        self.steam = steam

    def invoke(self, action, ident, component='', progress=lambda *a: None, cancelled=lambda: False):
        ident = appid(ident)
        if action not in ('snapshot', 'install', 'remove', 'verify') or (action != 'snapshot' and component not in COMPONENTS):
            raise ValueError('未知组件或操作')
        if os.geteuid() != 0:
            worker = PrefixComponents(self.steam)
            return worker.snapshot(ident) if action == 'snapshot' else worker.perform(action, ident, component, progress, cancelled)
        _, prefix = PrefixComponents(self.steam).locate(ident)
        uid = prefix.stat().st_uid if prefix.exists() and not prefix.is_symlink() else self.steam.root.stat().st_uid
        if uid == 0:
            raise ValueError('Steam / 前缀属主为 root，请先修复权限；不会以 root 安装组件')
        user = pwd.getpwuid(uid)
        environment = dict(PATH='/usr/bin:/bin', HOME=user.pw_dir, USER=user.pw_name, LOGNAME=user.pw_name,
                           LANG='C.UTF-8', PYTHONPATH=str(Path(__file__).resolve().parents[1]))
        command = ['/usr/bin/python3', '-s', '-m', 'armada_compat.components', action, str(self.steam.root), ident, component]
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                   user=uid, group=user.pw_gid, extra_groups=os.getgrouplist(user.pw_name, user.pw_gid),
                                   cwd=user.pw_dir, env=environment)
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ)
        result = None
        error = ''
        termination = None
        started = time.monotonic()
        try:
            while True:
                if (cancelled() or time.monotonic() - started > 2400) and termination is None:
                    process.terminate()
                    termination = time.monotonic()
                if termination is not None and time.monotonic() - termination > 20 and process.poll() is None:
                    process.kill()  # A persistent journal supports recovery after interruption.
                events = selector.select(0.2)
                if events:
                    line = process.stdout.readline(1024 * 1024)
                    if not line:
                        break
                    event = json.loads(line)
                    if event.get('type') == 'progress':
                        progress(event['phase'], event['done'], event['total'], event.get('route', ''))
                    elif event.get('type') == 'result':
                        result = event['data']
                    elif event.get('type') == 'error':
                        error = event['error']
                elif process.poll() is not None:
                    # Continue draining stdout until its EOF, including the final result.
                    continue
            process.wait(timeout=5)
            detail = process.stderr.read(4096)
            if process.returncode != 0 or result is None or error:
                raise RuntimeError(error or ('组件属主工作进程未完成：' + detail[:500]))
            return result
        finally:
            selector.close()
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
            process.stdout.close()
            process.stderr.close()


def worker_main():
    def emit(value):
        print(json.dumps(value, ensure_ascii=False), flush=True)
    def interrupted(*_):
        raise RuntimeError('组件任务已取消，正在恢复原文件')
    signal.signal(signal.SIGTERM, interrupted)
    try:
        if os.geteuid() == 0 or len(sys.argv) != 5:
            raise ValueError('组件工作进程必须以非 root 用户运行')
        action, root, ident, component = sys.argv[1:]
        worker = PrefixComponents(Steam(root))
        progress = lambda phase, done, total, route='': emit(dict(type='progress', phase=phase, done=done, total=total, route=route))
        result = worker.snapshot(ident) if action == 'snapshot' else worker.perform(action, ident, component, progress)
        emit(dict(type='result', data=result))
    except BaseException as error:
        emit(dict(type='error', error=str(error)))
        raise SystemExit(1)


if __name__ == '__main__':
    worker_main()