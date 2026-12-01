import { ToggleField } from '@decky/ui';
import { useEffect, useState } from 'react';
import { rpc } from './backend';
import type { MemoryState } from './backend';
import { lightweightState, setLightweight } from './steamSettings';
import { Action, Badge, Card, Disclosure, Loading, Note, PageIntro, Section } from './ui';
import type { Act } from './ui';

const roles:Record<string,string>={client:'客户端',renderer:'网页渲染',gpu:'GPU',browser:'网页主进程',utility:'辅助服务',zygote:'派生进程'};
export function MemoryPage({busy,act}:{busy:boolean;act:Act}) {
 const [memory,setMemory]=useState<MemoryState|null>(null);
 const [error,setError]=useState('');
 const [light,setLight]=useState({active:false,restorable:false});
 const [lightError,setLightError]=useState('');
 const readLight=()=>{try{setLight(lightweightState());setLightError('');}catch(e){setLightError(String(e));}};
 useEffect(()=>{
  let live=true;let timer:number|undefined;readLight();
  const poll=async()=>{
   try{const value=await rpc<MemoryState>('get_memory');if(live){setMemory(value);setError('');}}
   catch(e){if(live)setError(String(e));}
   finally{if(live)timer=window.setTimeout(poll,5000);}
  };
  void poll();return()=>{live=false;if(timer)window.clearTimeout(timer);};
 },[]);
 const refresh=async()=>setMemory(await rpc<MemoryState>('get_memory'));
 const last=memory?.last_result;
 const used=memory&&memory.total_mib>0?Math.max(0,Math.min(100,(1-memory.available_mib/memory.total_mib)*100)):0;
 return <>
  <PageIntro title="内存与界面" icon="memory" description="观察 Steam 内存占用，管理轻量界面与自动回收策略。">
   <Badge>每 5 秒更新</Badge>{memory&&<Badge tone={memory.auto_error?'warning':memory.auto_enabled?'success':'normal'}>{memory.auto_error?'自动回收已暂停':memory.auto_enabled?'自动回收已开启':'自动回收已关闭'}</Badge>}
  </PageIntro>
  <Section title="实时内存概况">
   {!memory&&!error&&<Loading title="正在读取内存与 Steam 进程…"/>}
   {error&&<Card title="内存观测读取失败" tone="warning"><Note>{error}</Note><Note>稍后会自动重试。</Note></Card>}
   {memory&&<>
    <div className="ac-stats">
     <div className="ac-stat"><strong>{(memory.available_mib/1024).toFixed(1)} <small>GiB</small></strong><span>系统可用 / {(memory.total_mib/1024).toFixed(1)} GiB</span></div>
     <div className="ac-stat"><strong>{memory.steam_pss_mib===null?'不可读':memory.steam_pss_mib.toFixed(0)} <small>{memory.steam_pss_mib===null?'':'MiB'}</small></strong><span>Steam PSS · {memory.processes.length} 个进程</span></div>
     <div className="ac-stat"><strong>{memory.steam_cpu_percent===null?'采样中':`${memory.steam_cpu_percent.toFixed(1)}%`}</strong><span>Steam CPU · 100% = 一核</span></div>
     <div className="ac-stat"><strong>{memory.psi.some?.avg10??'不可读'}{memory.psi.some?.avg10==null?'':'%'}</strong><span>内存压力 · PSI avg10</span></div>
    </div>
    <div className="ac-meter-label"><span>系统内存使用</span><span>{used.toFixed(0)}%</span></div><progress aria-label="系统内存使用率" max={100} value={used}/>
    <Disclosure id="memory-details" title="交换空间与观测详情">
     <div className="ac-kv"><span>Swap 可用</span><strong>{(memory.swap_free_mib/1024).toFixed(1)} / {(memory.swap_total_mib/1024).toFixed(1)} GiB</strong></div>
     <div className="ac-kv"><span>下降速率</span><strong>{memory.decline_mib_s.toFixed(1)} MiB/s</strong></div>
     <div className="ac-kv"><span>参考底线</span><strong>{memory.floor_mib.toFixed(0)} MiB</strong></div>
     <Note>Steam 已启动 {memory.steam_age_s===null?'未知':`${Math.floor(memory.steam_age_s)} 秒`}。RSS 合计 {memory.steam_rss_mib.toFixed(0)} MiB，含共享页重复计数。</Note>
     {memory.zram.map(z=><Card key={z.name} title={`${z.name} · 压缩比 ${z.compression_ratio}`}><Note>原始 {z.original_mib.toFixed(0)} MiB · 实占 {z.resident_mib.toFixed(0)} MiB</Note></Card>)}
     {memory.inaccessible_processes>0&&<Note>{memory.inaccessible_processes} 个进程不可读，合计可能偏低。</Note>}
    </Disclosure>
   </>}
  </Section>
  <Section title="开机与界面减负">
   <Card title="Steam 轻量界面" icon="settings" badge={<Badge tone={lightError?'warning':light.active?'success':'normal'}>{lightError?'接口不可用':light.active?'已启用':'未启用'}</Badge>}>
    <Note>减少动画、图片和社区内容加载。设置由 Steam 保存，下次启动继续生效。</Note>
    <Action variant={light.active?'ghost':'primary'} disabled={busy||light.active||!!lightError} onClick={()=>void act(async()=>{try{setLight(await setLightweight(true));}finally{readLight();}})}>{light.active?'Steam 轻量界面已启用':'启用 Steam 轻量界面'}</Action>
    {light.restorable&&<Action variant="ghost" icon="restore" disabled={busy} onClick={()=>void act(async()=>{try{setLight(await setLightweight(false));}finally{readLight();}})}>恢复启用前的 Steam 界面设置</Action>}
    {lightError&&<><Note>{lightError}</Note><Action variant="ghost" icon="refresh" disabled={busy} onClick={readLight}>重新检查 Steam 设置接口</Action></>}
   </Card>
   {memory&&<>
    <div className="ac-toggle"><ToggleField label="开机整理与压力回收" checked={memory.auto_enabled} disabled={busy||(!memory.auto_enabled&&(!memory.api_present||!memory.permission.allowed))} onChange={enabled=>void act(async()=>{await rpc('set_memory_auto_enabled',enabled);await refresh();})} description="开关持久保存，开机自动恢复。忙碌或压力条件不满足时暂停回收。"/></div>
    <Note>{memory.auto_enabled?memory.auto_note:'自动回收已关闭'} · 启动期已提交 {memory.startup_submitted_mib} / 256 MiB</Note>
    {memory.auto_error&&<Card title="自动回收已暂停" tone="warning"><Note>{memory.auto_error}</Note><Note>关闭再开启可重试。</Note></Card>}
    <Disclosure id="memory-policy" title="自动回收规则">
     <Note>每 15 秒检查一次；Steam 启动后先冷却 60 秒。启动后 5 分钟内可整理大于 384 MiB 的网页渲染内存，之后仅在内存压力下触发。</Note>
     <Note>只选择空闲渲染进程的冷匿名页。最多 64 MiB/次，自动间隔 60 秒；CPU 忙、频繁缺页、I/O 压力高或交换空间不足时暂停。</Note>
    </Disclosure>
   </>}
  </Section>
  {memory&&<>
   <Section title="高级观测与手动试验">
    <Disclosure id="manual-reclaim" title="实验性手动回收">
     <Note>只选择空闲的 Steam 网页渲染进程，跳过客户端、GPU 和辅助服务。最多 64 MiB/次，间隔 30 秒；可能短暂卡顿。</Note>
     <Note>内核权限：{memory.permission.reason}</Note>
     <div className="ac-toggle"><ToggleField label="允许实验性手动回收" checked={memory.enabled} disabled={busy||(!memory.enabled&&(!memory.api_present||!memory.permission.allowed))} onChange={enabled=>void act(async()=>{await rpc('set_memory_enabled',enabled);await refresh();})} description="每次加载插件默认关闭，只在点击回收按钮时执行。"/></div>
     <Action disabled={busy||!memory.enabled||!memory.api_present||!memory.permission.allowed} onClick={()=>void act(async()=>{await rpc('reclaim_memory');await refresh();})}>试回收空闲 Steam 网页渲染内存</Action>
     {last&&<Card title={`最近回收 · 已提交 ${last.submitted_mib} MiB`}>
      <Note>{last.trigger==='manual'?'手动':last.trigger==='startup'?'启动整理':'内存压力'} · {last.note}</Note>
      {last.pss_after_mib!=null&&last.pss_before_mib!=null&&<Note>PSS {last.pss_before_mib.toFixed(0)} → {last.pss_after_mib.toFixed(0)} MiB；观测下降 {last.observed_pss_drop_mib?.toFixed(1)} MiB</Note>}
      {last.errors.map((e,i)=><Note key={i}>{e}</Note>)}{last.skipped.map((e,i)=><Note key={`skip-${i}`}>{e}</Note>)}
     </Card>}
    </Disclosure>
    <Disclosure id="reclaim-history" title={`本机回收摘要 · 本次会话 ${memory.reclaim_history?.length||0} 条`}>
      <Note>最近 12 次操作，仅留在后端内存中，卸载清除。提交量不是实际释放量，PSS 变化也受 Steam 活动影响。</Note>
      {!memory.reclaim_history?.length&&<Note>本次会话尚无回收记录。</Note>}
      {memory.reclaim_history?.slice().reverse().map((entry,index)=><Card key={index} title={`${entry.created_at?new Date(entry.created_at*1000).toLocaleTimeString():''} · ${entry.trigger}`}>
       <Note>提交 {entry.submitted_mib} MiB · PSS {entry.pss_before_mib??'不可读'} → {entry.pss_after_mib??'待采样'} MiB · 观测下降 {entry.observed_pss_drop_mib??'待采样'} MiB</Note>
       <Note>{entry.errors.length?entry.errors.join('；'):entry.note}</Note><Note>{entry.skipped.join('；')}</Note>
      </Card>)}
     </Disclosure>
     <Disclosure id="steam-processes" title={`Steam 进程 · ${memory.processes.length}`}>
     {!memory.processes.length&&<Note>当前没有发现可读取的 Steam 客户端进程。</Note>}
     {memory.processes.map(p=><Card key={p.pid} title={`${roles[p.role]??p.name} · ${p.pid}`}><Note>CPU {p.cpu_percent===null?'采样中':`${p.cpu_percent}%`} · PSS {p.pss_mib??'不可读'} MiB</Note><Note>RSS {p.rss_mib} MiB · Swap {p.swap_mib} MiB · 主缺页 {p.major_faults_s}/s</Note></Card>)}
     <Note>{memory.note}</Note>
    </Disclosure>
   </Section>
  </>}
 </>;
}
