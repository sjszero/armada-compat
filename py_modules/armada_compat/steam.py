"""Read-only per-game inspection. Never edits Steam or Freedom Control config."""
import os
import pwd
import re
import shutil
import struct
from datetime import datetime, timezone
from .dependencies import inspect_dependencies
from pathlib import Path
from .common import appid, find_key, read_json, read_vdf, text
from .compatibility import load_tweaks, merged_settings
from .native import NATIVE_HOME


def discover_root(home=None):
    home = Path(home) if home is not None else NATIVE_HOME
    # Matches armadaos-freedom's launch-steam and Freedom Control contracts.
    candidates = [home/'.local/share/Steam', home/'.steam/root', home/'.steam/steam']
    for candidate in candidates:
        if (candidate/'steamapps').is_dir():
            return candidate.resolve()
    raise RuntimeError('没有找到原生 ArmadaOS Steam 根目录；请先以 armada 用户启动 Steam')


class Steam:
    def __init__(self, root=None):
        self.root = Path(root) if root else discover_root()
        try:
            self.home = Path(pwd.getpwuid(self.root.stat().st_uid).pw_dir)
        except (KeyError, OSError):
            self.home = self.root.parent.parent.parent

    def libraries(self):
        paths = {self.root/'steamapps'}
        for f in [self.root/'steamapps/libraryfolders.vdf', self.root/'config/libraryfolders.vdf']:
            obj = read_vdf(f).get('libraryfolders', {})
            for value in obj.values():
                if isinstance(value, dict) and value.get('path'):
                    paths.add(Path(value['path'])/'steamapps')
        return sorted(paths)

    def games(self):
        games = {}
        for library in self.libraries():
            for f in sorted(library.glob('appmanifest_*.acf')):
                data = read_vdf(f).get('AppState', {})
                ident = data.get('appid', '')
                if not str(ident).isdigit():
                    continue
                games[str(ident)] = {'appid': str(ident), 'name': data.get('name', ident),
                    'library': str(library), 'install_dir': str(library/'common'/data.get('installdir',''))}
        for f in sorted((self.root/'userdata').glob('*/config/shortcuts.vdf')):
            try:
                obj, _ = binary_vdf(f.read_bytes())
                for shortcut in obj.get('shortcuts', {}).values():
                    if not isinstance(shortcut, dict):
                        continue
                    lower = {k.lower(): v for k,v in shortcut.items()}
                    ident = str(int(lower.get('appid', 0)) & 0xffffffff)
                    if ident != '0':
                        games[ident] = {'appid': ident, 'name': lower.get('appname', ident),
                                        'non_steam': True, 'library': str(self.root/'steamapps')}
            except (OSError, ValueError, struct.error, IndexError):
                continue
        return sorted(games.values(), key=lambda g: g['name'].casefold())

    def mappings(self):
        result = find_key(read_vdf(self.root/'config/config.vdf'), 'CompatToolMapping')
        return result if isinstance(result, dict) else {}

    def diagnostic(self, ident, minimal=False):
        ident = appid(ident)
        game = next((g for g in self.games() if g['appid'] == ident),
                    {'appid': ident, 'name': 'App '+ident, 'non_steam': True})
        prefixes = [p/'compatdata'/ident/'pfx' for p in self.libraries()]
        existing_prefixes = [p for p in prefixes if p.is_dir()]
        prefix = existing_prefixes[0] if len(existing_prefixes) == 1 else None
        mappings = self.mappings()
        mapping = mappings.get(ident, mappings.get('0', {}))
        if minimal:
            findings, scan = inspect_dependencies(game, [])
            return {'game':game,'steam_tool':mapping.get('name','') if isinstance(mapping,dict) else '',
                    'runtime_findings':findings,'runtime_scan':scan}
        settings = merged_settings(load_tweaks(), ident)
        runtimes = set()
        if prefix:
            for value in text(prefix/'winetricks.log', 128*1024).splitlines():
                value = value.strip()
                if value and not value.startswith('#'):
                    runtimes.add(value)
        log_paths = self.proton_logs(ident)
        findings, runtime_scan = inspect_dependencies(game, log_paths)
        launch_options = []
        for f in sorted((self.root/'userdata').glob('*/config/localconfig.vdf')):
            apps = find_key(read_vdf(f), 'apps')
            item = apps.get(ident, {}) if isinstance(apps, dict) else {}
            if isinstance(item, dict) and item.get('LaunchOptions'):
                launch_options.append({'account': f.parents[1].name, 'options': item['LaunchOptions']})
        installscript = Path(runtime_scan['scripts'][0]) if runtime_scan['scripts'] else None
        notes = []
        if len(existing_prefixes) > 1:
            notes.append('多个 Steam 库存在同一 AppID 的前缀，归属不明确；不自动选取，组件写入将被阻止。')
        elif not prefix:
            notes.append('没有找到 Proton 前缀：可能尚未首次启动、属于原生 Linux 游戏或使用自定义前缀。')
        if not log_paths:
            notes.append('没有找到 Proton 日志。Steam 启动选项可临时添加 PROTON_LOG=1 %command%，重现后恢复原选项。')
        if not findings:
            notes.append('现有资料未匹配已知依赖线索；这不能证明运行库齐全。')
        notes.append('普通 Steam 游戏优先完成 Steam Common Redistributables 安装；可在“组件”页按需安装固定清单的小组件并撤销。本插件不自动执行 winetricks。')
        return {'game': game, 'steam_tool': mapping.get('name','') if isinstance(mapping, dict) else '',
            'preset': settings, 'prefix': str(prefix) if prefix else '',
            'winetricks_records': sorted(runtimes), 'runtime_findings': findings,
            'runtime_scan': runtime_scan, 'diagnosed_at': datetime.now(timezone.utc).isoformat(),
            'prefix_candidates': [str(p) for p in existing_prefixes],
            'launch_options': launch_options, 'installscript': text(installscript, 64*1024) if installscript else '',
            'proton_logs': [str(p) for p in log_paths],
            'commands': [f'protontricks {ident} --gui'] if shutil.which('protontricks') else [],
            'helpers': {x: bool(shutil.which(x)) for x in ['protontricks','winetricks']}, 'notes': notes}

    def proton_logs(self, ident):
        ident = appid(ident)
        homes = {self.home, self.root.parent.parent.parent, NATIVE_HOME}
        found = [home/f'steam-{ident}.log' for home in homes]
        found += [self.root/f'steam-{ident}.log']
        return sorted({p for p in found if p.is_file() and not p.is_symlink()},
                      key=lambda p: p.stat().st_mtime, reverse=True)


def binary_vdf(data):
    if len(data) > 8*1024*1024:
        raise ValueError('shortcuts too large')
    offset = 0
    def string():
        nonlocal offset
        end = data.index(b'\0', offset)
        result = data[offset:end].decode('utf-8','replace')
        offset = end+1
        return result
    def parse(depth=0):
        nonlocal offset
        if depth>20:
            raise ValueError('binary VDF depth')
        result = {}
        while offset<len(data):
            kind=data[offset];offset+=1
            if kind==8:return result
            key=string()
            if kind==0:value=parse(depth+1)
            elif kind==1:value=string()
            elif kind==2:
                value=struct.unpack_from('<I',data,offset)[0];offset+=4
            else:raise ValueError('unsupported shortcut field')
            result[key]=value
        return result
    return parse(), offset
