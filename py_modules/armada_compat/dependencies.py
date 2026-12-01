"""Read-only, bounded dependency evidence; declarations never prove a missing runtime."""
import os
import re
import time
from collections import deque
from pathlib import Path
from .common import find_key, text, vdf
from .component_catalog import COMPONENTS

MAX_ENTRIES = 2500
MAX_DEPTH = 4
MAX_SECONDS = 1.0
MAX_SCRIPT_BYTES = 256 * 1024
MAX_SCRIPTS = 16
MAX_FINDINGS = 64
DEPOTS = {
    '228981': 'vc2005', '228982': 'vc2008',
    '228983': 'vcrun2010', '228984': 'vcrun2012', '228985': 'vcrun2013',
    **{str(n): 'vcrun2022' for n in range(228986, 228990)},
    '228990': 'directx', '229020': 'openal',
}
UNSUPPORTED = {
    'vc2005': 'VC++ 2005', 'vc2008': 'VC++ 2008',
    'vc-unknown': 'VC++（安装包年份不明）',
    'vc-extra': 'VC++ ATL / MFC / OpenMP（不在精简包中）',
    'ucrt': 'UCRT（Proton 自带，内置 VC++ 包不替换）',
    'directx': 'DirectX 安装包（需确认具体库）',
    'dotnet': '.NET（需确认游戏要求的版本）', 'physx': 'PhysX',
    'openal': 'OpenAL', 'd3dx11': 'D3DX11', 'xact': 'XACT / XAudio',
}
DLLS = {dll.lower() + '.dll': key for key, spec in COMPONENTS.items()
        for dll in (*spec['dlls'], *spec.get('extra64', ()))}
DLL_PATTERN = re.compile(r'(?<![a-z0-9_])([a-z0-9_-]+\.dll)(?![a-z0-9_.])', re.I)
ERROR_PATTERN = re.compile(
    r'not[ -]found|failed to (?:load|open)|cannot (?:load|find)|could not (?:load|find)|'
    r'c0000135|status_dll_not_found', re.I)
REDIST_DIR = re.compile(r'^(?:_?commonredist|_?redist(?:ributables)?|__?installer|'
                        r'vcredist|vc_redist|directx|direct_x|physx|openal|dotnet(?:fx)?|support)$', re.I)
SKIP_DIR = re.compile(r'^(?:dxvk|vkd3d|d3d12.*|.*agility.*|battleye|easyanticheat|anticheat|managed)$', re.I)
SOURCE_LABELS = {
    'proton-log': 'Proton 日志报错', 'steam-depot': 'Steam 依赖清单',
    'installscript': '游戏安装脚本', 'bundled-installer': '随游戏附带的安装包',
    'shipped-dll': '游戏目录已有 DLL',
}
CONFIDENCE = {
    'proton-log': '日志报错线索，尚需核实；历史日志不代表当前仍然缺失。',
    'steam-depot': 'Steam 清单声明依赖，不代表前缀缺失；优先让 Steam 安装。',
    'installscript': '安装脚本声明依赖，不代表尚未安装；不会执行此脚本。',
    'bundled-installer': '随游戏附带安装包，不代表前缀缺失；不会执行此安装包。',
    'shipped-dll': '游戏目录已经带有此 DLL，不代表缺失或需要覆盖。',
}


def dll_component(name):
    name = name.lower()
    if name in DLLS:
        return DLLS[name]
    for pattern, key in [
        (r'(?:ucrtbase|api-ms-win-crt-[a-z0-9-]+)\.dll', 'ucrt'),
        (r'(?:mfc(?:100|110|120)u?|mfcm(?:100|110|120)u?|atl(?:100|110|120)|vcomp(?:100|110|120))\.dll', 'vc-extra'),
        (r'(?:msvcr|msvcp)(?:80|90)\.dll', 'vc2008' if '90' in name else 'vc2005'),
        (r'mscoree\.dll', 'dotnet'), (r'physxloader(?:64)?\.dll', 'physx'),
        (r'(?:openal32|wrap_oal)\.dll', 'openal'),
        (r'd3dx11_[0-9]+\.dll', 'd3dx11'),
        (r'(?:xactengine[0-9_]+|xaudio2_[0-9]+|x3daudio1_[0-9]+)\.dll', 'xact'),
    ]:
        if re.fullmatch(pattern, name):
            return key
    return ''


def installer_components(value):
    path = value.replace('\\', '/').lower()
    name = path.rsplit('/', 1)[-1]
    if not re.search(r'\.(?:exe|msi|cab)(?:["\s]|$)', name):
        return []
    if re.search(r'(?:vcredist|vc_redist)', path):
        years = re.findall(r'(?<![0-9])(?:2005|2008|2010|2012|2013|2015|2017|2019|2022)(?![0-9])', path)
        if not years:
            return ['vc-unknown']
        return list(dict.fromkeys('vc'+year if year in ('2005', '2008') else
                    'vcrun'+year if year in ('2010', '2012', '2013') else 'vcrun2022' for year in years))
    if re.search(r'(?:dxsetup|dxwebsetup)', name) or ('directx' in path and name.endswith('.exe')):
        return ['directx']
    if 'physx' in path:
        return ['physx']
    if 'openal' in path or name.startswith('oalinst'):
        return ['openal']
    if any(part in path for part in ('dotnet', 'ndp4', 'dotnetfx', 'windowsdesktop-runtime')):
        return ['dotnet']
    return []


def script_processes(source):
    """Keep duplicate Run Process blocks and ignore commands, registry and comments."""
    pattern = r'"((?:\\.|[^"\\])*)"|(?P<brace>[{}])|(?P<comment>//[^\n]*)|(?P<bare>[^\s"{}]+)'
    tokens = []
    for match in re.finditer(pattern, source):
        if match.group('comment') is not None:
            continue
        tokens.append(re.sub(r'\\([\\"])', r'\1', match.group(1))
                      if match.group(1) is not None else match.group('brace') or match.group('bare'))
    index = 0

    def parse(depth=0):
        nonlocal index
        if depth > 24:
            raise ValueError('安装脚本嵌套过深')
        pairs = []
        while index < len(tokens):
            key = tokens[index]
            index += 1
            if key == '}':
                if depth == 0:
                    raise ValueError('安装脚本括号不匹配')
                return pairs
            if key == '{' or index >= len(tokens):
                raise ValueError('安装脚本格式无效')
            value = tokens[index]
            index += 1
            if value == '}':
                raise ValueError('安装脚本缺少值')
            pairs.append((key.lower(), parse(depth + 1) if value == '{' else value))
        if depth:
            raise ValueError('安装脚本尚未结束')
        return pairs

    tree = parse()

    def collect(nodes, run=False):
        for key, value in nodes:
            if isinstance(value, list):
                yield from collect(value, run or key == 'run process')
            elif run and re.fullmatch(r'process\s+[0-9]+', key):
                yield value
    return list(collect(tree))


def inspect_dependencies(game, log_paths):
    started = time.monotonic()
    findings, seen, warnings, scripts = [], set(), [], []
    scan = {'entries': 0, 'truncated': False, 'warnings': warnings, 'scripts': scripts,
            'max_entries': MAX_ENTRIES, 'max_depth': MAX_DEPTH, 'max_seconds': MAX_SECONDS}

    def warn(message):
        if message not in warnings:
            warnings.append(message)

    def add(key, origin, path, evidence, line=None):
        identity = (key, origin)
        if identity in seen:
            return
        if len(findings) >= MAX_FINDINGS:
            scan['truncated'] = True
            return
        seen.add(identity)
        item = {'component': COMPONENTS[key]['name'] if key in COMPONENTS else UNSUPPORTED[key],
                'component_id': key if key in COMPONENTS else '',
                'verb': key if key in COMPONENTS else '', 'source': origin,
                'source_label': SOURCE_LABELS[origin], 'source_path': str(path),
                'evidence': evidence[:400], 'confidence': CONFIDENCE[origin],
                'confidence_level': 'high' if origin in ('steam-depot','installscript') else 'medium' if origin=='proton-log' else 'low'}
        if line is not None:
            item['line'] = line
        findings.append(item)

    for log in log_paths[:2]:
        for line in text(log, 768 * 1024, tail=True).splitlines():
            if ERROR_PATTERN.search(line):
                target = re.sub(r'\((?:which is )?needed by.*?\)', '', line, flags=re.I)
                for match in DLL_PATTERN.finditer(target):
                    key = dll_component(match.group(1))
                    if key:
                        # Tail reads cannot supply absolute source line numbers.
                        add(key, 'proton-log', log, line)
                if re.search(r'\.NET Framework', line, re.I):
                    add('dotnet', 'proton-log', log, line)

    library = Path(game['library']) if game.get('library') else None
    if library and not game.get('non_steam'):
        manifest = library / ('appmanifest_' + game['appid'] + '.acf')
        try:
            obj = vdf(text(manifest, MAX_SCRIPT_BYTES))
            state = find_key(obj, 'AppState')
            if isinstance(state, dict) and str(find_key(state, 'appid')) == game['appid']:
                shared = find_key(state, 'SharedDepots')
                if isinstance(shared, dict):
                    for depot in shared:
                        if depot in DEPOTS:
                            add(DEPOTS[depot], 'steam-depot', manifest, 'SharedDepots: ' + depot)
        except (ValueError, RecursionError):
            warn('Steam 依赖清单无法解析，已跳过。')

    install = game.get('install_dir', '')
    if not library or not install:
        return findings, scan
    common = library / 'common'
    folder = Path(install)
    try:
        parts = folder.relative_to(common).parts
        if not parts or any(part in ('.', '..') for part in parts) or common.is_symlink():
            raise ValueError('安装目录不明确')
        cursor = common
        for part in parts:
            cursor = cursor / part
            if cursor.is_symlink():
                raise ValueError('安装目录包含符号链接')
        if not folder.is_dir():
            return findings, scan
    except (ValueError, OSError):
        warn('安装目录越界或包含符号链接，已跳过目录扫描。')
        return findings, scan

    pending = deque([(folder, 0, False)])
    while pending:
        directory, depth, redist = pending.popleft()
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    if scan['entries'] >= MAX_ENTRIES or time.monotonic() - started >= MAX_SECONDS:
                        scan['truncated'] = True
                        pending.clear()
                        break
                    scan['entries'] += 1
                    if entry.is_symlink():
                        continue
                    path = Path(entry.path)
                    name = entry.name.lower()
                    if entry.is_dir(follow_symlinks=False):
                        inside = redist or bool(REDIST_DIR.fullmatch(name))
                        if not SKIP_DIR.fullmatch(name) and depth < MAX_DEPTH and (inside or depth < 2):
                            pending.append((path, depth + 1, inside))
                        continue
                    if not entry.is_file(follow_symlinks=False):
                        continue
                    relative = str(path.relative_to(folder))
                    if name.startswith('installscript') and name.endswith('.vdf'):
                        if len(scripts) >= MAX_SCRIPTS or entry.stat(follow_symlinks=False).st_size > MAX_SCRIPT_BYTES:
                            scan['truncated'] = True
                            warn('部分安装脚本超过读取数量或大小限制，已跳过。')
                            continue
                        scripts.append(str(path))
                        try:
                            for process in script_processes(text(path, MAX_SCRIPT_BYTES)):
                                for key in installer_components(process):
                                    add(key, 'installscript', path, process)
                        except (ValueError, RecursionError):
                            warn('安装脚本格式无效，已跳过：' + relative)
                    if name.endswith('.dll'):
                        key = dll_component(name)
                        if key:
                            add(key, 'shipped-dll', path, relative)
                    elif name.endswith(('.exe', '.msi', '.cab')):
                        for key in installer_components(relative):
                            add(key, 'bundled-installer', path, relative)
        except OSError:
            warn('部分游戏目录无法读取，扫描结果可能不完整。')
    if scan['truncated']:
        warn('扫描达到数量、大小或时间上限；未列出不代表没有其他依赖。')
    return findings, scan
