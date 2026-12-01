"""Per-game Armada overrides, with field-level backups shared across reloads."""
import copy
import hashlib
import json
import os
import stat
import tempfile
import threading
from pathlib import Path
from .common import appid, atomic_json, state_json, read_state, read_object as strict_object, file_lock

PROFILE_KEYS = {'box64Profile': 'box64', 'fexProfile': 'fex'}
ENV_KEYS = {'PROTON_USE_WINED3D', 'PROTON_USE_WOW64', 'MESA_LOADER_DRIVER_OVERRIDE'}
LIMIT = 256 * 1024
LOCK = threading.RLock()


def read_object(path):
    return strict_object(path, LIMIT)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def load_tweaks(defaults_path='/usr/share/armada/game-tweaks.json', overrides_path='/etc/armada/game-tweaks.json'):
    result = copy.deepcopy(read_object(defaults_path))
    overrides = read_object(overrides_path)
    result.setdefault('global', {})
    result.setdefault('games', {})
    for obj in (result, overrides):
        for key in ('global', 'games'):
            if key in obj and not isinstance(obj[key], dict):
                raise ValueError('Armada 配置的 ' + key + ' 必须为对象')
    result['global'].update(overrides.get('global', {}))
    if 'games' in overrides:
        result['games'] = copy.deepcopy(overrides['games'])
    return result


def merged_settings(tweaks, ident):
    settings = copy.deepcopy(tweaks.get('global', {}))
    local = tweaks.get('games', {}).get(ident, {})
    if not isinstance(local, dict) or local.get('enabled') is False:
        return settings
    global_env = settings.get('env')
    settings.update(local)
    if isinstance(global_env, dict) and isinstance(local.get('env'), dict):
        settings['env'] = {key: value for key, value in {**global_env, **local['env']}.items() if value is not None}
    return settings


def slot(local, path):
    obj = local.get('env', {}) if path.startswith('env.') else local
    key = path.split('.', 1)[-1]
    return {'exists': key in obj, 'value': copy.deepcopy(obj.get(key))}


def assign(local, path, value):
    key = path.split('.', 1)[-1]
    if path.startswith('env.'):
        target = local.setdefault('env', {})
    else:
        target = local
    if value['exists']:
        target[key] = copy.deepcopy(value['value'])
    else:
        target.pop(key, None)
    if path.startswith('env.') and not local['env']:
        local.pop('env')


class Compatibility:
    def __init__(self, steam, data, overrides='/etc/armada/game-tweaks.json', defaults='/usr/share/armada/game-tweaks.json', contracts='/usr/share/armada', wrapper='/usr/libexec/armada/armada-game-launch'):
        self.steam = steam
        self.data = Path(data)
        self.overrides = Path(overrides)
        self.defaults = Path(defaults)
        self.contracts = Path(contracts)
        self.wrapper = Path(wrapper)
        self.backups = self.data / 'game-compatibility.json'

    def profiles(self, layer):
        raw = read_object(self.contracts / (layer + '-profiles.json')).get('profiles', {})
        return [{'id': key, 'label': {'default': '均衡', 'fast': '性能优先', 'compatible': '兼容优先'}.get(key, str(value.get('label', key)))}
                for key, value in raw.items() if isinstance(value, dict) and isinstance(value.get('config'), dict)]

    def local(self, tweaks, ident):
        local = tweaks.get('games', {}).get(ident, {})
        if not isinstance(local, dict) or ('env' in local and not isinstance(local['env'], dict)):
            raise ValueError('此游戏的配置结构无效')
        return local

    def snapshot(self, ident):
        ident = appid(ident)
        tweaks = load_tweaks(self.defaults, self.overrides)
        local = self.local(tweaks, ident)
        games = self.steam.games()
        game = next((game for game in games if game['appid'] == ident), {'appid': ident, 'name': 'App ' + ident})
        mapping = self.steam.mappings().get(ident, {})
        return {'game': game, 'global': tweaks['global'], 'local': local,
                'effective': merged_settings(tweaks, ident), 'steam_tool': mapping.get('name', ''),
                'has_override': bool(local), 'restore_available': ident in read_state(self.backups, LIMIT),
                'revision': digest(local), 'wrapper_available': self.wrapper.is_file(),
                'box64_profiles': self.profiles('box64'), 'fex_profiles': self.profiles('fex')}

    def changes(self, patch):
        if not isinstance(patch, dict) or set(patch) - {*PROFILE_KEYS, 'env', 'enabled'}:
            raise ValueError('不支持的游戏兼容设置')
        result = {}
        for key, value in patch.items():
            if key in PROFILE_KEYS:
                if value is not None and value not in [p['id'] for p in self.profiles(PROFILE_KEYS[key])]:
                    raise ValueError('未知的转译预设')
                result[key] = {'exists': value is not None, 'value': value}
            elif key == 'enabled':
                if not isinstance(value, bool):
                    raise ValueError('游戏配置开关必须为布尔值')
                result[key] = {'exists': True, 'value': value}
            else:
                if not isinstance(value, dict) or set(value) - ENV_KEYS:
                    raise ValueError('不支持的环境变量')
                allowed = {'PROTON_USE_WINED3D': {'0', '1'}, 'PROTON_USE_WOW64': {'0', '1'}, 'MESA_LOADER_DRIVER_OVERRIDE': {'', 'zink'}}
                for env, setting in value.items():
                    if setting is not None and setting not in allowed[env]:
                        raise ValueError('不支持的环境变量值')
                    result['env.' + env] = {'exists': setting is not None, 'value': setting}
        return result

    def steam_state(self, value):
        if not isinstance(value, dict) or set(value) != {'tool', 'launch_options'}:
            raise ValueError('Steam 设置备份不完整')
        if any(not isinstance(v, str) or len(v) > 16384 or '\x00' in v for v in value.values()):
            raise ValueError('Steam 设置备份无效')
        return value

    def write(self, overrides, original):
        if len(json.dumps(overrides, ensure_ascii=False, indent=2).encode()) + 1 > LIMIT:
            raise ValueError('Armada 配置超过大小限制')
        atomic_json(self.overrides, overrides, original=original, preserve=True)

    def apply(self, ident, patch, revision, steam_before, steam_after):
        ident = appid(ident)
        before_steam = self.steam_state(steam_before)
        after_steam = self.steam_state(steam_after)
        changes = self.changes(patch)
        with LOCK, file_lock(self.backups), file_lock(self.overrides):
            overrides = read_object(self.overrides)
            tweaks = load_tweaks(self.defaults, self.overrides)
            local = copy.deepcopy(self.local(tweaks, ident))
            if digest(local) != revision:
                raise ValueError('此游戏配置已被修改，请刷新当前配置后重试')
            backups = read_state(self.backups, LIMIT)
            previous_backups = copy.deepcopy(backups)
            record = backups.setdefault(ident, {'fields': {}, 'steam_fields': {}})
            native_fields = record.setdefault('steam_fields', {
                key: {'before': value, 'after': record.get('steam_after', {}).get(key, value)}
                for key, value in record.get('steam_before', {}).items()
                if value != record.get('steam_after', {}).get(key, value)
            })
            for key, value in after_steam.items():
                if value != before_steam[key]:
                    native_fields.setdefault(key, {'before': before_steam[key]})['after'] = value
            record.pop('steam_before', None)
            record.pop('steam_after', None)
            for path, value in changes.items():
                if slot(local, path) == value:
                    continue
                record['fields'].setdefault(path, {'before': slot(local, path)})['after'] = value
                assign(local, path, value)
            # Save original values before changing either Armada or Steam settings.
            state_json(self.backups, backups)
            output = copy.deepcopy(overrides)
            output.setdefault('games', copy.deepcopy(tweaks['games']))
            if local:
                output['games'][ident] = local
            else:
                output['games'].pop(ident, None)
            try:
                self.write(output, overrides)
            except Exception:
                # Keep the previous recovery record when a configuration write fails.
                if previous_backups:
                    state_json(self.backups, previous_backups)
                else:
                    self.backups.unlink(missing_ok=True)
                raise
            return self.snapshot(ident)

    def restore(self, ident, steam_current):
        ident = appid(ident)
        current_steam = self.steam_state(steam_current)
        with LOCK, file_lock(self.backups), file_lock(self.overrides):
            backups = read_state(self.backups, LIMIT)
            record = backups.get(ident)
            if not record:
                raise ValueError('没有本插件保存的原配置')
            overrides = read_object(self.overrides)
            tweaks = load_tweaks(self.defaults, self.overrides)
            local = copy.deepcopy(self.local(tweaks, ident))
            preserved = []
            for path, values in record['fields'].items():
                current = slot(local, path)
                if current == values['after']:
                    assign(local, path, values['before'])
                elif current != values['before']:
                    preserved.append(path)
            output = copy.deepcopy(overrides)
            output.setdefault('games', copy.deepcopy(tweaks['games']))
            if local:
                output['games'][ident] = local
            else:
                output['games'].pop(ident, None)
            self.write(output, overrides)
            target = dict(current_steam)
            native_fields = record.get('steam_fields', {
                key: {'before': value, 'after': record.get('steam_after', {}).get(key, value)}
                for key, value in record.get('steam_before', {}).items()
                if value != record.get('steam_after', {}).get(key, value)
            })
            for key, values in native_fields.items():
                if current_steam[key] == values['after']:
                    target[key] = values['before']
                elif current_steam[key] != values['before']:
                    preserved.append('steam.' + key)
            return {'state': self.snapshot(ident), 'steam': target, 'preserved': preserved, 'token': digest(record)}

    def finish_restore(self, ident, token):
        ident = appid(ident)
        with LOCK, file_lock(self.backups), file_lock(self.overrides):
            backups = read_state(self.backups, LIMIT)
            if ident in backups:
                if digest(backups[ident]) != token:
                    raise ValueError('恢复期间出现新配置，请刷新后重试')
                del backups[ident]
                state_json(self.backups, backups)
            return self.snapshot(ident)