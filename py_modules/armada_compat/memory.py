"""Observe Steam CPU/PSS and reclaim idle renderer pages with explicit, bounded policies."""
import ctypes
import errno
import os
import re
import threading
import time
from pathlib import Path
from .common import state_json as atomic_json, beneath, read_state, text
from .memory_policy import anonymous_regions, automatic_decision, process_role, stat_fields, MAX_CPU_PERCENT

MIB=1024**2


def counters(source):
    result={}
    for line in source.splitlines():
        parts=line.replace(':',' ').split()
        if len(parts)>1 and parts[1].isdigit():result[parts[0]]=int(parts[1])
    return result


def pressure(source):
    result={}
    for line in source.splitlines():
        parts=line.split()
        if parts:
            result[parts[0]]={k:float(v) for k,v in (part.split('=',1) for part in parts[1:] if '=' in part)}
    return result


def process_start(pid):
    value=text(f'/proc/{pid}/stat',8192)
    return value[value.rfind(')')+2:].split()[19]


class Memory:
    def __init__(self, steam, data=None):
        self.steam=steam
        self.enabled=False
        self.last_action=0
        self.last_sample=None
        self.last_result=None
        self.reclaim_history=[]
        self.lock=threading.RLock()
        self.settings=Path(data)/'memory-settings.json' if data else None
        settings_error=''
        try:
            self.auto_enabled=bool(self.settings and read_state(self.settings).get('auto_enabled') is True)
        except ValueError as error:
            self.auto_enabled=False;settings_error=str(error)
        self.auto_note='等待策略采样' if self.auto_enabled else '自动回收已关闭'
        self.auto_error=settings_error
        self.stopping=False
        self.cpu_samples={}
        self.cursors={}
        self.cached=None
        self.startup_session=None
        self.startup_submitted=0
        self.inaccessible=0
        self.libc=ctypes.CDLL(None,use_errno=True)
        self.supported=hasattr(self.libc,'process_madvise') and hasattr(os,'pidfd_open')
        if self.supported:
            self.libc.process_madvise.argtypes=[ctypes.c_int,ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int,ctypes.c_uint]
            self.libc.process_madvise.restype=ctypes.c_ssize_t

    def permission_probe(self):
        if not self.supported:return {'allowed':False,'reason':'内核或 libc 缺少回收接口'}
        fd=None
        try:
            fd=os.pidfd_open(os.getpid(),0)
            ctypes.set_errno(0)
            result=self.libc.process_madvise(fd,None,0,21,0)
            code=ctypes.get_errno()
            if result<0:return {'allowed':False,'reason':f'{os.strerror(code)} ({code})；当前进程不能使用 PAGEOUT'}
            return {'allowed':True,'reason':'零页面权限探测通过；目标进程仍可能被内核拒绝'}
        except OSError as error:return {'allowed':False,'reason':str(error)}
        finally:
            if fd is not None:os.close(fd)

    def processes(self):
        with self.lock:
            result=[];samples={};self.inaccessible=0
            now=time.monotonic();hz=os.sysconf('SC_CLK_TCK')
            boot=time.clock_gettime(time.CLOCK_BOOTTIME)
            for p in Path('/proc').iterdir():
                if not p.name.isdigit():continue
                try:
                    exe=Path(os.readlink(p/'exe'))
                    if exe.name not in ['steam','steamwebhelper'] or not beneath(exe,self.steam.root):continue
                    stat=stat_fields(text(p/'stat',8192));key=(int(p.name),stat['start'])
                    old=self.cpu_samples.get(key);cpu=None;faults=0
                    if old and now-old[0]>=1:
                        cpu=round(max(0,(stat['ticks']-old[1])/hz/(now-old[0])*100),1)
                        faults=round(max(0,(stat['major_faults']-old[2])/(now-old[0])),1)
                    elif old:cpu,faults=old[3:5]
                    samples[key]=(now,stat['ticks'],stat['major_faults'],cpu,faults) if not old or now-old[0]>=1 else old
                    info=counters(text(p/'status',16384))
                    pss=counters(text(p/'smaps_rollup',16384)).get('Pss')
                    command=text(p/'cmdline',16384).replace(chr(0),' ')
                    threads=[text(t/'comm',128).strip() for t in list((p/'task').iterdir())[:256]] if exe.name=='steamwebhelper' else []
                    if process_start(p.name)!=stat['start']:continue
                    result.append({'pid':int(p.name),'name':exe.name,'exe':str(exe),
                        'start':stat['start'],'rss_mib':round(info.get('VmRSS',0)/1024,1),
                        'swap_mib':round(info.get('VmSwap',0)/1024,1),
                        'pss_mib':round(pss/1024,1) if pss is not None else None,
                        'cpu_percent':cpu,'major_faults_s':faults,'nice':stat['nice'],
                        'age_s':round(max(0,boot-int(stat['start'])/hz),1),
                        'role':process_role(exe.name,command,threads)})
                except (OSError,IndexError,ValueError):
                    if text(p/'comm',256).strip() in ['steam','steamwebhelper']:self.inaccessible+=1
            self.cpu_samples=samples
            active=set(samples);self.cursors={key:value for key,value in self.cursors.items() if key in active}
            return sorted(result,key=lambda p:p['rss_mib'],reverse=True)

    def snapshot(self):
        with self.lock:
            if self.cached and time.monotonic()-self.cached[0]<2:return self.cached[1]
            result=self._snapshot()
            self.cached=(time.monotonic(),result)
            return result

    def _snapshot(self):
        mem=counters(text('/proc/meminfo'))
        now=time.monotonic();available=mem.get('MemAvailable',0)/1024
        rate=0
        if self.last_sample:
            elapsed=now-self.last_sample[0]
            if elapsed>0:rate=max(0,(self.last_sample[1]-available)/elapsed)
        self.last_sample=(now,available)
        total=mem.get('MemTotal',0)/1024
        floor=max(640,min(1280,total/8))
        psi=pressure(text('/proc/pressure/memory'))
        zram=[]
        for device in Path('/sys/block').glob('zram*'):
            stats=text(device/'mm_stat',8192).split()
            if len(stats)<3:continue
            original,compressed,resident=map(int,stats[:3])
            zram.append({'name':device.name,'original_mib':round(original/MIB,1),
                'resident_mib':round(resident/MIB,1),
                'compression_ratio':round(original/compressed,2) if compressed else 0})
        procs=self.processes()
        permission=self.permission_probe()
        pss=[p['pss_mib'] for p in procs if p['pss_mib'] is not None]
        cgroups=[]
        for line in text('/proc/self/cgroup',8192).splitlines():
            if line.startswith('0::'):
                relative=line.split('::',1)[1].lstrip('/')
                base=Path('/sys/fs/cgroup')/relative
                if beneath(base,Path('/sys/fs/cgroup')):
                    cgroups.append({'current':text(base/'memory.current',128).strip(),
                        'max':text(base/'memory.max',128).strip(),
                        'note':'这是插件进程所在 cgroup，未必包含全部 Steam/游戏进程'})
        clients=[p for p in procs if p['name']=='steam']
        session=tuple(sorted((p['pid'],p['start']) for p in clients))
        if session!=self.startup_session:
            self.startup_session=session;self.startup_submitted=0
        cpu=[p['cpu_percent'] for p in procs]
        if self.last_result and 'pss_after_mib' not in self.last_result and now-self.last_result.get('_at',now)>=10:
            after=sum(pss) if pss and len(pss)==len(procs) else None
            before=self.last_result.get('pss_before_mib')
            self.last_result={**self.last_result,'pss_after_mib':round(after,1) if after is not None else None,
                'observed_pss_drop_mib':round(before-after,1) if before is not None and after is not None else None}
        if self.reclaim_history and self.last_result:
            self.reclaim_history[-1]=self.last_result
        return {'total_mib':round(total,1),'available_mib':round(available,1),
            'steam_age_s':min((p['age_s'] for p in clients),default=None),
            'steam_cpu_percent':round(sum(cpu),1) if cpu and all(n is not None for n in cpu) else None,
            'cpu_pressure':pressure(text('/proc/pressure/cpu')),'io_pressure':pressure(text('/proc/pressure/io')),
            'decline_mib_s':round(rate,2),'floor_mib':round(floor,1),
            'target_mib':round(min(total,floor+min(rate*10,1024)),1),
            'psi':psi,'swap_total_mib':round(mem.get('SwapTotal',0)/1024,1),
            'swap_free_mib':round(mem.get('SwapFree',0)/1024,1),
            'zram':zram,'processes':procs,'steam_rss_mib':round(sum(p['rss_mib'] for p in procs),1),
            'steam_pss_mib':round(sum(pss),1) if len(pss)==len(procs) and procs else None,
            'enabled':self.enabled,'api_present':self.supported,'permission':permission,
            'inaccessible_processes':self.inaccessible,'last_result':self.last_result,'reclaim_history':list(self.reclaim_history),
            'cgroups':cgroups, 'mode':'adaptive' if self.auto_enabled else 'manual-only',
            'auto_enabled':self.auto_enabled,'auto_note':self.auto_note,'auto_error':self.auto_error,
            'startup_submitted_mib':round(self.startup_submitted,1),
            'note':'CPU 100% 表示一个逻辑核心。RSS 含共享页重复计数，优先参考 PSS；内核接受建议范围不等于实际释放量。'}

    def set_enabled(self, enabled):
        if not isinstance(enabled,bool):raise ValueError('enabled 必须为布尔值')
        with self.lock:self.enabled=enabled;self.cached=None
        return {'enabled':self.enabled}

    def set_auto_enabled(self,enabled):
        if not isinstance(enabled,bool):raise ValueError('enabled 必须为布尔值')
        with self.lock:
            if self.settings:
                read_state(self.settings)
                atomic_json(self.settings,{'auto_enabled':enabled})
            self.auto_enabled=enabled;self.auto_error='';self.cached=None
            self.auto_note='等待策略采样' if enabled else '自动回收已关闭'
            return {'auto_enabled':enabled}

    def stop(self):
        with self.lock:self.stopping=True;self.enabled=False

    def automatic_tick(self):
        with self.lock:
            if self.stopping or not self.auto_enabled:return
            snapshot=self.snapshot()
            if self.auto_error:return
            if not snapshot['permission']['allowed']:
                self.auto_error=snapshot['permission']['reason']
                self.auto_note='自动回收已暂停；关闭再开启可重试'
                self.cached=None
                return
            trigger,note=automatic_decision(snapshot,self.startup_submitted,self.last_action,time.monotonic())
            self.auto_note=note;self.cached=None
            if not trigger:return
            try:
                result=self._reclaim(snapshot,trigger)
                if result['errors']:self.auto_error='；'.join(result['errors'])
                self.auto_note=result['note'] if not result['pids'] else note
            except Exception as error:
                self.auto_error=str(error);self.auto_note='自动回收已暂停；关闭再开启可重试'

    def reclaim(self):
        with self.lock:
            if not self.enabled:raise ValueError('请先开启实验性手动回收开关')
            if time.monotonic()-self.last_action<30:raise ValueError('两次回收至少间隔 30 秒')
            return self._reclaim(self.snapshot(),'manual')

    def _reclaim(self,snapshot,trigger):
        if self.stopping:raise RuntimeError('插件正在卸载')
        if not self.supported:raise RuntimeError('系统没有 process_madvise / pidfd_open 接口')
        permission=self.permission_probe()
        if not permission['allowed']:raise RuntimeError(permission['reason'])
        if snapshot['swap_free_mib']<256:raise RuntimeError('交换空间不足 256 MiB，暂停匿名页回收')
        self.last_action=time.monotonic();budget=64*MIB
        if trigger=='startup':budget=min(budget,max(0,int((256-self.startup_submitted)*MIB)))
        submitted=0;errors=[];touched=[];skipped=[]
        class IOVec(ctypes.Structure):
            _fields_=[('base',ctypes.c_void_p),('length',ctypes.c_size_t)]
        for proc in snapshot['processes']:
            if budget<=0 or self.stopping:break
            if proc['name']!='steamwebhelper' or proc.get('role')!='renderer':continue
            pid=proc['pid'];fd=None
            if proc.get('cpu_percent') is None or proc['cpu_percent']>MAX_CPU_PERCENT or proc.get('major_faults_s',0)>4:
                skipped.append(f'pid {pid} 正在忙碌或等待 CPU 采样');continue
            try:
                fd=os.pidfd_open(pid,0)
                if process_start(pid)!=proc['start']:continue
                exe=Path(os.readlink(f'/proc/{pid}/exe'))
                if str(exe)!=proc['exe'] or not beneath(exe,self.steam.root):continue
                key=(pid,proc['start'])
                ranges=anonymous_regions(text(f'/proc/{pid}/smaps',16*MIB),budget,
                    allow_hot=trigger=='manual',cursor=self.cursors.get(key,0))
                if not ranges:
                    skipped.append(f'pid {pid} 暂无合适的冷匿名页');continue
                if self.stopping or process_start(pid)!=proc['start'] or os.readlink(f'/proc/{pid}/exe')!=str(exe):continue
                vectors=(IOVec*len(ranges))(*(IOVec(a,n) for a,n in ranges))
                ctypes.set_errno(0)
                count=self.libc.process_madvise(fd,vectors,len(ranges),21,0)
                if count<0:
                    code=ctypes.get_errno();errors.append(f'pid {pid}: {os.strerror(code)} ({code})')
                    if code in [errno.EPERM,errno.ENOSYS,errno.EACCES]:break
                elif count>0:
                    submitted+=count;budget-=count;touched.append(pid)
                    accepted=count
                    for address,length in ranges:
                        self.cursors[key]=address+min(length,accepted)
                        accepted-=length
                        if accepted<=0:break
            except (OSError,IndexError,ValueError) as error:errors.append(str(error))
            finally:
                if fd is not None:os.close(fd)
        if trigger=='startup':self.startup_submitted+=submitted/MIB
        result={'submitted_mib':round(submitted/MIB,1),'pids':touched,'errors':errors,'skipped':skipped,
            'trigger':trigger,'created_at':time.time(),'pss_before_mib':snapshot['steam_pss_mib'],'_at':time.monotonic(),
            'note':'已提交内核建议范围；约 10 秒后显示 Steam PSS 实测变化，该变化也包含 Steam 自身分配与释放。'}
        if not touched and not errors:result['note']='未提交回收：当前渲染进程忙碌、尚无 CPU 样本或没有合适的冷匿名页。'
        self.reclaim_history=(self.reclaim_history+[result])[-12:]
        self.last_result=result;self.cached=None
        return result
