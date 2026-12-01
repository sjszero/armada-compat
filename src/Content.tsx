import { Button, Focusable, GamepadButton, Router } from '@decky/ui';
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { bootstrap, getJob } from './backend';
import type { Bootstrap } from './backend';
import { useUiState } from './useUiState';
import { initialiseGameSelection, readUiState } from './uiState';
import type { Page } from './uiState';
import { watchPanelReturn } from './panelReturn';
import { fitPanelToHost } from './panelLayout';
import { focusPanelPage, watchPanelNavigation } from './panelNavigation';
import { ToolsPage } from './ToolsPage';
import { GamesPage } from './GamesPage';
import { LogsPage } from './LogsPage';
import { MemoryPage } from './MemoryPage';
import { Action, Card, Loading, Note, styles } from './ui';
import { Icon } from './icons';

const pages:{id:Page;label:string}[]=[{id:'tools',label:'工具'},{id:'games',label:'游戏'},{id:'logs',label:'日志'},{id:'memory',label:'内存'}];

export function Content() {
 const [tab,setTab]=useUiState('tab');
 const [config,setConfig]=useState<Bootstrap|null>(null);
 const [message,setMessage]=useUiState('message');
 const [busy,setBusy]=useUiState('busy');
 const [selection,setSelection]=useUiState('selection');
 const [job,setJob]=useUiState('job');
 const root=useRef<HTMLDivElement>(null);
 const body=useRef<HTMLDivElement>(null);
 const pendingPageFocus=useRef<Page|null>(null);
 const running=job.status==='running';
 const act=useCallback(async(work:()=>Promise<void>)=>{
  setBusy(true);setMessage('');
  try{await work();}catch(e){setMessage(String(e));}finally{setBusy(false);}
 },[]);
 const refresh=useCallback(async()=>setConfig(await bootstrap()),[]);
 useEffect(()=>{
  let live=true;
  bootstrap().then(value=>{
   if(!live)return;setConfig(value);
   const appid=(Router as any).MainRunningApp?.appid;
   initialiseGameSelection(appid?String(appid):undefined);
  }).catch(e=>{if(live)setMessage(String(e));});
  return()=>{live=false;};
 },[]);
 useEffect(()=>{
  let live=true;let timer:number|undefined;
  const poll=async()=>{
   try{const value=await getJob();if(live)setJob(value);}catch(e){if(live)setMessage(String(e));}
   finally{if(live)timer=window.setTimeout(poll,1500);}
  };
  void poll();return()=>{live=false;if(timer)window.clearTimeout(timer);};
 },[]);
 useEffect(()=>{if(job.status==='done')void refresh().catch(e=>setMessage(String(e)));},[job.status,refresh]);
 useLayoutEffect(()=>fitPanelToHost(root.current),[]);
 useLayoutEffect(()=>watchPanelReturn(root.current),[config,tab]);
 const navigate=useCallback((page:Page,fromShoulder=false)=>{
  if(fromShoulder){pendingPageFocus.current=page;focusPanelPage(root.current,page);}
  setTab(page);if(body.current)body.current.scrollTop=0;
 },[setTab]);
 useLayoutEffect(()=>{
  const detach=watchPanelNavigation(root.current,{pages:pages.map(page=>page.id),left:GamepadButton.BUMPER_LEFT,right:GamepadButton.BUMPER_RIGHT,readPage:()=>readUiState().tab,selectPage:page=>navigate(page,true)});
  const element=root.current;
  if(element&&!element.contains(element.ownerDocument.activeElement))focusPanelPage(element,readUiState().tab);
  return detach;
 },[navigate]);
 useLayoutEffect(()=>{
  if(pendingPageFocus.current!==tab)return;
  pendingPageFocus.current=null;focusPanelPage(root.current,tab);
  if(body.current)body.current.scrollTop=0;
 },[tab]);
 return <Focusable className="armada-compat" ref={root} data-page={tab} flow-children="column" actionDescriptionMap={{[GamepadButton.BUMPER_LEFT]:'上一页',[GamepadButton.BUMPER_RIGHT]:'下一页'}}>
  <style>{styles}</style>
  <div className="ac-header">
  <div className="ac-brand"><div className="ac-brand-mark"><Icon name="shield" size={21}/></div><div><div className="ac-brand-name">ARMADA COMPAT</div><div className="ac-brand-caption"><span className="ac-connection" data-ready={!!config}/>{config?'ARM64 · 本机已连接':'连接本机服务中'}<span className="ac-shortcuts" title="L1 / R1（LB / RB）切页" aria-label="L1 上一页，R1 下一页"><kbd>L1</kbd><kbd>R1</kbd></span></div></div><span className="ac-build" title="开发中，尚未正式发布">DEV</span></div>
  <Focusable className="ac-nav" flow-children="row" role="navigation" aria-label="功能导航">
   {pages.map(page=><Button key={page.id} preferredFocus={tab===page.id} aria-pressed={tab===page.id} data-ac-page={page.id} className={tab===page.id?'ac-current':''} onClick={()=>navigate(page.id)}><Icon name={page.id} size={17}/><span>{page.label}</span></Button>)}
  </Focusable>
  </div>
  <Focusable className="ac-body" ref={body} flow-children="column" role="region" aria-label={pages.find(page=>page.id===tab)?.label} aria-busy={busy}>
  {message&&<div className="ac-result" role="alert"><Card title="操作未完成" tone="warning"><Note>{message}</Note></Card>{!config&&<Action onClick={()=>void act(refresh)}>重试连接后端</Action>}</div>}
  {!config&&!message&&<div className="ac-result"><Loading title="正在扫描本机环境…">读取兼容工具、Steam 游戏库和本机日志包。</Loading></div>}
  {config&&<>
   {tab==='tools'&&<ToolsPage config={config} busy={busy} running={running} act={act} setJob={setJob} refresh={refresh} job={job}/>}
   {tab==='games'&&<GamesPage config={config} busy={busy} running={running} job={job} setJob={setJob} act={act} selection={selection||{selected:'',manual:''}} onSelect={setSelection} refresh={refresh}/>}
   {tab==='logs'&&<LogsPage config={config} busy={busy} running={running} act={act} setJob={setJob} selection={selection||{selected:'',manual:''}} onSelect={setSelection} refresh={refresh} job={job}/>}
   {tab==='memory'&&<MemoryPage busy={busy} act={act}/>}
  </>}
  </Focusable>
 </Focusable>;
}