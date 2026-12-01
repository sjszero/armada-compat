"""Bounded Steam reclaim policy and anonymous mapping selection."""
import os

MIB=1024**2
PAGE_SIZE=os.sysconf('SC_PAGESIZE')
STARTUP_DELAY=60
STARTUP_WINDOW=300
STARTUP_BUDGET_MIB=256
AUTO_INTERVAL=60
MAX_CPU_PERCENT=10


def stat_fields(value):
    fields=value[value.rfind(')')+2:].split()
    return {'start':fields[19],'ticks':int(fields[11])+int(fields[12]),
        'major_faults':int(fields[9]),'nice':int(fields[16])}


def process_role(name,command,threads):
    if name=='steam':return 'client'
    # This Steam build leaves --type=zygote on forked GPU/render children.
    if any(t in threads for t in ['GpuWatchdog','VizCompositorTh']):return 'gpu'
    if '--type=gpu-process' in command:return 'gpu'
    if '--type=renderer' in command or 'Compositor' in threads:return 'renderer'
    if '--type=utility' in command:return 'utility'
    if '--type=zygote' in command:return 'zygote'
    return 'browser'


def anonymous_regions(source,budget,allow_hot=False,cursor=0):
    """Prefer unreferenced resident anonymous pages; never page out stacks or locked VMAs."""
    candidates=[]
    current=None
    def finish():
        if not current:return
        parts,stats=current
        if parts[1]!='rw-p' or parts[4]!='0':return
        name=parts[5] if len(parts)>5 else ''
        if name and name!='[heap]' and not name.startswith('[anon:'):return
        if 'stack' in name.lower():return
        if stats.get('Locked',0) or set(stats.get('VmFlags','').split())&{'lo','io','pf','ht'}:return
        resident=stats.get('Rss',0)
        if resident<16 or not stats.get('Anonymous',0):return
        ratio=stats.get('Referenced',resident)/resident
        if not allow_hot and ratio>0.5:return
        start,end=(int(n,16) for n in parts[0].split('-'))
        if start<cursor<end:
            candidates.append((ratio,cursor,end))
            candidates.append((ratio,start,cursor))
        else:candidates.append((ratio,start,end))
    for line in source.splitlines():
        parts=line.split(None,5)
        if len(parts)>=5 and '-' in parts[0] and ':' not in parts[0]:
            try:int(parts[0].split('-')[0],16)
            except ValueError:continue
            finish();current=(parts,{})
        elif current and ':' in line:
            key,value=line.split(':',1);words=value.split()
            if key=='VmFlags':current[1][key]=value.strip()
            elif words and words[0].isdigit():current[1][key]=int(words[0])
    finish()
    # Wrap only after moving through the process, instead of repeating its first VMA.
    candidates.sort(key=lambda item:(item[1]<cursor,item[0],item[1]))
    ranges=[];remaining=budget
    page=PAGE_SIZE
    for _,start,end in candidates:
        length=min(end-start,remaining)//page*page
        if not length:continue
        ranges.append((start,length));remaining-=length
        if remaining<page or len(ranges)>=64:break
    return ranges


def automatic_decision(snapshot,startup_submitted,last_action,now):
    if snapshot.get('steam_age_s') is None:return None,'等待 Steam 客户端'
    age=snapshot['steam_age_s']
    if age<STARTUP_DELAY:return None,f'启动冷却中，还需 {int(STARTUP_DELAY-age)} 秒'
    if last_action and now-last_action<AUTO_INTERVAL:return None,'回收冷却中（60 秒）'
    if snapshot['swap_free_mib']<256:return None,'交换空间不足，暂停回收'
    if snapshot.get('cpu_pressure',{}).get('some',{}).get('avg10',0)>25:return None,'CPU 压力较高，等待启动负载下降'
    if snapshot.get('io_pressure',{}).get('full',{}).get('avg10',0)>2:return None,'I/O 压力较高，暂停回收'
    if snapshot['decline_mib_s']>64:return None,'内存正在快速分配，等待稳定'
    helpers=[p for p in snapshot['processes'] if p.get('role')=='renderer']
    idle=[p for p in helpers if p.get('cpu_percent') is not None and p['cpu_percent']<=MAX_CPU_PERCENT
        and p.get('major_faults_s',0)<=4 and p['rss_mib']>=64]
    if not idle:return None,'等待空闲的 Steam 网页渲染进程'
    available=snapshot['available_mib']
    psi=snapshot['psi'].get('some',{}).get('avg10',0)
    if available<snapshot['target_mib'] or (psi>=1 and available<snapshot['total_mib']/4):
        return 'pressure','内存压力触发小批量回收'
    helper_pss=sum(p.get('pss_mib') or 0 for p in helpers)
    if age<=STARTUP_WINDOW and helper_pss>=384 and startup_submitted<STARTUP_BUDGET_MIB:
        return 'startup','启动后空闲整理（每次 64 MiB，启动期合计最多 256 MiB）'
    return None,'内存充足，保持观测'