import asyncio
import ctypes
import errno
import os
import unittest
from unittest.mock import Mock, patch

from test_core import Fixture
from armada_compat.memory import Memory, MIB
from armada_compat.memory_policy import anonymous_regions, automatic_decision, process_role, stat_fields
from main import Plugin


def region(start=0x100000,end=0x500000,perms='rw-p',inode=0,name='',rss=4096,referenced=0,locked=0,flags='rd wr mr mw me ac sd'):
    return (f'{start:x}-{end:x} {perms} 00000000 00:00 {inode} {name}\n'
        f'Rss: {rss} kB\nReferenced: {referenced} kB\nAnonymous: {rss} kB\nLocked: {locked} kB\nVmFlags: {flags}\n')


def snapshot():
    return {'steam_age_s':90,'available_mib':8000,'total_mib':15000,'target_mib':1500,
        'swap_free_mib':1000,'decline_mib_s':0,'psi':{'some':{'avg10':0}},
        'processes':[{'pid':42,'start':'123','name':'steamwebhelper','role':'renderer','exe':'/trusted/steamwebhelper',
            'cpu_percent':1,'major_faults_s':0,'rss_mib':512,'pss_mib':450}],
        'steam_pss_mib':700,'permission':{'allowed':True,'reason':'test probe'}}


class MappingPolicy(unittest.TestCase):
    def test_stat_with_spaces_and_closing_parens(self):
        fields=['0']*30
        for i,value in {9:'7',11:'100',12:'50',16:'-1',19:'12345'}.items():fields[i]=value
        self.assertEqual(stat_fields('42 (odd ) process name) '+' '.join(fields)),
            {'start':'12345','ticks':150,'major_faults':7,'nice':-1})

    def test_stale_zygote_command_gpu_and_renderer(self):
        self.assertEqual(process_role('steamwebhelper','--type=zygote',['GpuWatchdog','VizCompositorTh']),'gpu')
        self.assertEqual(process_role('steamwebhelper','--type=zygote',['Compositor','GpuMemoryThread']),'renderer')
        self.assertEqual(process_role('steamwebhelper','--type=utility --utility-sub-type=audio',[]),'utility')
        self.assertEqual(process_role('steam','',[]),'client')
        self.assertEqual(process_role('steamwebhelper','--type=zygote',[]),'zygote')

    def test_only_private_anon_unlocked_nonstack_is_allowed(self):
        variants=[{'perms':'rwxp'},{'perms':'rw-s'},{'inode':1},{'name':'[stack]'},
            {'name':'[anon:thread stack]'},{'name':'/file'},{'locked':4},{'flags':'rd wr lo'},
            {'flags':'rd wr io'},{'flags':'rd wr pf'},{'flags':'rd wr ht'}]
        for kwargs in variants:
            with self.subTest(kwargs=kwargs):self.assertEqual(anonymous_regions(region(**kwargs),MIB),[])
        for name in ['', '[heap]', '[anon:malloc]']:
            with self.subTest(name=name):self.assertEqual(anonymous_regions(region(name=name),MIB),[(0x100000,MIB)])

    def test_auto_skips_hot_manual_can_include_it(self):
        source=region(referenced=4096)
        self.assertEqual(anonymous_regions(source,MIB),[])
        self.assertEqual(anonymous_regions(source,MIB,allow_hot=True),[(0x100000,MIB)])

    def test_nonresident_mapping_does_not_consume_budget(self):
        self.assertEqual(anonymous_regions(region(rss=0),MIB),[])

    def test_budget_is_page_aligned_and_vector_count_is_bounded(self):
        self.assertEqual(anonymous_regions(region(),5000),[(0x100000,4096)])
        source=''.join(region(start=0x100000+i*0x10000,end=0x100000+i*0x10000+0x4000,rss=16) for i in range(100))
        result=anonymous_regions(source,64*MIB)
        self.assertEqual(len(result),64)
        self.assertLessEqual(sum(n for _,n in result),64*MIB)

    def test_cursor_continues_inside_large_mapping(self):
        self.assertEqual(anonymous_regions(region(),MIB,cursor=0x200000),[(0x200000,MIB)])


class AutomaticPolicy(unittest.TestCase):
    def decide(self,s,submitted=0,last=0,now=1000):return automatic_decision(s,submitted,last,now)[0]
    def test_startup_trim_and_total_cap(self):
        self.assertEqual(self.decide(snapshot()),'startup')
        self.assertIsNone(self.decide(snapshot(),submitted=256))
    def test_after_startup_reclaims_only_under_pressure(self):
        s=snapshot();s['steam_age_s']=301
        self.assertIsNone(self.decide(s))
        s['available_mib']=1000;self.assertEqual(self.decide(s),'pressure')
    def test_startup_cooldown_and_missing_client(self):
        for age in [None,0,59.9]:
            s=snapshot();s['steam_age_s']=age;self.assertIsNone(self.decide(s))
    def test_global_cooldown(self):self.assertIsNone(self.decide(snapshot(),last=950))
    def test_swap_cpu_io_and_allocation_pressure_gates(self):
        changes=[{'swap_free_mib':255},{'cpu_pressure':{'some':{'avg10':26}}},
            {'io_pressure':{'full':{'avg10':3}}},{'decline_mib_s':65}]
        for change in changes:
            s=snapshot();s.update(change)
            with self.subTest(change=change):self.assertIsNone(self.decide(s))
    def test_busy_missing_cpu_or_faulting_renderer_is_skipped(self):
        for change in [{'cpu_percent':None},{'cpu_percent':11},{'major_faults_s':5},{'role':'gpu'}]:
            s=snapshot();s['processes'][0].update(change)
            with self.subTest(change=change):self.assertIsNone(self.decide(s))
    def test_psi_trigger_requires_low_available_memory(self):
        s=snapshot();s['steam_age_s']=1000;s['psi']['some']['avg10']=2
        self.assertIsNone(self.decide(s));s['available_mib']=3000
        self.assertEqual(self.decide(s),'pressure')


class MemoryRuntime(Fixture):
    def memory(self):
        m=Memory(self.steam,self.data);m.supported=True
        m.libc=Mock();m.libc.process_madvise.return_value=MIB
        return m
    def test_persistent_auto_setting_and_manual_default(self):
        m=self.memory();self.assertFalse(m.auto_enabled);m.set_auto_enabled(True)
        reloaded=Memory(self.steam,self.data)
        self.assertTrue(reloaded.auto_enabled);self.assertFalse(reloaded.enabled)
        reloaded.stop();self.assertTrue(Memory(self.steam,self.data).auto_enabled)
        reloaded.set_auto_enabled(False);self.assertFalse(Memory(self.steam,self.data).auto_enabled)
        for value in ['yes',1,None]:
            with self.assertRaises(ValueError):m.set_auto_enabled(value)
    def test_disabled_tick_performs_no_scan(self):
        m=self.memory()
        with patch.object(m,'snapshot') as observe:m.automatic_tick();observe.assert_not_called()
    def test_snapshot_cache_avoids_repeated_smaps_scans(self):
        m=self.memory()
        with patch.object(m,'_snapshot',return_value={'sample':1}) as observe:
            self.assertEqual(m.snapshot(),m.snapshot());self.assertEqual(observe.call_count,1)
    def test_permission_failure_pauses_until_reenabled(self):
        m=self.memory();m.set_auto_enabled(True)
        with patch.object(m,'snapshot',return_value=snapshot()),patch.object(m,'_reclaim',side_effect=PermissionError('denied')) as reclaim:
            m.automatic_tick();m.automatic_tick();self.assertEqual(reclaim.call_count,1)
            self.assertIn('denied',m.auto_error)
            m.set_auto_enabled(True);m.automatic_tick();self.assertEqual(reclaim.call_count,2)
    def test_pid_reuse_never_reaches_pageout_and_closes_pidfd(self):
        m=self.memory()
        with patch.object(m,'permission_probe',return_value={'allowed':True}),patch('armada_compat.memory.os.pidfd_open',return_value=500),patch('armada_compat.memory.os.close') as close,patch('armada_compat.memory.process_start',return_value='999'):
            result=m._reclaim(snapshot(),'manual')
        m.libc.process_madvise.assert_not_called();close.assert_called_once_with(500)
        self.assertEqual(result['submitted_mib'],0)
    def test_busy_renderer_and_gpu_are_never_opened(self):
        m=self.memory();s=snapshot();s['processes'][0]['cpu_percent']=99
        s['processes'].append({**s['processes'][0],'pid':43,'role':'gpu','cpu_percent':0})
        with patch.object(m,'permission_probe',return_value={'allowed':True}),patch('armada_compat.memory.os.pidfd_open') as opened:
            m._reclaim(s,'manual');opened.assert_not_called()
    def test_partial_submission_moves_cursor_and_closes_pidfd(self):
        m=self.memory();s=snapshot();proc=s['processes'][0];proc['exe']=str(self.steam.root/'steamwebhelper')
        with patch.object(m,'permission_probe',return_value={'allowed':True}),patch('armada_compat.memory.os.pidfd_open',return_value=500),patch('armada_compat.memory.os.close') as close,patch('armada_compat.memory.process_start',return_value='123'),patch('armada_compat.memory.os.readlink',return_value=proc['exe']),patch('armada_compat.memory.beneath',return_value=True),patch('armada_compat.memory.anonymous_regions',return_value=[(0x100000,2*MIB)]):
            result=m._reclaim(s,'manual')
        self.assertEqual(result['submitted_mib'],1)
        self.assertEqual(m.cursors[(42,'123')],0x200000)
        close.assert_called_once_with(500)
    def test_kernel_failure_retains_error_and_closes_pidfd(self):
        m=self.memory();s=snapshot();proc=s['processes'][0];proc['exe']=str(self.steam.root/'steamwebhelper')
        m.libc.process_madvise.return_value=-1
        with patch.object(m,'permission_probe',return_value={'allowed':True}),patch('armada_compat.memory.os.pidfd_open',return_value=500),patch('armada_compat.memory.os.close') as close,patch('armada_compat.memory.process_start',return_value='123'),patch('armada_compat.memory.os.readlink',return_value=proc['exe']),patch('armada_compat.memory.beneath',return_value=True),patch('armada_compat.memory.anonymous_regions',return_value=[(0x100000,MIB)]),patch('armada_compat.memory.ctypes.get_errno',return_value=errno.EPERM):
            result=m._reclaim(s,'manual')
        self.assertTrue(result['errors']);self.assertEqual(result['submitted_mib'],0)
        close.assert_called_once_with(500)
    def test_worker_stops_without_clearing_saved_choice(self):
        async def run():
            plugin=Plugin();plugin.steam=self.steam;plugin.memory=self.memory();plugin.memory.set_auto_enabled(True)
            with patch.object(plugin.memory,'automatic_tick') as tick:
                await plugin._main();await asyncio.sleep(0.03);await plugin._unload()
            self.assertGreaterEqual(tick.call_count,1)
            self.assertTrue(plugin.memory_task.done());self.assertTrue(plugin.memory.stopping)
            self.assertTrue(Memory(self.steam,self.data).auto_enabled)
        asyncio.run(run())