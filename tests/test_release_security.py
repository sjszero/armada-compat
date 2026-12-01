"""Release gate: real multiprocess locks, atomic failures, privacy and hostile paths."""
import json
import multiprocessing as mp
import os
from pathlib import Path
import stat
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from test_core import Fixture
from armada_compat import common
from armada_compat.logs import Redactor, export_bundle, export_summary, protect_exports
from armada_compat.memory import Memory


def increment(path, count):
    for _ in range(count):
        def change(value):
            n=value.get('count',0)
            time.sleep(.001)
            value['count']=n+1
        common.update_state(Path(path),change)


class StateSecurity(Fixture):
    def test_multiprocess_read_modify_write_has_no_lost_updates(self):
        path=self.data/'counter.json'
        context=mp.get_context('spawn')
        workers=[context.Process(target=increment,args=(str(path),20)) for _ in range(4)]
        for worker in workers:worker.start()
        for worker in workers:
            worker.join(15)
            if worker.is_alive():worker.terminate();worker.join();self.fail('flock worker hung')
            self.assertEqual(worker.exitcode,0)
        self.assertEqual(common.read_state(path),{'count':80})
        self.assertEqual(json.loads(path.read_text())['schema_version'],1)
        self.assertEqual(stat.S_IMODE(path.stat().st_mode),0o600)

    def test_v0_migration_is_lazy_and_future_version_is_preserved(self):
        path=self.data/'migration.json';common.atomic_json(path,{'auto_enabled':True})
        before=path.read_bytes();self.assertEqual(common.read_state(path),{'auto_enabled':True})
        self.assertEqual(path.read_bytes(),before)
        common.update_state(path,lambda state:state.update(auto_enabled=False))
        self.assertEqual(json.loads(path.read_text()),{'auto_enabled':False,'schema_version':1})
        for version in [99,True,'1',None]:
            common.atomic_json(path,{'schema_version':version,'keep':'safe'})
            before=path.read_bytes()
            with self.assertRaisesRegex(ValueError,'STATE_SCHEMA'):common.update_state(path,lambda state:state.clear())
            self.assertEqual(path.read_bytes(),before)

    def test_corrupt_state_is_not_reset(self):
        self.data.mkdir(exist_ok=True);path=self.data/'bad.json';path.write_text('{bad')
        with self.assertRaises(ValueError):common.update_state(path,lambda state:state.update(ok=True))
        self.assertEqual(path.read_text(),'{bad')

    def test_lockfile_symlink_and_hardlink_are_rejected(self):
        self.data.mkdir(exist_ok=True);victim=self.data/'victim';victim.write_text('safe')
        path=self.data/'target.json';lock=self.data/'.target.json.lock';lock.symlink_to(victim)
        with self.assertRaises(OSError):common.atomic_json(path,{'bad':1})
        lock.unlink();os.link(victim,lock)
        with self.assertRaises(ValueError):common.atomic_json(path,{'bad':1})
        self.assertEqual(victim.read_text(),'safe');self.assertFalse(path.exists())

    def test_target_symlink_hardlink_fifo_are_rejected(self):
        self.data.mkdir(exist_ok=True);victim=self.data/'victim';victim.write_text('safe')
        path=self.data/'target.json'
        path.symlink_to(victim)
        with self.assertRaises(ValueError):common.atomic_json(path,{'bad':1})
        path.unlink();os.link(victim,path)
        with self.assertRaises(ValueError):common.atomic_json(path,{'bad':1})
        path.unlink();os.mkfifo(path)
        with self.assertRaises(ValueError):common.atomic_json(path,{'bad':1})
        self.assertEqual(victim.read_text(),'safe')

    def test_atomic_replace_failure_keeps_original_and_cleans_temporary(self):
        path=self.data/'state.json';common.atomic_json(path,{'before':1})
        with patch('armada_compat.common.os.replace',side_effect=OSError('disk error')):
            with self.assertRaises(OSError):common.atomic_json(path,{'after':1})
        self.assertEqual(common.read_object(path),{'before':1})
        self.assertEqual(list(self.data.glob('.state-*')),[])

    def test_external_conflict_is_rejected_and_metadata_is_preserved(self):
        path=self.data/'state.json';common.atomic_json(path,{'other':1});path.chmod(0o640)
        with self.assertRaisesRegex(ValueError,'刚被其他程序修改'):
            common.atomic_json(path,{'ours':1},original={},preserve=True)
        common.atomic_json(path,{'ours':1},original={'other':1},preserve=True)
        self.assertEqual(stat.S_IMODE(path.stat().st_mode),0o640)

    def test_permission_probe_failure_latches_pause_before_any_reclaim(self):
        m=Memory(self.steam,self.data);m.set_auto_enabled(True)
        denied={'permission':{'allowed':False,'reason':'Operation not permitted (1)'}}
        with patch.object(m,'snapshot',return_value=denied),patch.object(m,'_reclaim') as reclaim:
            m.automatic_tick();self.assertIn('not permitted',m.auto_error)
            m.automatic_tick();reclaim.assert_not_called()
        m.set_auto_enabled(True);self.assertEqual(m.auto_error,'')

    def test_unknown_memory_schema_disables_without_overwriting(self):
        path=self.data/'memory-settings.json';common.atomic_json(path,{'schema_version':55,'auto_enabled':True})
        before=path.read_bytes();m=Memory(self.steam,self.data)
        self.assertFalse(m.auto_enabled);self.assertIn('STATE_SCHEMA',m.auto_error)
        with self.assertRaisesRegex(ValueError,'STATE_SCHEMA'):m.set_auto_enabled(True)
        self.assertEqual(before,path.read_bytes())


class PrivateExports(Fixture):
    def bundle(self,minimal=False):
        return export_bundle(self.steam,SimpleNamespace(snapshot=lambda:{'processes':[{'cmdline':'SECRET_COMMAND'}]}),self.tools,self.data,'42',minimal=minimal)

    def test_permissions_and_existing_export_migration(self):
        result=self.bundle();path=Path(result['path'])
        self.assertEqual(stat.S_IMODE(path.stat().st_mode),0o600)
        self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode),0o700)
        path.chmod(0o644);protect_exports(self.data)
        self.assertEqual(stat.S_IMODE(path.stat().st_mode),0o600)

    def test_minimal_bundle_never_reads_memory_or_raw_logs(self):
        import zipfile
        with patch.object(self.steam,'proton_logs',side_effect=AssertionError('raw logs read')):
            result=export_bundle(self.steam,SimpleNamespace(snapshot=lambda:(_ for _ in ()).throw(AssertionError('memory read'))),self.tools,self.data,'42',minimal=True)
        with zipfile.ZipFile(result['path']) as bundle:
            self.assertNotIn('system/memory.json',bundle.namelist())
            self.assertFalse(any(n.startswith('steam/') or n.endswith('.log') for n in bundle.namelist()))
            self.assertNotIn('launch_options',bundle.read('game/diagnostic.json').decode())
        summary=export_summary(self.data,Path(result['path']).name)
        self.assertEqual(summary['mode'],'minimal');self.assertGreater(len(summary['files']),2)

    def test_exports_directory_symlink_does_not_write_outside(self):
        self.data.mkdir(exist_ok=True);outside=self.data/'outside';outside.mkdir()
        (self.data/'exports').symlink_to(outside,target_is_directory=True)
        with self.assertRaises((OSError,ValueError)):self.bundle()
        self.assertEqual(list(outside.iterdir()),[])

    def test_preview_rejects_path_and_symlink(self):
        for name in ['../secret','/etc/passwd','foo.zip']:
            with self.assertRaises(ValueError):export_summary(self.data,name)
        result=self.bundle();path=Path(result['path']);target=self.data/'victim';target.write_text('safe')
        path.unlink();path.symlink_to(target)
        with self.assertRaises((OSError,ValueError)):export_summary(self.data,path.name)
        protect_exports(self.data);self.assertEqual(stat.S_IMODE(target.stat().st_mode),0o644)


class Redaction(Fixture):
    def test_sensitive_forms_are_removed(self):
        scrub=Redactor(self.steam).scrub
        samples=[
            ('Bearer bearer_secret','bearer_secret'),
            ('Authorization: Basic YmFzaWNfc2VjcmV0','YmFzaWNfc2VjcmV0'),
            ('Cookie: first=one_secret; second=two_secret','two_secret'),
            ('--password cli_secret --foo=1','cli_secret'),
            ('{"access_token":"json_secret"}','json_secret'),
            ("password='space secret'",'space secret'),
            ('https://user:pass_secret@example.org/path?key=query_secret','pass_secret'),
            ('https://example.org/path?key=query_secret','query_secret'),
            ('account=76561198012345678','76561198012345678'),
            ('mail=test@example.com','test@example.com'),
            ('ip=192.168.42.99','192.168.42.99'),
            ('ipv6=2001:db8::1234','2001:db8::1234'),
            ('mac=ab:cd:ef:12:34:56','ab:cd:ef:12:34:56'),
            ('/home/private-user/game','private-user'),
        ]
        for source,secret in samples:
            with self.subTest(source=source):self.assertNotIn(secret,scrub(source))

    def test_useful_diagnostic_and_invalid_ip_survive(self):
        value='err:module msvcp140.dll not found; pid=42 error=13 version=999.999.999.999'
        self.assertEqual(Redactor(self.steam).scrub(value),value)
