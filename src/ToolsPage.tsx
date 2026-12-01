import { ConfirmModal, showModal } from '@decky/ui';
import { useEffect, useState } from 'react';
import { useUiState } from './useUiState';
import { retainAvailableRelease } from './uiState';
import { rememberPanelFocus, returnToPanel } from './panelReturn';
import { getMirrorStatus, rpc, startJob } from './backend';
import type { Bootstrap, Job, Release } from './backend';
import { Action, Badge, Card, copy, Disclosure, EmptyState, Loading, Note, PageIntro, Section, SelectField, Size } from './ui';
import type { Act } from './ui';
import { TaskStatus } from './TaskStatus';

export function ToolsPage({config,busy,running,act,setJob,refresh,job}:{config:Bootstrap;busy:boolean;running:boolean;act:Act;setJob:(job:Job)=>void;refresh:()=>Promise<void>;job:Job}) {
 const [source,setSource]=useUiState('source');
 const [releases,setReleases]=useState<Release[]>([]);
 const [selections,setSelections]=useUiState('releaseSelections');
 const selected=selections[source]||'';
 const setSelected=(value:string)=>setSelections(previous=>({...previous,[source]:value}));
 const [loading,setLoading]=useState(true);
 const [error,setError]=useState('');
 const [expanded,setExpanded]=useUiState('expanded');
 const [retry,setRetry]=useState(0);
 const [mirrors,setMirrors]=useUiState('mirrors');
 const releaseKey=`${source}:${selected}`;
 const mirrorStatus=mirrors[releaseKey]||null;
 const [mirrorError,setMirrorError]=useState('');
 const [mirrorLoading,setMirrorLoading]=useState(false);
 const [routes,setRoutes]=useUiState('preferredRoutes');
 const preferredRoute=routes[releaseKey]||'';
 const setPreferredRoute=(value:string)=>setRoutes(previous=>({...previous,[releaseKey]:value}));
 useEffect(()=>{
  let live=true;
  setLoading(true);setError('');setReleases([]);setMirrorError('');
  rpc<Release[]>('get_releases',source,retry>0).then(value=>{
   if(live){setReleases(value);retainAvailableRelease(source,value);}
  }).catch(e=>{if(live)setError(String(e));}).finally(()=>{if(live)setLoading(false);});
  return()=>{live=false;};
 },[source,retry]);
 const install=(event:MouseEvent)=>{
  const release=releases.find(r=>r.id===selected);if(!release)return;
  const route=mirrorStatus?.routes.find(r=>r.id===(preferredRoute||mirrorStatus.fastest))?.name;
  const button=event.currentTarget as HTMLButtonElement;rememberPanelFocus(button);
  showModal(<ConfirmModal onCancel={returnToPanel} strTitle="安装兼容工具" strDescription={`下载 ${release.name}（${(release.size/1024**2).toFixed(0)} MiB），${route?`优先使用 ${route}，`:'自动测速并优先使用最快的 HTTPS 地址，'}核对上游摘要后安装到独立目录。完成后请重启 Steam 并在游戏属性中选择该工具。`} onOK={()=>{void act(async()=>setJob(await startJob('install',source,selected,'','',preferredRoute)));returnToPanel();}}/>,button.ownerDocument.defaultView||undefined,{strTitle:'Armada Compat',bNeverPopOut:true});
 };
 const probe=async()=>{
  const release=releases.find(r=>r.id===selected);if(!release)return;
  setMirrorLoading(true);setMirrorError('');
  try{const result=await getMirrorStatus(release.url,true);setMirrors(previous=>({...previous,[releaseKey]:result}));}
  catch(e){setMirrorError(String(e));}
  finally{setMirrorLoading(false);}
 };
 const selectedRelease=releases.find(r=>r.id===selected);
 const selectedSource=config.sources.find(s=>s.id===source);
 const speed=(bytes:number)=>bytes>=1024**2?`${(bytes/1024**2).toFixed(1)} MiB/s`:`${(bytes/1024).toFixed(0)} KiB/s`;
 return <>
  <PageIntro title="补充 Proton 与工具检查" icon="tools" description="安装补充上游，检查本机所有兼容工具的结构、权限与台账。">
   <Badge>{config.tools.length} 个已安装</Badge><Badge>{config.tools.filter(t=>t.managed).length} 个已登记</Badge>
  </PageIntro>
  <Section title="本机工具库">
   <Disclosure id="installed-tools" title={`管理已安装工具 · ${config.tools.length}`} defaultOpen={config.tools.some(t=>t.world_writable)}>
    {!config.tools.length&&<EmptyState title="还没有兼容工具" icon="tools">从下方选择 ARM64 上游，下载后将独立安装。</EmptyState>}
    {config.tools.map(tool=>{
     const toolJob=job.tool_id===tool.id;
     const verifiedWritable=toolJob&&Number(job.result?.world_writable_files||0)>0;
     const needsRepair=tool.world_writable||verifiedWritable;
     return <div className="ac-item" key={tool.id} data-tool={tool.name}>
      <Card title={tool.name} tone={needsRepair?'warning':'normal'} badge={<Badge tone={needsRepair?'warning':tool.managed?'success':'normal'}>{needsRepair?'权限风险':tool.managed?'已登记':'外部'}</Badge>}>
       <Note>{tool.managed?'支持已登记文件的摘要核对':'可检查结构与权限，无历史摘要'}{tool.tag?` · ${tool.tag}`:''}</Note>
       {needsRepair&&<Note>检测到其他用户可写权限，请检查或修复。</Note>}
      </Card>
      {needsRepair&&<Action variant="danger" icon="shield" disabled={busy||running} focusKey={`repair-${tool.id}`} onClick={event=>{const button=event.currentTarget as HTMLButtonElement;rememberPanelFocus(button);showModal(<ConfirmModal onCancel={returnToPanel} strTitle="修复工具目录权限" strDescription={`对 ${tool.name} 的目录和普通文件移除“其他用户写入”权限。文件内容和所有者不变；符号链接不会跟随修改。`} onOK={()=>{void act(async()=>setJob(await startJob('repair','','',tool.id)));returnToPanel();}}/>,button.ownerDocument.defaultView||undefined,{strTitle:'Armada Compat',bNeverPopOut:true});}}>修复其他用户写权限</Action>}
      {toolJob&&job.kind==='repair'&&<TaskStatus job={job} act={act}/>}
      <Action variant="ghost" icon="folder" focusKey={`tool-details-${tool.id}`} onClick={()=>setExpanded(expanded===tool.id?'':tool.id)}>{expanded===tool.id?'收起工具详情':'路径与工具检查'}</Action>
      {expanded===tool.id&&<>
       <div className="ac-path">{tool.path}</div>
       <Action icon="search" disabled={busy||running} onClick={()=>void act(async()=>setJob(await startJob('verify','','',tool.id)))}>检查结构、权限与台账</Action>
       {toolJob&&job.kind==='verify'&&<TaskStatus job={job} act={act}/>}
       <Action variant="ghost" icon="copy" onClick={()=>void act(async()=>copy(tool.path))}>复制工具路径</Action>
      </>}
     </div>;
    })}
    <Note>外部工具未登记摘要，不会被标为已验证。</Note>
   </Disclosure>
   <Action variant="ghost" icon="refresh" disabled={busy} onClick={()=>void act(refresh)}>重新扫描工具</Action>
  </Section>
  <Section title="补充 ARM64 Proton">
    <Note>Armada Proton、DroidDeck 和 GE-Proton 的安装与更新请使用 Armada Store 的 Proton 分类。这里保留 CachyOS 与 ARMv8.0。</Note>
   <SelectField name="source" label="下载上游" value={source} options={config.sources.map(item=>({data:item.id,label:item.name}))} disabled={busy||running} onChange={setSource}/>
   {selectedSource?.description&&<Note>{selectedSource.description}</Note>}
   {loading&&<Loading title="正在读取上游版本…">只读取版本信息，暂不下载工具。</Loading>}
   {error&&<Card title="上游版本读取失败" tone="warning"><Note>{error}</Note><Note>本机工具仍可使用；可重试或切换上游。</Note></Card>}
   {!loading&&!error&&!releases.length&&<EmptyState title="暂无匹配的 ARM64 归档" icon="download">只列出设备匹配且支持安全校验的版本。</EmptyState>}
   {!!releases.length&&<>
    <div className="ac-release-list"><SelectField name="release" label={`版本 · ${releases.length} 个可选`} value={selected} options={releases.map(r=>({data:r.id,label:`${r.tag}${r.prerelease?' · 预发布':''} · ${(r.size/1024**2).toFixed(0)} MiB`}))} disabled={busy||running} onChange={value=>{setSelected(value);setMirrorError('');}}/></div>
    {selectedRelease&&<div className="ac-summary"><Badge tone={selectedRelease.prerelease?'warning':'normal'}>{selectedRelease.prerelease?'预发布 / nightly':'上游正式版'}</Badge><Badge><Size bytes={selectedRelease.size}/></Badge>{selectedRelease.published&&<Badge>{selectedRelease.published.slice(0,10)}</Badge>}</div>}
    <Note>独立安装，保留已有工具，不自动替游戏更换版本。</Note>
    <Action variant="primary" icon="download" focusKey="install" disabled={busy||running||!selected} onClick={install}>下载、校验并安装</Action>
    {job.kind==='install'&&<TaskStatus job={job} act={act}/>}
    <Disclosure id="download-routes" title={preferredRoute?`下载地址 · ${mirrorStatus?.routes.find(r=>r.id===preferredRoute)?.name||preferredRoute}`:'下载地址与测速 · 自动选择'}>
     <Action icon="refresh" disabled={busy||running||mirrorLoading||!selected} onClick={()=>void act(probe)}>{mirrorLoading?'正在测速下载地址…':'测速并选择最快下载地址'}</Action>
     {mirrorError&&<Card title="测速暂不可用" tone="warning"><Note>{mirrorError}</Note><Note>安装时仍会测速，失败时切换其他 HTTPS 地址。</Note></Card>}
     {mirrorStatus&&<Card title={mirrorStatus.fastest?`最快地址 · ${mirrorStatus.routes.find(r=>r.id===mirrorStatus.fastest)?.name}`:'暂未测出可用地址'} icon="download">
      {mirrorStatus.routes.map(route=><div key={route.id}><Note>{route.name}：{route.ok?`${speed(route.bytes_per_second)} · ${route.seconds}s`:`不可用${route.error?` · ${route.error}`:''}`}</Note><Action selected={preferredRoute===route.id} disabled={busy||running||!route.ok} onClick={()=>setPreferredRoute(route.id)}>{preferredRoute===route.id?'✓ 当前优先 · ':'优先使用 · '}{route.name}</Action></div>)}
      {preferredRoute&&<Action variant="ghost" disabled={busy||running} onClick={()=>setPreferredRoute('')}>恢复自动测速选择</Action>}
     </Card>}
     <Note>测速结果仅供参考。每地址最多读取 1 MiB，读取循环限时 8 秒；安装失败会自动换源，完整文件始终核对上游摘要。</Note>
    </Disclosure>
    <Disclosure id="release-details" title="归档详情与校验说明">
     {selectedSource&&<div className="ac-path">{selectedSource.repo}</div>}
     {selectedRelease&&<><div className="ac-path">{selectedRelease.name}</div><Note>{selectedRelease.digest?'提供 GitHub API 上游文件摘要。':'安装前读取上游 checksum；缺少可验证摘要时拒绝安装。'}</Note></>}
     <Note>安装完成后需重启 Steam 识别新工具，再到 Armada Control 的“兼容性”页或 Steam 游戏属性中选择。本插件不会自动重启 Steam。</Note>
    </Disclosure>
   </>}
   <Action variant="ghost" icon="refresh" disabled={loading||running} onClick={()=>setRetry(n=>n+1)}>{error?'重试上游请求':'刷新当前上游版本'}</Action>
  </Section>
 </>;
}
