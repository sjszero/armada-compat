import copy
import json
import stat
from unittest.mock import patch
from test_core import Fixture
from armada_compat.common import atomic_json
from armada_compat.compatibility import Compatibility, digest, load_tweaks, merged_settings, read_object

BEFORE = {'tool': '', 'launch_options': 'PROTON_LOG=1 %command% --custom'}
AFTER = {'tool': 'test-proton', 'launch_options': 'PROTON_LOG=1 /usr/libexec/armada/armada-game-launch %command% --custom'}


class GameCompatibility(Fixture):
    def setUp(self):
        super().setUp()
        self.defaults = self.root / 'defaults.json'
        self.overrides = self.root / 'overrides.json'
        self.contracts = self.root / 'contracts'
        self.wrapper = self.root / 'armada-game-launch'
        self.wrapper.write_text('#!/usr/bin/python3\n')
        for layer in ('fex',):
            atomic_json(self.contracts / (layer + '-profiles.json'), {'profiles': {name: {'config': {'test': 1}} for name in ('default', 'fast', 'compatible')}})
        atomic_json(self.defaults, {'global': {'fexProfile': 'default', 'env': {'GLOBAL': '1'}}, 'games': {}})
        self.original = {'global': {'fexProfile': 'fast', 'env': {'WINENTSYNC': '1'}},
                         'games': {'42': {'custom': 'keep', 'env': {'OTHER': '1'}}, '43': {'fexProfile': 'default'}}, 'metadata': 'keep'}
        atomic_json(self.overrides, self.original)
        self.compat = Compatibility(self.steam, self.data, self.overrides, self.defaults, self.contracts, self.wrapper)

    def apply(self, values, before=None, after=None):
        return self.compat.apply('42', values, self.compat.snapshot('42')['revision'], before or BEFORE, after or AFTER)

    def test_snapshot_and_effective_env_match_launcher_semantics(self):
        state = self.compat.snapshot('42')
        self.assertEqual(state['effective']['env'], {'WINENTSYNC': '1', 'OTHER': '1'})
        self.assertEqual(state['effective']['fexProfile'], 'fast')
        self.assertEqual(len(state['fex_profiles']), 3)
        self.assertTrue(state['wrapper_available'])
        self.assertFalse(state['restore_available'])
        self.assertEqual(state['revision'], digest(self.original['games']['42']))

    def test_apply_is_limited_to_selected_fields_and_preserves_file_mode(self):
        self.overrides.chmod(0o640)
        state = self.apply({'fexProfile': 'compatible', 'env': {'PROTON_USE_WINED3D': '1'}})
        result = read_object(self.overrides)
        self.assertEqual(result['global'], self.original['global'])
        self.assertEqual(result['games']['43'], self.original['games']['43'])
        self.assertEqual(result['metadata'], 'keep')
        self.assertEqual(state['local']['env'], {'OTHER': '1', 'PROTON_USE_WINED3D': '1'})
        self.assertEqual(state['local']['custom'], 'keep')
        self.assertEqual(stat.S_IMODE(self.overrides.stat().st_mode), 0o640)
        self.assertTrue(state['restore_available'])

    def test_restore_returns_original_fields_and_native_settings(self):
        self.apply({'fexProfile': 'compatible', 'env': {'PROTON_USE_WINED3D': '1'}})
        result = self.compat.restore('42', AFTER)
        self.assertEqual(read_object(self.overrides), self.original)
        self.assertEqual(result['steam'], BEFORE)
        self.assertEqual(result['preserved'], [])
        self.assertTrue(result['state']['restore_available'])
        self.assertFalse(self.compat.finish_restore('42', result['token'])['restore_available'])

    def test_restore_keeps_external_changes_to_same_and_unrelated_fields(self):
        self.apply({'fexProfile': 'compatible', 'env': {'PROTON_USE_WINED3D': '1', 'PROTON_USE_WOW64': '1'}})
        external = read_object(self.overrides)
        external['games']['42']['fexProfile'] = 'default'
        external['games']['42']['env']['PROTON_USE_WOW64'] = '0'
        external['games']['42']['env']['NEW_EXTERNAL'] = 'keep'
        external['global']['fexProfile'] = 'compatible'
        external['games']['44'] = {'custom': 'new game'}
        atomic_json(self.overrides, external)
        current = {**AFTER, 'tool': 'external-proton'}
        result = self.compat.restore('42', current)
        local = read_object(self.overrides)['games']['42']
        self.assertEqual(local['fexProfile'], 'default')
        self.assertEqual(local['env'], {'OTHER': '1', 'PROTON_USE_WOW64': '0', 'NEW_EXTERNAL': 'keep'})
        self.assertEqual(result['steam']['tool'], 'external-proton')
        self.assertEqual(result['steam']['launch_options'], BEFORE['launch_options'])
        self.assertEqual(set(result['preserved']), {'fexProfile', 'env.PROTON_USE_WOW64', 'steam.tool'})
        self.assertEqual(read_object(self.overrides)['games']['44'], external['games']['44'])
        self.assertEqual(read_object(self.overrides)['global']['fexProfile'], 'compatible')

    def test_repeated_apply_keeps_first_baseline(self):
        self.apply({'fexProfile': 'compatible'})
        self.apply({'fexProfile': 'default', 'env': {'PROTON_USE_WINED3D': '1'}}, AFTER, {**AFTER, 'tool': 'another-proton'})
        result = self.compat.restore('42', {**AFTER, 'tool': 'another-proton'})
        self.assertEqual(read_object(self.overrides), self.original)
        self.assertEqual(result['steam'], BEFORE)

    def test_unchanged_external_native_fields_do_not_become_plugin_owned(self):
        self.apply({'fexProfile': 'compatible'})
        external = {**AFTER, 'tool': 'external-proton', 'launch_options': 'EXTERNAL=1 %command%'}
        self.apply({'fexProfile': 'compatible'}, external, external)
        result = self.compat.restore('42', external)
        self.assertEqual(result['steam'], external)
        self.assertEqual(set(result['preserved']), {'steam.tool', 'steam.launch_options'})
        self.assertEqual(read_object(self.overrides), self.original)

    def test_plugin_never_claims_an_unchanged_steam_field(self):
        self.apply({'fexProfile': 'compatible'}, BEFORE, BEFORE)
        external = {**BEFORE, 'tool': 'external-proton'}
        self.apply({'fexProfile': 'compatible'}, external, external)
        record = read_object(self.compat.backups)['42']
        self.assertEqual(record['steam_fields'], {})
        self.assertEqual(self.compat.restore('42', external)['steam'], external)

    def test_legacy_backup_is_still_restorable(self):
        state = self.apply({'fexProfile': 'compatible'})
        backups = read_object(self.compat.backups)
        backups['42'].pop('steam_fields')
        backups['42'].update(steam_before=BEFORE, steam_after=AFTER)
        atomic_json(self.compat.backups, backups)
        result = self.compat.restore('42', AFTER)
        self.assertEqual(result['steam'], BEFORE)
        self.assertEqual(read_object(self.overrides), self.original)

    def test_inherit_deletes_only_selected_override_and_can_restore_it(self):
        data = copy.deepcopy(self.original)
        data['games']['42']['fexProfile'] = 'compatible'
        data['games']['42']['env']['PROTON_USE_WINED3D'] = '1'
        atomic_json(self.overrides, data)
        state = self.apply({'fexProfile': None, 'env': {'PROTON_USE_WINED3D': None}})
        self.assertNotIn('fexProfile', state['local'])
        self.assertNotIn('PROTON_USE_WINED3D', state['local']['env'])
        self.assertEqual(state['effective']['fexProfile'], 'fast')
        self.compat.restore('42', AFTER)
        self.assertEqual(read_object(self.overrides), data)

    def test_disabled_override_uses_only_global_settings(self):
        state = self.apply({'enabled': False, 'fexProfile': 'compatible', 'env': {'PROTON_USE_WOW64': '1'}})
        self.assertEqual(state['effective'], state['global'])
        self.assertEqual(state['local']['fexProfile'], 'compatible')
        self.compat.restore('42', AFTER)
        self.assertEqual(read_object(self.overrides), self.original)

    def test_stale_revision_refuses_without_touching_config_or_backups(self):
        revision = self.compat.snapshot('42')['revision']
        data = copy.deepcopy(self.original)
        data['games']['42']['external'] = True
        atomic_json(self.overrides, data)
        with self.assertRaisesRegex(ValueError, '已被修改'):
            self.compat.apply('42', {'fexProfile': 'compatible'}, revision, BEFORE, AFTER)
        self.assertEqual(read_object(self.overrides), data)
        self.assertFalse(self.compat.backups.exists())

    def test_changed_global_and_other_game_are_merged_after_snapshot(self):
        revision = self.compat.snapshot('42')['revision']
        data = copy.deepcopy(self.original)
        data['global']['external'] = True
        data['games']['43']['env'] = {'NEW': '1'}
        atomic_json(self.overrides, data)
        self.compat.apply('42', {'fexProfile': 'compatible'}, revision, BEFORE, AFTER)
        result = read_object(self.overrides)
        self.assertEqual(result['global'], data['global'])
        self.assertEqual(result['games']['43'], data['games']['43'])

    def test_failed_second_write_keeps_prior_recovery_record(self):
        self.apply({'fexProfile': 'compatible'})
        backup = read_object(self.compat.backups)
        with patch.object(self.compat, 'write', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.apply({'fexProfile': 'default'}, AFTER, {**AFTER, 'tool': 'new-proton'})
        self.assertEqual(read_object(self.compat.backups), backup)
        result = self.compat.restore('42', AFTER)
        self.assertEqual(result['steam'], BEFORE)
        self.assertEqual(read_object(self.overrides), self.original)

    def test_write_conflict_does_not_clobber_external_update(self):
        original_write = self.compat.write
        def racing_write(output, original):
            data = copy.deepcopy(original)
            data['global']['racing'] = 'keep'
            atomic_json(self.overrides, data)
            return original_write(output, original)
        with patch.object(self.compat, 'write', side_effect=racing_write):
            with self.assertRaisesRegex(ValueError, '刚被其他程序修改'):
                self.apply({'fexProfile': 'compatible'})
        self.assertEqual(read_object(self.overrides)['global']['racing'], 'keep')
        self.assertFalse(self.compat.snapshot('42')['restore_available'])

    def test_pending_restore_can_retry_until_native_write_succeeds(self):
        self.apply({'fexProfile': 'compatible'})
        first = self.compat.restore('42', AFTER)
        retry = self.compat.restore('42', AFTER)
        self.assertEqual(first['token'], retry['token'])
        self.assertEqual(retry['steam'], BEFORE)
        self.assertTrue(retry['state']['restore_available'])
        self.compat.finish_restore('42', retry['token'])
        self.assertEqual(read_object(self.overrides), self.original)

    def test_old_restore_token_cannot_clear_new_backup(self):
        self.apply({'fexProfile': 'compatible'})
        result = self.compat.restore('42', AFTER)
        self.apply({'fexProfile': 'fast'})
        with self.assertRaisesRegex(ValueError, '恢复期间'):
            self.compat.finish_restore('42', result['token'])
        self.assertTrue(self.compat.snapshot('42')['restore_available'])

    def test_rejects_invalid_input_before_any_write(self):
        for bad in ({'global': {}}, {'fexProfile': 'missing'}, {'env': {'LD_PRELOAD': 'bad'}}, {'env': {'PROTON_USE_WINED3D': 'yes'}}, {'enabled': 1}, {'env': []}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.apply(bad)
        self.assertEqual(read_object(self.overrides), self.original)
        self.assertFalse(self.compat.backups.exists())

    def test_invalid_steam_backup_and_appid_are_rejected(self):
        with self.assertRaises(ValueError):
            self.compat.apply('../42', {}, '', BEFORE, AFTER)
        for bad in ({'tool': ''}, {'tool': '', 'launch_options': 'bad\x00command'}):
            with self.assertRaises(ValueError):
                self.apply({}, before=bad)
        self.assertFalse(self.compat.backups.exists())

    def test_malformed_config_is_not_overwritten(self):
        self.overrides.write_text('{bad json')
        with self.assertRaisesRegex(ValueError, '配置无法读取'):
            self.compat.snapshot('42')
        self.assertEqual(self.overrides.read_text(), '{bad json')

    def test_symlink_is_not_followed(self):
        self.overrides.unlink()
        self.overrides.symlink_to(self.defaults)
        with self.assertRaisesRegex(ValueError, '类型或大小无效'):
            self.compat.snapshot('42')

    def test_environment_null_removal_agrees_with_launcher(self):
        settings = merged_settings({'global': {'env': {'KEEP': '1', 'REMOVE': '1'}}, 'games': {'42': {'env': {'REMOVE': None, 'ADD': '1'}}}}, '42')
        self.assertEqual(settings['env'], {'KEEP': '1', 'ADD': '1'})
    def test_native_rejects_container_box64_profile(self):
        before = self.overrides.read_bytes()
        with self.assertRaisesRegex(ValueError, '不支持'):
            self.apply({'box64Profile': 'fast'})
        self.assertEqual(self.overrides.read_bytes(), before)

    def test_native_fex_edit_preserves_unmanaged_container_fields(self):
        external = read_object(self.overrides)
        external['games']['42'].update({'box64Profile': 'custom', 'box64Config': {'BOX64_DYNAREC_BIGBLOCK': '2'}})
        atomic_json(self.overrides, external)
        state = self.apply({'fexProfile': 'compatible'})
        self.assertEqual(state['local']['fexProfile'], 'compatible')
        self.assertEqual(state['local']['box64Profile'], 'custom')
        self.assertEqual(state['local']['box64Config'], {'BOX64_DYNAREC_BIGBLOCK': '2'})
        self.assertNotIn('box64_profiles', state)
