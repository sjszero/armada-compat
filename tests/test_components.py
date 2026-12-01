import asyncio
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'py_modules'), str(ROOT)]
from armada_compat import components as mod
from armada_compat.component_catalog import ASSETS, COMPONENTS, public_catalog
from armada_compat.steam import Steam
from main import Plugin


def pe(machine):
    result = bytearray(128)
    result[:2] = b'MZ'
    struct.pack_into('<I', result, 60, 80)
    result[80:84] = b'PE\0\0'
    struct.pack_into('<H', result, 84, machine)
    return bytes(result)


class ComponentsTest(unittest.TestCase):
    def setUp(self):
        directory = ROOT / '.test-cache'
        directory.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=directory)
        self.root = Path(self.temp.name)
        self.steam = Steam(self.root / 'Steam')
        self.prefix = self.steam.root / 'steamapps/compatdata/42/pfx'
        for folder in ('system32', 'syswow64', 'Fonts'):
            (self.prefix / 'drive_c/windows' / folder).mkdir(parents=True)
        for hive in ('system.reg', 'user.reg'):
            (self.prefix / hive).write_text('WINE REGISTRY Version 2\n#arch=win64\n\n')
        (self.steam.root / 'steamapps/appmanifest_42.acf').write_text('"AppState" { "appid" "42" "name" "Test" }')
        self.worker = mod.PrefixComponents(self.steam, self.root / 'cache')
        self.files = {key: pe(0x14c if value[0] == 'win32' else 0x8664)
                      for key, value in self.worker.expected_paths(COMPONENTS['vcrun2013'], 'win64').items()}
        self.block = patch.object(mod, 'running_prefix', return_value=False)
        self.block.start()
        self.addCleanup(self.block.stop)
        self.addCleanup(self.temp.cleanup)

    def install(self, progress=lambda *a: None, cancelled=lambda: False):
        with patch.object(self.worker, 'download', return_value=self.root / 'unused'), patch.object(self.worker, 'payload', return_value=self.files):
            return self.worker.perform('install', '42', 'vcrun2013', progress, cancelled)

    def remove(self):
        return self.worker.perform('remove', '42', 'vcrun2013')

    def snapshot_item(self):
        return next(i for i in self.worker.snapshot('42')['components'] if i['id'] == 'vcrun2013')

    def test_catalog_has_unique_fixed_sha256_and_https_source(self):
        self.assertEqual(len(public_catalog()), 9)
        for filename, size, digest in ASSETS.values():
            self.assertRegex(digest, r'^[a-f0-9]{64}$')
            self.assertGreater(size, 0)
            self.assertNotIn('/', filename)
        self.assertTrue(mod.BASE_URL.startswith('https://github.com/Droid-Deck/'))

    def test_initialized_prefix_ready_but_not_claimed_missing(self):
        state = self.worker.snapshot('42')
        self.assertTrue(state['ready'])
        self.assertIn('不代表', state['components'][0]['detail'])

    def test_empty_prefix_is_blocked_before_writes(self):
        (self.prefix / 'system.reg').unlink()
        state = self.worker.snapshot('42')
        self.assertFalse(state['ready'])
        self.assertIn('正常启动一次 Windows 游戏', state['reason'])
        with self.assertRaises(OSError):
            self.install()
        self.assertFalse((self.prefix / '.armada-compat-components').exists())

    def test_invalid_appid_and_component(self):
        for ident in ('../42', '0', '42;id'):
            with self.assertRaises(ValueError):
                self.worker.snapshot(ident)
        with self.assertRaises(ValueError):
            self.worker.perform('install', '42', '../anything')

    def test_win32_directory_mapping(self):
        paths = self.worker.expected_paths(COMPONENTS['vcrun2013'], 'win32')
        self.assertEqual(len(paths), 2)
        self.assertTrue(all('/system32/' in p for p in paths))

    def test_win64_separates_x86_and_x64(self):
        paths = self.worker.expected_paths(COMPONENTS['vcrun2013'], 'win64')
        self.assertEqual(paths['drive_c/windows/syswow64/msvcp120.dll'][0], 'win32')
        self.assertEqual(paths['drive_c/windows/system32/msvcp120.dll'][0], 'win64')

    def test_install_verify_and_remove_absent_files(self):
        result = self.install()
        self.assertEqual(result['hashes_checked'], 4)
        self.assertEqual(self.snapshot_item()['state'], 'installed')
        self.worker.perform('verify', '42', 'vcrun2013')
        self.remove()
        self.assertEqual(self.snapshot_item()['state'], 'available')
        for path in self.files:
            self.assertFalse((self.prefix / path).exists())

    def test_restore_original_regular_file_mode_and_registry(self):
        path = self.prefix / next(iter(self.files))
        path.write_bytes(b'original')
        path.chmod(0o640)
        hive = self.prefix / 'user.reg'
        hive.write_text(mod.registry_set(hive.read_text(), mod.OVERRIDES, 'msvcp120', '"msvcp120"="builtin"'))
        self.install()
        self.remove()
        self.assertEqual(path.read_bytes(), b'original')
        self.assertEqual(path.stat().st_mode & 0o777, 0o640)
        self.assertEqual(mod.registry_value(hive.read_text(), mod.OVERRIDES, 'msvcp120'), '"msvcp120"="builtin"')

    def test_original_dll_symlink_restored_without_following(self):
        outside = self.root / 'original-dll'
        outside.write_bytes(b'unchanged-outside')
        path = self.prefix / next(iter(self.files))
        path.symlink_to(outside)
        self.install()
        self.assertFalse(path.is_symlink())
        self.remove()
        self.assertTrue(path.is_symlink())
        self.assertEqual(outside.read_bytes(), b'unchanged-outside')

    def test_foreign_file_change_blocks_whole_remove(self):
        self.install()
        paths = [self.prefix / p for p in self.files]
        paths[-1].write_bytes(b'foreign')
        with self.assertRaisesRegex(ValueError, '其他程序'):
            self.remove()
        self.assertTrue(all(p.exists() for p in paths))
        self.assertEqual(self.snapshot_item()['state'], 'changed')

    def test_foreign_registry_change_blocks_remove(self):
        self.install()
        hive = self.prefix / 'user.reg'
        hive.write_text(mod.registry_set(hive.read_text(), mod.OVERRIDES, 'msvcp120', '"msvcp120"="builtin"'))
        with self.assertRaisesRegex(ValueError, '注册表'):
            self.remove()
        self.assertTrue(all((self.prefix / p).exists() for p in self.files))

    def test_unrelated_registry_change_is_preserved(self):
        self.install()
        hive = self.prefix / 'user.reg'
        hive.write_text(mod.registry_set(hive.read_text(), mod.OVERRIDES, 'unrelated', '"unrelated"="builtin"'))
        self.remove()
        self.assertIn('"unrelated"="builtin"', hive.read_text())

    def test_duplicate_install_does_not_replace_backup(self):
        self.install()
        before = self.worker.receipt(self.prefix, 'vcrun2013')
        with self.assertRaisesRegex(ValueError, '台账'):
            self.install()
        self.assertEqual(self.worker.receipt(self.prefix, 'vcrun2013'), before)

    def test_unmanaged_remove_is_refused(self):
        with self.assertRaisesRegex(ValueError, '未由本插件'):
            self.remove()

    def test_cancel_before_write_is_clean(self):
        with self.assertRaisesRegex(RuntimeError, '取消'):
            self.install(cancelled=lambda: True)
        self.assertFalse(self.worker.state_dir(self.prefix, 'vcrun2013').exists())
        self.assertTrue(all(not (self.prefix / p).exists() for p in self.files))

    def test_failure_during_applying_rolls_back(self):
        original = mod.put
        writes = 0
        def fail_once(path, data, mode=0o644):
            nonlocal writes
            if str(path).endswith('.dll'):
                writes += 1
                if writes == 2:
                    raise OSError('injected write failure')
            return original(path, data, mode)
        with patch.object(mod, 'put', side_effect=fail_once), self.assertRaisesRegex(OSError, 'injected'):
            self.install()
        self.assertTrue(all(not (self.prefix / p).exists() for p in self.files))
        self.assertFalse(self.worker.state_dir(self.prefix, 'vcrun2013').exists())

    def test_interrupted_journal_can_be_removed(self):
        self.install()
        file = self.worker.state_dir(self.prefix, 'vcrun2013') / 'receipt.json'
        record = json.loads(file.read_text())
        record['status'] = 'installing'
        mod.atomic_json(file, record)
        self.assertEqual(self.snapshot_item()['state'], 'changed')
        self.remove()
        self.assertFalse(file.exists())

    def test_backup_corruption_is_refused(self):
        path = self.prefix / next(iter(self.files))
        path.write_bytes(b'old')
        self.install()
        record = self.worker.receipt(self.prefix, 'vcrun2013')
        entry = next(e for e in record['files'] if e['path'] == str(path.relative_to(self.prefix)))
        backup = self.worker.state_dir(self.prefix, 'vcrun2013') / entry['backup']
        backup.write_bytes(b'tampered')
        with self.assertRaisesRegex(ValueError, '备份损坏'):
            self.remove()

    def test_tampered_receipt_cannot_address_unlisted_files(self):
        self.install()
        file = self.worker.state_dir(self.prefix, 'vcrun2013') / 'receipt.json'
        record = json.loads(file.read_text())
        record['files'][0]['path'] = '../../outside'
        mod.atomic_json(file, record)
        with self.assertRaisesRegex(ValueError, '白名单'):
            self.remove()

    def test_symlinked_system_directory_is_refused(self):
        folder = self.prefix / 'drive_c/windows/system32'
        folder.rmdir()
        folder.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, '父目录'):
            self.install()

    def test_symlinked_registry_is_refused(self):
        hive = self.prefix / 'user.reg'
        original = self.root / 'outside.reg'
        hive.rename(original)
        hive.symlink_to(original)
        with self.assertRaises(OSError):
            self.install()

    def test_running_game_blocks_before_state_creation(self):
        with patch.object(mod, 'running_prefix', return_value=True):
            with self.assertRaisesRegex(ValueError, '退出'):
                self.install()
        self.assertFalse(self.worker.state_dir(self.prefix).exists())

    def archive(self, entries):
        path = self.root / 'payload.tar.xz'
        with tarfile.open(path, 'w:xz') as z:
            for name, data, kind in entries:
                info = tarfile.TarInfo(name)
                info.type = kind
                info.size = len(data)
                z.addfile(info, io.BytesIO(data))
        return path

    def valid_entries(self):
        return [(value[0]+'/'+value[1], self.files[key], tarfile.REGTYPE)
                for key,value in self.worker.expected_paths(COMPONENTS['vcrun2013'], 'win64').items()]

    def test_real_archive_parser_checks_both_pe_architectures(self):
        result = self.worker.payload(self.archive(self.valid_entries()), COMPONENTS['vcrun2013'], 'win64', lambda:False)
        self.assertEqual(result, self.files)

    def test_wrong_architecture_archive_is_refused(self):
        entries = self.valid_entries()
        entries[0] = (entries[0][0], pe(0x8664), tarfile.REGTYPE)
        with self.assertRaisesRegex(ValueError, '架构'):
            self.worker.payload(self.archive(entries), COMPONENTS['vcrun2013'], 'win64', lambda:False)

    def test_archive_traversal_symlink_duplicate_and_missing(self):
        for extra in [('..//evil.dll', b'bad', tarfile.REGTYPE), ('win32/evil', b'', tarfile.SYMTYPE), self.valid_entries()[0]]:
            with self.subTest(extra=extra[0]), self.assertRaises(ValueError):
                self.worker.payload(self.archive(self.valid_entries()+[extra]), COMPONENTS['vcrun2013'], 'win64', lambda:False)
        with self.assertRaisesRegex(ValueError, '缺少'):
            self.worker.payload(self.archive(self.valid_entries()[:1]), COMPONENTS['vcrun2013'], 'win64', lambda:False)

    def test_cjk_font_zip_parser(self):
        path = self.root / 'font.zip'
        with zipfile.ZipFile(path, 'w') as z:
            z.writestr('fonts/SourceHanSans.ttc', b'ttcf'+b'font')
        result = self.worker.payload(path, COMPONENTS['cjkfonts'], 'win64', lambda:False)
        self.assertEqual(list(result), ['drive_c/windows/Fonts/SourceHanSans.ttc'])

    def test_corrupt_download_never_reaches_prefix(self):
        self.worker.cache.mkdir()
        directory = self.worker.cache / 'assets'
        directory.mkdir()
        cached = directory / (ASSETS['vc2013'][2]+'.archive')
        cached.write_bytes(b'corrupt')
        with patch.object(mod.Tools, '_probe_route', return_value={'id':'github','ok':False,'bytes_per_second':0}), patch.object(mod.urllib.request, 'urlopen', side_effect=OSError('offline')):
            # Probe records must retain each route ID.
            with patch.object(mod.Tools, '_probe_route', side_effect=lambda url,route:dict(id=route['id'],ok=False,bytes_per_second=0)):
                with self.assertRaisesRegex(RuntimeError, '下载地址失败'):
                    self.worker.perform('install','42','vcrun2013')
        self.assertFalse(self.worker.state_dir(self.prefix,'vcrun2013').exists())
        self.assertEqual(list(directory.glob('.download-*')), [])

    def test_registry_duplicate_key_is_refused(self):
        source = 'WINE REGISTRY Version 2\n['+mod.OVERRIDES+']\n"x"="native"\n"x"="builtin"\n'
        with self.assertRaisesRegex(ValueError, '重复键'):
            mod.registry_value(source,mod.OVERRIDES,'x')

    def test_real_proc_environment_detects_target(self):
        self.block.stop()
        proc = self.root/'proc'
        folder=proc/'123';folder.mkdir(parents=True)
        (folder/'comm').write_text('game')
        (folder/'environ').write_bytes(b'SteamAppId=42\0')
        self.assertTrue(mod.running_prefix(self.prefix,'42',proc))
        self.assertFalse(mod.running_prefix(self.prefix,'43',proc))


class ComponentJobs(unittest.IsolatedAsyncioTestCase):
    async def test_component_job_routes_and_retains_target(self):
        plugin = Plugin()
        plugin.steam=object()
        class Worker:
            def invoke(self,action,appid,component,progress,cancelled):
                self.args=(action,appid,component)
                progress('checking',0,0)
                return {'component':component}
        plugin.components=Worker()
        reply=await plugin.start_job('component-verify',appid='42',component_id='vcrun2013')
        self.assertTrue(reply['ok'])
        await plugin.task
        self.assertEqual(plugin.components.args,('verify','42','vcrun2013'))
        self.assertEqual(plugin.job['appid'],'42')
        self.assertEqual(plugin.job['component_id'],'vcrun2013')
        self.assertEqual(plugin.job['status'],'done')

    async def test_arbitrary_component_is_not_enqueued(self):
        plugin=Plugin();plugin.steam=object()
        reply=await plugin.start_job('component-install',appid='42',component_id='anything;sh')
        self.assertFalse(reply['ok'])
        self.assertIsNone(plugin.task)


if __name__ == '__main__':
    unittest.main()