import { ConfirmModal, showModal } from '@decky/ui';
import { useState } from 'react';
import { useUiState } from './useUiState';
import { rpc } from './backend';
import type { Bootstrap, Diagnostic, Job, ExportSummary } from './backend';
import { DiagnosticView } from './DiagnosticView';
import { GamePicker, selectedApp, validApp } from './GamePicker';
import type { GameSelection } from './GamePicker';
import { Action, Badge, Card, copy, Disclosure, EmptyState, Note, PageIntro, Section, Size } from './ui';
import type { Act } from './ui';
import { TaskStatus } from './TaskStatus';

export function LogsPage({config,busy,running,act,setJob,selection,onSelect,refresh,job}:{config:Bootstrap;busy:boolean;running:boolean;act:Act;setJob:(job:Job)=>void;selection:GameSelection;onSelect:(v:GameSelection)=>void;refresh:()=>Promise<void>;job:Job}) {
 const [minimal,setMinimal]=useState(true);
 const [summaries,setSummaries]=useState<Record<string,ExportSummary>>({});
 const [withGame,setWithGame]=useUiState('withGame');
 const [diagnostics,setDiagnostics]=useUiState('diagnostics');
 const appid=selectedApp(selection);
 const diagnostic=diagnostics[appid];
 const confirmExport=(event:MouseEvent)=>{
  const button=event.currentTarget as HTMLButtonElement;
  const description=minimal?'精简包仅含系统版本、工具概况和可选游戏的线索摘要；排除 Steam / Proton 原始日志、进程快照和启动选项。':'完整包包含 Steam 日志、工具清单、内存快照，以及可选游戏诊断与 Proton 日志；可能含路径、账号线索和启动选项。';
  showModal(<ConfirmModal strTitle={minimal?'生成精简诊断包':'生成完整诊断包'} strDescription={`${description}仅保存本机，按需脱敏且可能遗漏；不会上传。目录及文件仅管理员可读。分享前须由管理员检查原包。`} onOK={()=>void act(async()=>setJob(await rpc<Job>('start_job','export','','','',withGame?appid:'','','',minimal?'minimal':'full')))}/>,button.ownerDocument.defaultView||undefined,{strTitle:'Armada Compat',bNeverPopOut:true});
 };
 const preview=(name:string)=>void act(async()=>{const result=await rpc<ExportSummary>('get_export_summary',name);setSummaries(previous=>({...previous,[name]:result}));});
 return <>
  <PageIntro title="诊断与日志" icon="logs" description="先检查游戏配置与日志线索，再生成方便求助的本机日志包。">
   <Badge>本机保存</Badge><Badge>不自动上传</Badge>
  </PageIntro>
  <Section title="生成求助日志包">
    <Action variant="ghost" onClick={()=>setMinimal(!minimal)}>{minimal?'当前精简模式（推荐）· 切换完整包':'当前完整模式 · 切回精简包'}</Action>
   <Card title={withGame?'游戏诊断 + 系统日志':'系统日志与环境概况'} icon={withGame?'games':'logs'}>
    <Note>{minimal?'精简模式：系统版本、工具概况和可选游戏线索摘要，不收集原始日志或内存快照。':'完整模式：包含 Steam / Proton 日志、工具清单、内存快照和可选游戏诊断。脱敏仍可能遗漏隐私。'}</Note>
   </Card>
   <Action variant="ghost" icon={withGame?'logs':'games'} onClick={()=>setWithGame(!withGame)}>{withGame?'改为只导出系统日志':'附带某个游戏的诊断'}</Action>
   {withGame&&<>
    <GamePicker config={config} value={selection} onChange={onSelect}/>
    <Action icon="search" disabled={busy||!validApp(appid)} onClick={()=>void act(async()=>{const result=await rpc<Diagnostic>('diagnose_game',appid);setDiagnostics(previous=>({...previous,[appid]:result}));})}>{diagnostic?'刷新此游戏诊断':'检查此游戏'}</Action>
   </>}
   <Action variant="primary" icon="download" disabled={busy||running||(withGame&&!validApp(appid))} onClick={confirmExport}>生成{withGame?'游戏':'系统'}日志 ZIP</Action>
   {job.kind==='export'&&<TaskStatus job={job} act={act}/>}
   <Note>默认精简；只在确认后生成。root 私有保存，可在下方查看本机文件清单摘要。</Note>
  </Section>
  {withGame&&diagnostic&&<DiagnosticView diagnostic={diagnostic} act={act}/>}
  <Section title={`最近日志包 · ${config.exports.length}`}>
   {!config.exports.length&&<EmptyState title="还没有日志包" icon="logs">生成后将在这里显示文件、大小和复制路径操作。</EmptyState>}
   {config.exports.slice(0,3).map(item=><div className="ac-item" key={item.path}>
    <Card title={item.appid?`游戏 ${item.appid}`:'系统日志'} icon="logs">
     <Note>{new Date(item.created_utc).toLocaleString()} · <Size bytes={item.bytes}/></Note>
     <div className="ac-path">{item.name}</div>
    </Card>
    <Action variant="ghost" icon="copy" onClick={()=>void act(async()=>copy(item.path))}>复制此日志包路径</Action>
     <Action variant="ghost" icon="search" onClick={()=>preview(item.name)}>查看本机摘要</Action>
     {summaries[item.name]&&<Disclosure id={`export-summary-${item.name}`} title={`摘要 · ${summaries[item.name].mode==='minimal'?'精简':'完整'}包`}>
      {summaries[item.name].files.map(file=><Note key={file.name}>{file.name} · <Size bytes={file.bytes}/></Note>)}<Note>{summaries[item.name].note}</Note>
     </Disclosure>}
   </div>)}
   {config.exports.length>3&&<Disclosure id="older-exports" title={`更早的日志包 · ${config.exports.length-3}`}>
    {config.exports.slice(3).map(item=><div className="ac-item" key={item.path}><div className="ac-path">{item.name}</div><Note>{new Date(item.created_utc).toLocaleString()} · <Size bytes={item.bytes}/></Note><Action variant="ghost" icon="copy" onClick={()=>void act(async()=>copy(item.path))}>复制此日志包路径</Action>
     <Action variant="ghost" icon="search" onClick={()=>preview(item.name)}>查看本机摘要</Action>
     {summaries[item.name]&&<Disclosure id={`export-summary-${item.name}`} title={`摘要 · ${summaries[item.name].mode==='minimal'?'精简':'完整'}包`}>
      {summaries[item.name].files.map(file=><Note key={file.name}>{file.name} · <Size bytes={file.bytes}/></Note>)}<Note>{summaries[item.name].note}</Note>
     </Disclosure>}</div>)}
   </Disclosure>}
   <Action variant="ghost" icon="refresh" disabled={busy} onClick={()=>void act(refresh)}>刷新日志列表</Action>
   <Disclosure id="export-directory" title="日志保存目录"><div className="ac-path">{config.export_directory}</div><Action variant="ghost" icon="copy" onClick={()=>void act(async()=>copy(config.export_directory))}>复制保存目录</Action></Disclosure>
  </Section>
 </>;
}
