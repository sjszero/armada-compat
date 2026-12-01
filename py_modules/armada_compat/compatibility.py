"""Read Armada settings and recover changes recorded by older plugin versions."""
import copy
import hashlib
import json
import threading
from pathlib import Path
from .common import appid, atomic_json, state_json, read_state, read_object as strict_object, file_lock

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


class CompatibilityRecovery:
    def __init__(self, steam, data, overrides='/etc/armada/game-tweaks.json', defaults='/usr/share/armada/game-tweaks.json'):
        self.steam = steam
        self.data = Path(data)
        self.overrides = Path(overrides)
        self.defaults = Path(defaults)
        self.backups = self.data / 'game-compatibility.json'

    def local(self, tweaks, ident):
        local = tweaks.get('games', {}).get(ident, {})
        if not isinstance(local, dict) or ('env' in local and not isinstance(local['env'], dict)):
            raise ValueError('此游戏的配置结构无效')
        return local

    def snapshot(self, ident):
        ident = appid(ident)
        game = next((game for game in self.steam.games() if game['appid'] == ident),
                    {'appid': ident, 'name': 'App ' + ident})
        return {'game': game, 'restore_available': ident in read_state(self.backups, LIMIT)}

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