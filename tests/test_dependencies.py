import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'py_modules'))
from armada_compat.dependencies import dll_component, installer_components, script_processes, inspect_dependencies
from armada_compat.component_catalog import COMPONENTS
from armada_compat.steam import Steam


class DependencyEvidence(unittest.TestCase):
    def setUp(self):
        cache = ROOT / '.test-cache'
        cache.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix='dependencies-', dir=cache)
        self.root = Path(self.temp.name)
        self.library = self.root / 'Steam/steamapps'
        self.folder = self.library / 'common/Demo'
        self.folder.mkdir(parents=True)
        self.game = {'appid': '42', 'name': 'Demo', 'library': str(self.library), 'install_dir': str(self.folder)}
        self.log = self.root / 'steam-42.log'

    def tearDown(self):
        self.temp.cleanup()

    def scan(self, log=''):
        self.log.write_text(log)
        return inspect_dependencies(self.game, [self.log])

    def file(self, relative, content=''):
        path = self.folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def manifest(self, shared):
        (self.library / 'appmanifest_42.acf').write_text(
            '"AppState" { "appid" "42" "name" "Demo" "installdir" "Demo" "SharedDepots" { ' + shared + ' } }')

    def test_all_catalog_dlls_have_exact_targets(self):
        for key, spec in COMPONENTS.items():
            for dll in (*spec['dlls'], *spec.get('extra64', ())):
                with self.subTest(dll=dll):
                    self.assertEqual(dll_component(dll.upper() + '.DLL'), key)

    def test_newly_covered_missing_dlls(self):
        lines = ['err:module:import_dll Library ' + dll + ' not found' for dll in
                 ['msvcr100.dll', 'MSVCP110.DLL', 'd3dcompiler_43.dll', 'D3DCOMPILER_47.dll', 'xinput1_2.dll']]
        findings, _ = self.scan('\n'.join(lines))
        self.assertEqual({f['component_id'] for f in findings},
                         {'vcrun2010', 'vcrun2012', 'd3dcompiler_43', 'd3dcompiler_47', 'xinput'})
        self.assertTrue(all(f['source'] == 'proton-log' and f['source_path'] == str(self.log) for f in findings))

    def test_successful_load_and_import_trace_are_not_missing(self):
        findings, _ = self.scan('trace:module:import_dll loaded msvcp110.dll\nLoaded d3dcompiler_47.dll successfully')
        self.assertEqual(findings, [])

    def test_ucrt_is_not_offered_as_vcrun2022(self):
        findings, _ = self.scan('err:module:import_dll Library ucrtbase.dll not found')
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]['component_id'], '')
        self.assertIn('UCRT', findings[0]['component'])

    def test_reduced_vc_package_does_not_claim_mfc_or_atl(self):
        findings, _ = self.scan('failed to load mfc120u.dll\nfailed to load atl110.dll')
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]['component_id'], '')

    def test_dll_that_requires_a_missing_library_is_not_itself_marked_missing(self):
        findings, _ = self.scan('err:module:import_dll Library openal32.dll (which is needed by C:/game/msvcr120.dll) not found')
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]['component_id'], '')
        self.assertEqual(findings[0]['component'], 'OpenAL')

    def test_debug_and_unknown_dll_versions_are_not_mapped(self):
        findings, _ = self.scan('not found msvcp140d.dll\nnot found d3dx9_44.dll\nnot found d3dcompiler_42.dll')
        self.assertEqual(findings, [])

    def test_dotnet_physx_and_openal_are_manual_evidence(self):
        findings, _ = self.scan('failed to load mscoree.dll\nnot found physxloader.dll\nnot found openal32.dll')
        self.assertEqual(len(findings), 3)
        self.assertTrue(all(not f['component_id'] for f in findings))

    def test_duplicate_errors_keep_one_item_per_component_and_origin(self):
        findings, _ = self.scan('not found msvcp110.dll\nnot found msvcr110.dll\nnot found msvcp110.dll')
        self.assertEqual(len(findings), 1)

    def test_shared_depots_work_without_a_proton_log(self):
        self.manifest('"228983" "228980" "228984" "228980" "228989" "228980"')
        findings, _ = self.scan()
        self.assertEqual({f['component_id'] for f in findings}, {'vcrun2010', 'vcrun2012', 'vcrun2022'})
        self.assertTrue(all(f['source'] == 'steam-depot' and '不代表' in f['confidence'] for f in findings))

    def test_wrong_manifest_appid_is_ignored(self):
        self.manifest('"228983" "228980"')
        path = self.library / 'appmanifest_42.acf'
        path.write_text(path.read_text().replace('"appid" "42"', '"appid" "43"'))
        self.assertEqual(self.scan()[0], [])

    def test_generic_directx_depot_does_not_guess_specific_dll(self):
        self.manifest('"228990" "228980"')
        findings, _ = self.scan()
        self.assertEqual(findings[0]['component_id'], '')
        self.assertIn('DirectX', findings[0]['component'])

    def test_versioned_and_nested_install_scripts(self):
        self.file('installscript_42.vdf', '"InstallScript" { "Run Process" { "VC" { "process 1" "%INSTALLDIR%/redist/vcredist/2012/vcredist_x86.exe" } } }')
        self.file('_CommonRedist/installscript.vdf', '"InstallScript" { "Run Process" { "VC" { "process 1" "vcredist/2010/vcredist_x64.exe" } } }')
        findings, scan = self.scan()
        self.assertEqual({f['component_id'] for f in findings}, {'vcrun2010', 'vcrun2012'})
        self.assertEqual(len(scan['scripts']), 2)

    def test_duplicate_run_process_blocks_preserved(self):
        source = '"InstallScript" { "Run Process" { "VC" { "process 1" "vcredist/2010/a.exe" } } "Run Process" { "VC" { "process 1" "vcredist/2012/b.exe" } } }'
        self.assertEqual(script_processes(source), ['vcredist/2010/a.exe', 'vcredist/2012/b.exe'])

    def test_comments_registry_and_command_arguments_do_not_become_processes(self):
        source = '// "Run Process" { "x" { "process 1" "evil.exe" } }\n"InstallScript" { "Registry" { "process 1" "evil.exe" } "Run Process" { "VC" { "process 1" "vcredist/2013/a.exe" "command 1" "vcredist/2010/b.exe" } } }'
        self.assertEqual(script_processes(source), ['vcredist/2013/a.exe'])

    def test_malformed_install_script_is_visible_but_not_fatal(self):
        self.file('installscript.vdf', '"InstallScript" { "Run Process" {')
        findings, scan = self.scan()
        self.assertEqual(findings, [])
        self.assertTrue(any('格式无效' in w for w in scan['warnings']))

    def test_oversized_install_script_is_not_read(self):
        self.file('installscript.vdf', 'x' * (256 * 1024 + 1))
        findings, scan = self.scan()
        self.assertEqual(findings, [])
        self.assertTrue(scan['truncated'])
        self.assertEqual(scan['scripts'], [])

    def test_installer_version_unknown_is_never_guessed_as_latest(self):
        self.assertEqual(installer_components('redist/vc_redist.x64.exe'), ['vc-unknown'])
        self.file('redist/vc_redist.x64.exe')
        findings, _ = self.scan()
        self.assertEqual(findings[0]['component_id'], '')

    def test_bundled_and_already_shipped_files_are_distinct(self):
        self.file('_CommonRedist/vcredist/2013/vcredist_x64.exe')
        self.file('bin/msvcr120.dll')
        findings, _ = self.scan()
        self.assertEqual({f['source'] for f in findings}, {'bundled-installer', 'shipped-dll'})
        self.assertTrue(all('不代表' in f['confidence'] for f in findings))

    def test_dxvk_anticheat_and_managed_directories_are_skipped(self):
        for directory in ['dxvk', 'vkd3d', 'EasyAntiCheat', 'game_Data/Managed']:
            self.file(directory + '/msvcr120.dll')
        self.assertEqual(self.scan()[0], [])

    def test_file_and_directory_symlinks_are_not_followed(self):
        outside = self.root / 'outside'
        outside.mkdir()
        (outside / 'msvcr120.dll').write_text('private')
        (self.folder / 'redist').symlink_to(outside, target_is_directory=True)
        (self.folder / 'msvcr120.dll').symlink_to(outside / 'msvcr120.dll')
        self.assertEqual(self.scan()[0], [])

    def test_symlink_install_root_is_rejected(self):
        alias = self.library / 'common/Alias'
        alias.symlink_to(self.folder, target_is_directory=True)
        game = {**self.game, 'install_dir': str(alias)}
        self.file('msvcr120.dll')
        findings, scan = inspect_dependencies(game, [])
        self.assertEqual(findings, [])
        self.assertTrue(scan['warnings'])

    def test_traversal_install_directory_is_rejected(self):
        game = {**self.game, 'install_dir': str(self.folder / '../../secret')}
        findings, scan = inspect_dependencies(game, [])
        self.assertEqual(findings, [])
        self.assertTrue(scan['warnings'])

    def test_entry_budget_is_reported(self):
        for n in range(5):
            self.file(str(n) + '.txt')
        with patch('armada_compat.dependencies.MAX_ENTRIES', 2):
            _, scan = self.scan()
        self.assertEqual(scan['entries'], 2)
        self.assertTrue(scan['truncated'])
        self.assertTrue(scan['warnings'])

    def test_time_budget_is_reported(self):
        self.file('msvcr120.dll')
        with patch('armada_compat.dependencies.time.monotonic', side_effect=[0, 2]):
            findings, scan = self.scan()
        self.assertEqual(findings, [])
        self.assertTrue(scan['truncated'])

    def test_diagnostic_never_writes_any_inspected_file(self):
        self.manifest('"228983" "228980"')
        self.file('installscript.vdf', '"InstallScript" {}')
        self.file('msvcr120.dll', 'unchanged')
        paths = [p for p in self.library.rglob('*') if p.is_file()]
        before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        self.scan('not found msvcp110.dll')
        after = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        self.assertEqual(before, after)
        self.assertFalse((self.folder / '.armada-compat-components').exists())

    def test_full_diagnostic_returns_evidence_timestamp_and_safe_raw_script(self):
        self.manifest('"228983" "228980"')
        self.file('installscript_42.vdf', '"InstallScript" {}')
        steam = Steam(self.library.parent)
        with patch.object(steam, 'proton_logs', return_value=[]):
            result = steam.diagnostic('42')
        self.assertTrue(result['diagnosed_at'])
        self.assertEqual(result['runtime_findings'][0]['source'], 'steam-depot')
        self.assertEqual(result['installscript'], '"InstallScript" {}')
        json.dumps(result)

    def test_multiple_prefixes_are_not_silently_selected(self):
        second = self.root / 'other/steamapps'
        for library in [self.library, second]:
            prefix = library / 'compatdata/42/pfx'
            prefix.mkdir(parents=True)
            (prefix / 'winetricks.log').write_text('vcrun2013')
        steam = Steam(self.library.parent)
        with patch.object(steam, 'libraries', return_value=[self.library, second]):
            result = steam.diagnostic('42')
        self.assertEqual(result['prefix'], '')
        self.assertEqual(len(result['prefix_candidates']), 2)
        self.assertEqual(result['winetricks_records'], [])
        self.assertTrue(any('多个' in n for n in result['notes']))


if __name__ == '__main__':
    unittest.main()