"""Regression coverage for routing, added ARM64 sources and explicit repairs."""
import asyncio
import hashlib
import io
import json
import os
import shutil
import subprocess
import tarfile
import unittest
from pathlib import Path
from unittest.mock import patch
from test_core import Fixture
from armada_compat.tools import MIRROR_PROBE_BYTES, SOURCES, safe_extract
from armada_compat.memory import Memory
from main import Plugin

URL='https://github.com/CachyOS/proton-cachyos/releases/download/test/proton-arm64.tar.gz'
ROUTES=[{'id':'monlor','name':'gh.monlor.com','prefix':'https://gh.monlor.com/'},
        {'id':'github','name':'GitHub 直连','prefix':''}]

class Response(io.BytesIO):
 url=URL

class DownloadRoutes(Fixture):
 def test_sort_cache_and_refresh(self):
  speeds={'github':10,'monlor':300,'ghproxy':200,'ghfast':0}
  def probe(url,route):
   return dict(id=route['id'],name=route['name'],ok=bool(speeds[route['id']]),seconds=.5,bytes_per_second=speeds[route['id']])
  with patch.object(self.tools,'_probe_route',side_effect=probe) as mocked:
   self.assertEqual([r['id'] for r in self.tools.download_routes(URL)],['monlor','ghproxy','github','ghfast'])
   status=self.tools.mirror_status(URL)
   self.assertEqual(status['fastest'],'monlor');self.assertEqual(mocked.call_count,4)
   self.tools.mirror_status(URL,True);self.assertEqual(mocked.call_count,8)
 def test_all_failed_has_no_fastest(self):
  def probe(url,route):return dict(id=route['id'],name=route['name'],ok=False,seconds=None,bytes_per_second=0,error='offline')
  with patch.object(self.tools,'_probe_route',side_effect=probe):
   status=self.tools.mirror_status(URL)
  self.assertEqual(status['fastest'],'');self.assertEqual(len(status['routes']),4)
 def test_untrusted_urls_rejected_without_network(self):
  with patch('urllib.request.urlopen') as request:
   for url in ['http://github.com/CachyOS/proton-cachyos/releases/download/x/y','https://example.org/file',URL.replace('github.com/','github.com.evil/')]:
    with self.assertRaises(ValueError):self.tools.download_routes(url)
   request.assert_not_called()
 def test_probe_is_bounded_with_range_and_tls(self):
  class MeteredResponse(Response):
   received=0
   def read1(self,size=-1):
    block=super().read1(size);self.received+=len(block);return block
  response=MeteredResponse(b'x'*(MIRROR_PROBE_BYTES*2))
  with patch('urllib.request.urlopen',return_value=response) as request:
   result=self.tools._probe_route(URL,ROUTES[0])
  self.assertTrue(result['ok']);self.assertEqual(response.received,MIRROR_PROBE_BYTES)
  self.assertEqual(request.call_args.args[0].get_header('Range'),f'bytes=0-{MIRROR_PROBE_BYTES-1}')
  self.assertTrue(request.call_args.kwargs['context'].check_hostname)
 def test_probe_stops_reading_after_time_budget(self):
  response=Response(b'x'*(MIRROR_PROBE_BYTES*2))
  with patch.object(response,'read1',wraps=response.read1) as read,patch('urllib.request.urlopen',return_value=response),patch('armada_compat.tools.time.monotonic',side_effect=[0,0,9,9]):
   result=self.tools._probe_route(URL,ROUTES[0])
  self.assertTrue(result['ok']);self.assertEqual(read.call_count,1)
 def test_new_sources_filter_architecture(self):
  for source,accepted,rejected in [('cachyos','proton-cachyos-arm64.tar.gz','proton-cachyos-x86_64.tar.gz'),('protonarmv8','proton-armv8-proton-11.0-3.tar.zst','proton-armv8-proton-11.0-3.tar.zst.sha256')]:
   prefix=f"https://github.com/{SOURCES[source]['repo']}/releases/download/test/"
   assets=[dict(id=i,name=name,size=10,browser_download_url=prefix+name,digest='sha256:'+'a'*64) for i,name in enumerate([accepted,rejected],1)]
   with patch('armada_compat.tools.fetch',return_value=json.dumps([dict(tag_name='test',assets=assets)]).encode()):
    releases=self.tools.releases(source,True)
   self.assertEqual([r['name'] for r in releases],[accepted])

 def test_retired_source_receipts_remain_verifiable(self):
  from armada_compat.common import state_json
  for source in ('droiddeck','geproton'):
   tool=self.tools.target/source;tool.mkdir(parents=True)
   (tool/'compatibilitytool.vdf').write_text('"compatibilitytools" {"compat_tools" {"legacy-tool" {"display_name" "Legacy Proton"}}}')
   (tool/'proton').write_bytes(b'legacy launcher')
   ledger=self.tools.ledger()
   ledger[str(tool)]={'source':source,'tag':'legacy','files':{name:hashlib.sha256((tool/name).read_bytes()).hexdigest() for name in ('proton','compatibilitytool.vdf')},'links':{}}
   state_json(self.tools.receipts,ledger)
   self.assertEqual(self.tools.verify(str(tool))['integrity'],'verified')
  self.assertEqual({item['source'] for item in self.tools.inventory()},{'droiddeck','geproton'})
  self.assertTrue(all(item['managed'] for item in self.tools.inventory()))

class ZstdArchives(Fixture):
 @unittest.skipUnless(shutil.which('zstd'),'system zstd unavailable')
 def test_real_zstd_round_trip_and_modes(self):
  archive=self.archive();compressed=self.root/'sample.tar.zst'
  subprocess.run(['zstd','-q','-o',str(compressed),str(archive)],check=True)
  destination=self.root/'out';destination.mkdir()
  safe_extract(compressed,destination)
  self.assertEqual((destination/'tool/proton').read_bytes(),b'hello')
  self.assertEqual((destination/'tool/proton').stat().st_mode&0o7777,0o755)
 @unittest.skipUnless(shutil.which('zstd'),'system zstd unavailable')
 def test_zstd_traversal_rejected(self):
  archive=self.archive('../escape');compressed=self.root/'unsafe.tar.zst'
  subprocess.run(['zstd','-q','-o',str(compressed),str(archive)],check=True)
  destination=self.root/'out';destination.mkdir()
  with self.assertRaises((ValueError,tarfile.FilterError)):safe_extract(compressed,destination)
  self.assertFalse((self.root/'escape').exists())
 def test_zstd_missing_is_explicit(self):
  with patch('armada_compat.tools.shutil.which',return_value=None):
   with self.assertRaisesRegex(ValueError,'zstd'):safe_extract(self.root/'sample.tar.zst',self.root/'out')

class PermissionRepair(Fixture):
 def tool(self):
  root=self.tools.target/'external';root.mkdir(parents=True)
  (root/'compatibilitytool.vdf').write_text('"compatibilitytools" {"compat_tools" {"demo" {"display_name" "Demo"}}}')
  (root/'proton').write_bytes(b'unchanged');(root/'proton').chmod(0o777)
  (root/'nested').mkdir();(root/'nested').chmod(0o777);root.chmod(0o777)
  return root
 def test_removes_only_other_write_preserving_content_owner_and_group(self):
  root=self.tool();before=(root/'proton').stat()
  outside=self.root/'outside';outside.write_bytes(b'outside');outside.chmod(0o666)
  (root/'linked-file').symlink_to(outside);(root/'linked-dir').symlink_to(self.root,target_is_directory=True)
  os.mkfifo(root/'fifo');(root/'fifo').chmod(0o666)
  result=self.tools.repair_permissions(str(root))
  self.assertEqual(result['files_fixed'],1);self.assertEqual(result['directories_fixed'],2)
  self.assertEqual((root/'proton').read_bytes(),b'unchanged')
  self.assertEqual((root/'proton').stat().st_mode&0o777,0o775)
  self.assertEqual((root/'proton').stat().st_uid,before.st_uid)
  self.assertEqual(outside.stat().st_mode&0o777,0o666)
  self.assertEqual((root/'fifo').stat().st_mode&0o777,0o666)
  self.assertEqual(self.tools.repair_permissions(str(root))['files_fixed'],0)
 def test_root_symlink_and_outside_tool_rejected(self):
  root=self.tool();link=self.tools.target/'link';link.symlink_to(root,target_is_directory=True)
  with self.assertRaises(ValueError):self.tools.repair_permissions(str(link))
  with patch.object(self.tools,'inventory',return_value=[dict(id='outside',path=str(self.root),name='Outside')]):
   with self.assertRaises(ValueError):self.tools.repair_permissions('outside')
 def test_repair_rpc_and_tool_id(self):
  root=self.tool()
  async def run():
   plugin=Plugin();plugin.steam=self.steam;plugin.tools=self.tools;plugin.data=self.data;plugin.memory=Memory(self.steam)
   self.assertTrue((await plugin.start_job('repair',tool_id=str(root)))['ok'])
   await plugin.task
   self.assertEqual(plugin.job['status'],'done');self.assertEqual(plugin.job['tool_id'],str(root))
   self.assertEqual(plugin.job['result']['files_fixed'],1)
  asyncio.run(run())

class DownloadFallback(Fixture):
 def install(self,first,cancelled=lambda:False,preferred=''):
  archive=self.root/'release.tar.gz'
  definition=b'"compatibilitytools" {"compat_tools" {"original" {"display_name" "Demo"}}}'
  with tarfile.open(archive,'w:gz') as tf:
   for name,body in [('tool/proton',b'#!/bin/sh'),('tool/compatibilitytool.vdf',definition)]:
    member=tarfile.TarInfo(name);member.size=len(body);member.mode=0o755;tf.addfile(member,io.BytesIO(body))
  body=archive.read_bytes()
  release=dict(id='123',source='cachyos',tag='fallback-test',name='proton-arm64.tar.gz',size=len(body),url=URL,digest='sha256:'+hashlib.sha256(body).hexdigest())
  progress=[]
  responses=[first(body),Response(body)]
  with patch.object(self.tools,'releases',return_value=[release]),patch.object(self.tools,'download_routes',return_value=ROUTES),patch('urllib.request.urlopen',side_effect=responses) as request:
   result=self.tools.install('cachyos','123',lambda *args:progress.append(args),cancelled,preferred)
  return result,request,progress
 def test_network_error_switches_route(self):
  result,request,progress=self.install(lambda body:OSError('mirror offline'))
  self.assertEqual(request.call_count,2)
  self.assertTrue(Path(result['path']).is_dir())
  self.assertEqual(self.tools.verify(result['path'])['integrity'],'verified')
  self.assertEqual([p[3] for p in progress if len(p)==4 and p[1]==0],['gh.monlor.com','GitHub 直连'])
 def test_checksum_error_switches_route_and_resets_hashes(self):
  result,request,_=self.install(lambda body:Response(bytes([body[0]^1])+body[1:]))
  self.assertEqual(request.call_count,2);self.assertEqual(self.tools.verify(result['path'])['integrity'],'verified')
 def test_explicit_preferred_route_is_used_first(self):
  result,request,_=self.install(lambda body:Response(body),preferred='github')
  self.assertEqual(request.call_count,1);self.assertEqual(request.call_args.args[0].full_url,URL)
  self.assertTrue(Path(result['path']).is_dir())
 def test_unknown_preferred_route_rejected_without_network(self):
  with patch('urllib.request.urlopen') as request:
   with self.assertRaisesRegex(ValueError,'下载地址'):self.tools.install('cachyos','123',lambda *a:None,lambda:False,'attacker')
   request.assert_not_called()
 def test_cancellation_does_not_retry(self):
  with self.assertRaisesRegex(RuntimeError,'取消'):self.install(lambda body:Response(body),lambda:True)
  self.assertEqual(self.tools.inventory(),[])

if __name__=='__main__':unittest.main()