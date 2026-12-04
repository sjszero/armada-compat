import asyncio
import hashlib
import io
import json
import os
import struct
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'py_modules'),str(ROOT)]
from armada_compat.common import appid, atomic_json, read_json, vdf
from armada_compat.steam import Steam, binary_vdf
from armada_compat.tools import Tools, safe_extract
from armada_compat.logs import Redactor, export_bundle, export_history
from armada_compat.memory import Memory, pressure, process_start
from main import Plugin

class Fixture(unittest.TestCase):
 def setUp(self):
  test_root=ROOT/'.test-cache';test_root.mkdir(exist_ok=True)
  self.temp=tempfile.TemporaryDirectory(prefix='armada-tests-',dir=test_root)
  self.root=Path(self.temp.name)
  self.steamroot=self.root/'user'/'data'/'Steam'
  (self.steamroot/'steamapps').mkdir(parents=True)
  self.steam=Steam(self.steamroot)
  self.data=self.root/'state'
  self.tools=Tools(self.steam,self.data,self.root/'tools')
 def tearDown(self):self.temp.cleanup()
 def archive(self,name='tool/proton',body=b'hello',kind=tarfile.REGTYPE,link=''):
  path=self.root/'sample.tar'
  with tarfile.open(path,'w') as tf:
   info=tarfile.TarInfo(name);info.type=kind;info.linkname=link;info.mode=0o7777
   info.size=len(body) if kind==tarfile.REGTYPE else 0
   tf.addfile(info,io.BytesIO(body) if kind==tarfile.REGTYPE else None)
  return path

class Parsing(Fixture):
 def test_inline_nested_vdf(self):
  self.assertEqual(vdf('"root" { "path" "/a b" "nested" { "n" "1" } }')['root']['path'],'/a b')
 def test_comment_does_not_eat_next_line(self):
  self.assertEqual(vdf('// comment\n"key" "value"'),{'key':'value'})
 def test_escaped_quote(self):
  self.assertEqual(vdf(r'"key" "a\"b"')['key'],'a"b')
 def test_appid_rejects_path_and_zero(self):
  for bad in ['../12','0','-1','1;id','4294967296','1/2']:
   with self.assertRaises(ValueError):appid(bad)
 def test_appid_nonsteam_unsigned(self):self.assertEqual(appid('4294967295'),'4294967295')
 def test_binary_shortcut(self):
  data=b'\x00shortcuts\x00\x000\x00\x02appid\x00'+struct.pack('<I',4000000000)+b'\x01appname\x00Demo\x00\x08\x08\x08'
  obj,_=binary_vdf(data);self.assertEqual(obj['shortcuts']['0']['appid'],4000000000)
 def test_atomic_json(self):
  atomic_json(self.data/'state.json',{'ok':1});self.assertEqual(read_json(self.data/'state.json'),{'ok':1})
 def test_installed_games_and_mapping(self):
  (self.steamroot/'steamapps/appmanifest_42.acf').write_text('"AppState" {"appid" "42" "name" "Test" "installdir" "Demo"}')
  (self.steamroot/'config').mkdir()
  (self.steamroot/'config/config.vdf').write_text('"InstallConfigStore" { "CompatToolMapping" { "42" { "name" "my-proton" } } }')
  self.assertEqual(self.steam.games()[0]['name'],'Test')
  self.assertEqual(self.steam.diagnostic('42')['steam_tool'],'my-proton')
 def test_no_log_is_not_success(self):
  result=self.steam.diagnostic('42')
  self.assertFalse(result['runtime_findings']);self.assertTrue(any('不能证明' in s for s in result['notes']))
 def test_missing_library_requires_error_context(self):
  log=self.root/'steam-42.log';log.write_text('err:module:import_dll Library vcruntime140.dll not found')
  with patch.object(self.steam,'proton_logs',return_value=[log]):
   result=self.steam.diagnostic('42')
   self.assertEqual(result['runtime_findings'][0]['verb'],'vcrun2022')

class NetworkTLS(unittest.TestCase):
 def tearDown(self):
  from armada_compat.tools import tls_context
  tls_context.cache_clear()
 def test_frozen_python_loads_system_roots(self):
  import ssl
  from armada_compat.tools import tls_context
  tls_context.cache_clear()
  empty=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
  self.assertEqual(empty.cert_store_stats()['x509_ca'],0)
  with patch('armada_compat.tools.ssl.create_default_context',return_value=empty):
   context=tls_context()
  self.assertGreater(context.cert_store_stats()['x509_ca'],0)
  self.assertEqual(context.verify_mode,ssl.CERT_REQUIRED)
  self.assertTrue(context.check_hostname)
 def test_missing_trust_fails_closed(self):
  import ssl
  from armada_compat.tools import tls_context
  tls_context.cache_clear()
  with patch('armada_compat.tools.ssl.create_default_context',return_value=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)),patch('armada_compat.tools.Path.is_file',return_value=False):
   with self.assertRaisesRegex(RuntimeError,'CA'):tls_context()
 def test_metadata_request_passes_verified_context(self):
  from armada_compat.tools import tls_context,fetch
  context=tls_context()
  class Response(io.BytesIO):url='https://api.github.com/test'
  with patch('urllib.request.urlopen',return_value=Response(b'[]')) as request:
   self.assertEqual(fetch('https://api.github.com/test'),b'[]')
   self.assertIs(request.call_args.kwargs['context'],context)

class Archives(Fixture):
 def test_safe_regular_file_and_modes(self):
  archive=self.archive();destination=self.root/'out';destination.mkdir()
  safe_extract(archive,destination)
  self.assertEqual((destination/'tool/proton').read_bytes(),b'hello')
  self.assertEqual((destination/'tool/proton').stat().st_mode&0o7777,0o755)
 def test_traversal(self):
  archive=self.archive('../escape');destination=self.root/'out';destination.mkdir()
  with self.assertRaises((ValueError,tarfile.FilterError)):safe_extract(archive,destination)
 def test_absolute(self):
  archive=self.archive('/absolute');destination=self.root/'out';destination.mkdir()
  with self.assertRaises((ValueError,tarfile.FilterError)):safe_extract(archive,destination)
 def test_symlink_escape(self):
  archive=self.archive('bad',kind=tarfile.SYMTYPE,link='../../escape');destination=self.root/'out';destination.mkdir()
  with self.assertRaises((ValueError,tarfile.FilterError)):safe_extract(archive,destination)
 def test_device(self):
  archive=self.archive('device',kind=tarfile.CHRTYPE);destination=self.root/'out';destination.mkdir()
  with self.assertRaises((ValueError,tarfile.FilterError)):safe_extract(archive,destination)
 def test_missing_checksum_fails_closed(self):
  with self.assertRaises(ValueError):self.tools.expected_digest({'source':'cachyos','name':'test.tar.xz'})
 def test_api_sha256(self):
  self.assertEqual(self.tools.expected_digest({'digest':'sha256:'+'a'*64}),('sha256','a'*64))
 def install_fixture(self,corrupt=False,cancelled=False):
  archive=self.root/'release.tar.gz'
  definition=b'"compatibilitytools" {"compat_tools" {"original-tool" // Internal name of this tool\n {"display_name" "Test Proton"}}}'
  with tarfile.open(archive,'w:gz') as tf:
   for name,body in [('tool/proton',b'#!/bin/sh'),('tool/compatibilitytool.vdf',definition)]:
    member=tarfile.TarInfo(name);member.size=len(body);member.mode=0o755;tf.addfile(member,io.BytesIO(body))
  body=archive.read_bytes()
  release={'id':'123','source':'cachyos','tag':'test-v1','name':'proton-arm64.tar.gz','size':len(body),
   'url':'https://github.com/CachyOS/proton-cachyos/releases/download/test/proton-arm64.tar.gz',
   'digest':'sha256:'+('0'*64 if corrupt else hashlib.sha256(body).hexdigest())}
  self.tools.releases=lambda *args:[release]
  class Response(io.BytesIO):url=release['url']
  with patch('urllib.request.urlopen',side_effect=lambda *a,**k:Response(body)):
   return self.tools.install('cachyos','123',lambda *a:None,lambda:cancelled)
 def test_install_and_verify_end_to_end(self):
  result=self.install_fixture();self.assertTrue(Path(result['path']).is_dir())
  check=self.tools.verify(result['path']);self.assertEqual(check['integrity'],'verified')
  registration=self.tools.inventory()[0]['internal_names'];self.assertEqual(registration,['armada-cachyos-123'])
  (Path(result['path'])/'proton').write_text('changed')
  self.assertEqual(self.tools.verify(result['path'])['integrity'],'mismatch')
 def test_registration_preserves_inline_comment(self):
  result=self.install_fixture()
  self.assertIn('// Internal name of this tool',(Path(result['path'])/'compatibilitytool.vdf').read_text())
  self.assertEqual(self.tools.inventory()[0]['internal_names'],['armada-cachyos-123'])
 def test_bad_download_never_published(self):
  with self.assertRaises(ValueError):self.install_fixture(corrupt=True)
  self.assertEqual(self.tools.inventory(),[])
 def test_cancelled_download_never_published(self):
  with self.assertRaises(RuntimeError):self.install_fixture(cancelled=True)
  self.assertEqual(self.tools.inventory(),[])
 def test_corrupt_ledger_does_not_reset(self):
  self.data.mkdir();self.tools.receipts.write_text('broken')
  with self.assertRaises(ValueError):self.tools.inventory()
  self.assertEqual(self.tools.receipts.read_text(),'broken')
 def test_unknown_source(self):
  with self.assertRaises(ValueError):self.tools.releases('https://attacker.invalid')

class ExportHistory(Fixture):
 def test_generated_bundle_is_listed(self):
  result=export_bundle(self.steam,SimpleNamespace(snapshot=lambda:{}),self.tools,self.data,'42')
  history=export_history(self.data)
  self.assertEqual(len(history),1)
  self.assertEqual(history[0]['path'],result['path'])
  self.assertEqual(history[0]['appid'],'42')
  self.assertEqual(history[0]['bytes'],result['bytes'])
 def test_links_unrelated_files_and_directories_are_excluded(self):
  exports=self.data/'exports';exports.mkdir(parents=True)
  (exports/'other.zip').write_text('ignore')
  (exports/'armada-support-system-20260101-000000-link.zip').symlink_to('/etc/passwd')
  (exports/'armada-support-system-20260101-000000-directory.zip').mkdir()
  self.assertEqual(export_history(self.data),[])
 def test_recent_history_is_bounded_and_sorted(self):
  exports=self.data/'exports';exports.mkdir(parents=True)
  for i in range(12):
   f=exports/f'armada-support-system-20260101-000000-{i}.zip'
   f.write_bytes(b'x');os.utime(f,(100+i,100+i))
  history=export_history(self.data)
  self.assertEqual(len(history),8)
  self.assertTrue(history[0]['name'].endswith('-11.zip'))
  self.assertTrue(history[-1]['name'].endswith('-4.zip'))

class Privacy(Fixture):
 def test_redaction(self):
  value='token=Secret123 password=pass Bearer abc.def 192.168.10.2 person@example.org 76561198012345678 /home/Someone/test ab:cd:ef:01:23:45 https://site/?secret=foo'
  result=Redactor(self.steam).scrub(value)
  for secret in ['Secret123','password=pass','abc.def','192.168.10.2','person@example.org','76561198012345678','Someone','ab:cd:ef:01:23:45','secret=foo']:
   self.assertNotIn(secret,result)
 def test_json_secrets_preserve_json(self):
  source=json.dumps({'env':{'password':'private words','token':'secret'},'message':'ok'})
  result=Redactor(self.steam).scrub(source)
  self.assertEqual(json.loads(result)['env']['password'],'<REDACTED>')
  self.assertNotIn('secret',result)
 def test_ipv6(self):self.assertNotIn('2001:db8::1',Redactor(self.steam).scrub('addr 2001:db8::1 end'))
 def test_bundle_allowlist_and_manifest(self):
  logs=self.steamroot/'logs';logs.mkdir()
  (logs/'console-linux.txt').write_text('token=veryprivate\nlog')
  (logs/'loginusers.vdf').write_text('must_not_export')
  memory=SimpleNamespace(snapshot=lambda:{'available':1})
  result=export_bundle(self.steam,memory,self.tools,self.data,'42')
  with zipfile.ZipFile(result['path']) as z:
   self.assertIn('manifest.json',z.namelist());self.assertNotIn('steam/loginusers.vdf',z.namelist())
   for name in z.namelist():self.assertNotIn(b'veryprivate',z.read(name))
   manifest=json.loads(z.read('manifest.json'))
   for name,meta in manifest['files'].items():self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(),meta['sha256'])
 def test_symlink_log_is_excluded(self):
  logs=self.steamroot/'logs';logs.mkdir();(logs/'console-linux.txt').symlink_to('/etc/passwd')
  result=export_bundle(self.steam,SimpleNamespace(snapshot=lambda:{}),self.tools,self.data)
  with zipfile.ZipFile(result['path']) as z:self.assertNotIn('steam/console-linux.txt',z.namelist())

class MemoryTests(Fixture):
 def test_default_off_and_no_action(self):
  memory=Memory(self.steam);self.assertFalse(memory.enabled)
  with self.assertRaises(ValueError):memory.reclaim()
 def test_snapshot_real_system(self):
  snapshot=Memory(self.steam).snapshot();self.assertGreater(snapshot['total_mib'],0)
  self.assertEqual(snapshot['mode'],'manual-only')
 def test_pressure_parser(self):self.assertEqual(pressure('some avg10=1.2 total=100')['some']['avg10'],1.2)
 def test_start_time(self):self.assertTrue(process_start(os.getpid()).isdigit())
 def test_cooldown(self):
  import time
  memory=Memory(self.steam);memory.supported=True;memory.enabled=True;memory.last_action=time.monotonic()
  with self.assertRaises(ValueError):memory.reclaim()

class RpcTests(Fixture):
 def plugin(self):
  plugin=Plugin();plugin.steam=self.steam;plugin.data=self.data;plugin.tools=self.tools;plugin.memory=Memory(self.steam)
  return plugin
 def test_bootstrap_and_export_job(self):
  async def run():
   plugin=self.plugin();result=await plugin.get_bootstrap();self.assertTrue(result['ok'])
   result=await plugin.start_job('export',appid='42');self.assertTrue(result['ok'])
   await plugin.task;self.assertEqual(plugin.job['status'],'done');self.assertTrue(Path(plugin.job['result']['path']).is_file())
   result=await plugin.get_bootstrap();self.assertEqual(result['data']['build_state'],'release');self.assertEqual(result['data']['version'],'0.0.2')
   self.assertEqual(result['data']['exports'][0]['path'],plugin.job['result']['path'])
   await plugin._unload();self.assertFalse(plugin.memory.enabled)
  asyncio.run(run())
 def test_discovery_errors_are_rpc_results(self):
  async def run():
   plugin=Plugin()
   with patch('main.Steam',side_effect=RuntimeError('Steam missing')):
    result=await plugin.get_memory();self.assertFalse(result['ok']);self.assertIn('Steam missing',result['error'])
  asyncio.run(run())
 def test_bad_job_rejected(self):
  async def run():self.assertFalse((await self.plugin().start_job('shell'))['ok'])
  asyncio.run(run())
 def test_inflight_job_rejected(self):
  async def run():
   plugin=self.plugin();plugin.task=asyncio.create_task(asyncio.sleep(1))
   self.assertFalse((await plugin.start_job('export'))['ok']);plugin.task.cancel()
   try:await plugin.task
   except asyncio.CancelledError:pass
  asyncio.run(run())

if __name__=='__main__':unittest.main()