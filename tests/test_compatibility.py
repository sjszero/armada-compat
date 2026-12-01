"""Recover persisted v0.0.1 records without a new configuration writer."""
import copy
from unittest.mock import patch
from test_core import Fixture
from armada_compat.common import atomic_json, state_json
from armada_compat.compatibility import CompatibilityRecovery, digest, merged_settings, read_object

BEFORE = {'tool': '', 'launch_options': 'PROTON_LOG=1 %command% --custom'}
AFTER = {'tool': 'test-proton', 'launch_options': 'PROTON_LOG=1 /usr/libexec/armada/armada-game-launch %command% --custom'}


class GameRecovery(Fixture):
    def setUp(self):
        super().setUp()
        self.defaults = self.root / 'defaults.json'
        self.overrides = self.root / 'overrides.json'
        atomic_json(self.defaults, {'global': {'fexProfile': 'default'}, 'games': {}})
        self.original = {'global': {'fexProfile': 'fast', 'env': {'WINENTSYNC': '1'}},
                         'games': {'42': {'custom': 'keep', 'env': {'OTHER': '1'}}, '43': {'fexProfile': 'default'}}, 'metadata': 'keep'}
        self.current = copy.deepcopy(self.original)
        self.current['games']['42'].update(fexProfile='compatible', box64Profile='fast')
        self.current['games']['42']['env'].update(PROTON_USE_WINED3D='1', PROTON_USE_WOW64='1')
        atomic_json(self.overrides, self.current)
        self.compat = CompatibilityRecovery(self.steam, self.data, self.overrides, self.defaults)
        self.record = {'fields': {
            'fexProfile': {'before': {'exists': False, 'value': None}, 'after': {'exists': True, 'value': 'compatible'}},
            'box64Profile': {'before': {'exists': False, 'value': None}, 'after': {'exists': True, 'value': 'fast'}},
            'env.PROTON_USE_WINED3D': {'before': {'exists': False, 'value': None}, 'after': {'exists': True, 'value': '1'}},
            'env.PROTON_USE_WOW64': {'before': {'exists': False, 'value': None}, 'after': {'exists': True, 'value': '1'}},
        }, 'steam_fields': {key: {'before': BEFORE[key], 'after': AFTER[key]} for key in BEFORE}}
        state_json(self.compat.backups, {'42': self.record})

    def test_only_recovery_is_exposed(self):
        state = self.compat.snapshot('42')
        self.assertEqual(set(state), {'game', 'restore_available'})
        self.assertTrue(state['restore_available'])
        self.assertFalse(hasattr(self.compat, 'apply'))
        self.assertFalse(hasattr(self.compat, 'profiles'))

    def test_no_backup_snapshot_does_not_read_or_write_external_settings(self):
        self.compat.backups.unlink()
        self.overrides.write_text('{invalid external json')
        before = self.overrides.read_bytes()
        self.assertFalse(self.compat.snapshot('42')['restore_available'])
        self.assertEqual(self.overrides.read_bytes(), before)
        self.assertFalse(self.compat.backups.exists())

    def test_restores_fex_box64_env_and_steam_records_with_original_mode(self):
        self.overrides.chmod(0o640)
        result = self.compat.restore('42', AFTER)
        self.assertEqual(read_object(self.overrides), self.original)
        self.assertEqual(self.overrides.stat().st_mode & 0o777, 0o640)
        self.assertEqual(result['steam'], BEFORE)
        self.assertEqual(result['preserved'], [])
        self.assertTrue(result['state']['restore_available'])
        self.assertFalse(self.compat.finish_restore('42', result['token'])['restore_available'])

    def test_restore_preserves_later_control_settings_other_games_and_global(self):
        external = copy.deepcopy(self.current)
        external['games']['42'].update(fexProfile='custom', box64Config={'BOX64_DYNAREC_BIGBLOCK': '2'}, steamCompatTool='control-proton')
        external['games']['42']['env'].update(PROTON_USE_WOW64='0', NEW_EXTERNAL='keep')
        external['global']['fexProfile'] = 'compatible'
        external['games']['44'] = {'custom': 'new game'}
        atomic_json(self.overrides, external)
        result = self.compat.restore('42', {**AFTER, 'tool': 'external-proton'})
        local = read_object(self.overrides)['games']['42']
        self.assertEqual(local['fexProfile'], 'custom')
        self.assertEqual(local['box64Config'], {'BOX64_DYNAREC_BIGBLOCK': '2'})
        self.assertEqual(local['steamCompatTool'], 'control-proton')
        self.assertNotIn('box64Profile', local)
        self.assertEqual(local['env'], {'OTHER': '1', 'PROTON_USE_WOW64': '0', 'NEW_EXTERNAL': 'keep'})
        self.assertEqual(result['steam']['tool'], 'external-proton')
        self.assertEqual(result['steam']['launch_options'], BEFORE['launch_options'])
        self.assertEqual(set(result['preserved']), {'fexProfile', 'env.PROTON_USE_WOW64', 'steam.tool'})
        self.assertEqual(read_object(self.overrides)['games']['44'], external['games']['44'])
        self.assertEqual(read_object(self.overrides)['global'], external['global'])

    def test_v0_unversioned_steam_before_after_record_is_still_restorable(self):
        record = copy.deepcopy(self.record)
        record.pop('steam_fields')
        record.update(steam_before=BEFORE, steam_after=AFTER)
        atomic_json(self.compat.backups, {'42': record})
        result = self.compat.restore('42', AFTER)
        self.assertEqual(result['steam'], BEFORE)
        self.assertEqual(read_object(self.overrides), self.original)
        self.compat.finish_restore('42', result['token'])
        self.assertFalse(self.compat.snapshot('42')['restore_available'])

    def test_pending_restore_retries_until_steam_write_succeeds(self):
        first = self.compat.restore('42', AFTER)
        retry = self.compat.restore('42', AFTER)
        self.assertEqual(first['token'], retry['token'])
        self.assertEqual(retry['steam'], BEFORE)
        self.assertTrue(retry['state']['restore_available'])
        self.compat.finish_restore('42', retry['token'])
        self.assertEqual(read_object(self.overrides), self.original)

    def test_old_restore_token_cannot_clear_changed_backup(self):
        result = self.compat.restore('42', AFTER)
        records = read_object(self.compat.backups)
        records['42']['steam_fields']['tool']['after'] = 'another-proton'
        state_json(self.compat.backups, records)
        with self.assertRaisesRegex(ValueError, '恢复期间'):
            self.compat.finish_restore('42', result['token'])
        self.assertTrue(self.compat.snapshot('42')['restore_available'])

    def test_config_write_conflict_preserves_recovery_and_external_update(self):
        original_write = self.compat.write
        def racing_write(output, original):
            data = copy.deepcopy(original)
            data['global']['racing'] = 'keep'
            atomic_json(self.overrides, data)
            return original_write(output, original)
        with patch.object(self.compat, 'write', side_effect=racing_write):
            with self.assertRaisesRegex(ValueError, '刚被其他程序修改'):
                self.compat.restore('42', AFTER)
        self.assertEqual(read_object(self.overrides)['global']['racing'], 'keep')
        self.assertEqual(read_object(self.compat.backups)['42'], self.record)

    def test_missing_backup_refuses_before_external_write(self):
        self.compat.backups.unlink()
        before = self.overrides.read_bytes()
        with self.assertRaisesRegex(ValueError, '没有本插件'):
            self.compat.restore('42', AFTER)
        self.assertEqual(self.overrides.read_bytes(), before)
        self.assertFalse(self.compat.backups.exists())

    def test_invalid_appid_or_steam_state_refused_before_write(self):
        before = self.overrides.read_bytes()
        with self.assertRaises(ValueError):
            self.compat.restore('../42', AFTER)
        for bad in ({'tool': ''}, {'tool': '', 'launch_options': 'bad\x00command'}):
            with self.assertRaises(ValueError):
                self.compat.restore('42', bad)
        self.assertEqual(self.overrides.read_bytes(), before)

    def test_malformed_or_linked_settings_preserve_recovery(self):
        self.overrides.write_text('{invalid external json')
        with self.assertRaisesRegex(ValueError, '配置无法读取'):
            self.compat.restore('42', AFTER)
        self.assertEqual(self.overrides.read_text(), '{invalid external json')
        self.overrides.unlink()
        self.overrides.symlink_to(self.defaults)
        with self.assertRaisesRegex(ValueError, '类型或大小无效'):
            self.compat.restore('42', AFTER)
        self.assertEqual(read_object(self.compat.backups)['42'], self.record)

    def test_read_only_environment_merge_agrees_with_launcher(self):
        settings = merged_settings({'global': {'env': {'KEEP': '1', 'REMOVE': '1'}}, 'games': {'42': {'env': {'REMOVE': None, 'ADD': '1'}}}}, '42')
        self.assertEqual(settings['env'], {'KEEP': '1', 'ADD': '1'})
        self.assertEqual(merged_settings({'global': {'fexProfile': 'fast'}, 'games': {'42': {'enabled': False, 'fexProfile': 'custom'}}}, '42'), {'fexProfile': 'fast'})
