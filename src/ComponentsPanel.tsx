import { ConfirmModal, showModal } from '@decky/ui';
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { getGameComponents, rpc } from './backend';
import type { ComponentItem, ComponentState, Diagnostic, Job } from './backend';
import { componentCandidates } from './componentGuidance';
import { rememberPanelFocus, returnToPanel } from './panelReturn';
import { Action, Badge, Card, Disclosure, Loading, Note, Section, SelectField, Size } from './ui';
import type { Act } from './ui';
import { TaskStatus } from './TaskStatus';
import { useUiState } from './useUiState';

export function ComponentsPanel({appid,busy,job,setJob,act}:{appid:string;busy:boolean;job:Job;setJob:(value:Job)=>void;act:Act}) {
 const [state,setState]=useState<ComponentState|null>(null);
 const [error,setError]=useState('');
 const [loading,setLoading]=useState(true);
 const [selections,setSelections]=useUiState('componentSelections');
 const [diagnostics,setDiagnostics]=useUiState('diagnostics');
 const [componentFocus,setComponentFocus]=useUiState('componentFocus');
 const selectorTarget=useRef<HTMLDivElement>(null);
 const diagnostic=diagnostics[appid];
 const candidates=componentCandidates(diagnostic?.runtime_findings||[]);
 const selected=selections[appid]||'vcrun2022';
 const setSelected=(value:string)=>setSelections(previous=>({...previous,[appid]:value}));
 const serial=useRef(0);
 const live=useRef(true);
 const ownJob=job.kind?.startsWith('component-')&&job.appid===appid;
 const refresh=async()=>{
  const request=++serial.current;setLoading(true);setError('');
  try{const next=await getGameComponents(appid);if(live.current&&request===serial.current)setState(next);}
  catch(e){if(live.current&&request===serial.current)setError(String(e));}
  finally{if(live.current&&request===serial.current)setLoading(false);}
 };
 useEffect(()=>{live.current=true;void refresh();return()=>{live.current=false;++serial.current;};},[appid]);
 useEffect(()=>{if(ownJob&&(job.status==='done'||job.status==='error'))void refresh();},[job.status,job.kind,job.appid,job.component_id]);
 const item=state?.components.find(value=>value.id===selected);
 const locked=busy||loading||!state?.ready;
 useLayoutEffect(()=>{
  if(loading||!item||componentFocus!==appid+':'+selected)return;
  const element=selectorTarget.current;const button=element?.querySelector<HTMLElement>('[role=combobox],button');
  if(!button)return;
  button.scrollIntoView({block:'center'});button.focus();setComponentFocus('');
 },[loading,item,componentFocus,appid,selected,setComponentFocus]);
 const start=async(action:'install'|'remove'|'verify',component:ComponentItem)=>{
  const current=await getGameComponents(appid);
  if(!current.ready)throw new Error(current.reason||'前缀未就绪');
  setJob(await rpc<Job>('start_job',`component-${action}`,'','','',appid,'',component.id));
 };
 const confirm=(event:MouseEvent,action:'install'|'remove')=>{
  if(!item||!state)return;
  const target=item;const button=event.currentTarget as HTMLButtonElement;rememberPanelFocus(button);
  const description=action==='install'
   ?`目标：${state.game.name}（${appid}）。仅为此 Proton 前缀安装 ${target.name}，按需覆盖同名 DLL / 字体及对应注册表值，先备份再校验。请退出游戏。组件与当前 Proton 组合未经过完整游戏回归；联机、反作弊或受完整性校验保护的游戏请不要安装。不是组件越多越好。${target.id==='cjkfonts'?'此可选字体包需下载约 91 MiB。':''}`
   :`撤销 ${state.game.name}（${appid}）中的 ${target.name}，恢复本插件保存的原文件及对应注册表值。若其他程序之后修改了这些项目，将拒绝覆盖并保留备份。`;
  showModal(<ConfirmModal strTitle={action==='install'?'安装此游戏的可选组件':'撤销此组件安装'} strDescription={description} onCancel={returnToPanel} onOK={()=>{void act(()=>start(action,target));returnToPanel();}}/>,button.ownerDocument.defaultView||undefined,{strTitle:'Armada Compat',bNeverPopOut:true});
 };
 return <Section title="可选运行库与字体">
  <Disclosure id={`game-components-${appid}`} title="安装 / 检查 / 撤销小组件">
   <Note>版本适配按前缀位数判断；DroidDeck、CachyOS、GE 和 ARMv8 的各 Proton 版本尚无完整游戏兼容保证。联机、反作弊及比赛环境请不要注入 DLL。</Note>
    <Note>优先让 Steam 安装游戏自带运行库。这里只补充所选 AppID，不会初始化空前缀；“可选”不等于 Proton 缺少组件。</Note>
   <Action icon="search" focusKey="component-diagnose" disabled={busy||loading} onClick={()=>void act(async()=>{const value=await rpc<Diagnostic>('diagnose_game',appid);setDiagnostics(previous=>({...previous,[appid]:value}));})}>{diagnostic?'刷新此游戏的依赖线索':'检查此游戏的依赖线索'}</Action>
   {diagnostic&&<Disclosure id={`component-guidance-${appid}`} title={`查看依赖线索 · ${candidates.length} 个清单内候选`}>
    <Note>线索不代表缺失；已有 DLL、历史日志和 Steam 声明需分别核实。选择候选只切换下方组件，安装仍需单独确认。</Note>
    {candidates.map(finding=><Action key={finding.component_id} focusKey={`component-candidate-${finding.component_id}`} onClick={()=>{setSelected(finding.component_id!);setComponentFocus(appid+':'+finding.component_id);}}>查看 {finding.component}</Action>)}
    {!candidates.length&&<Note>未发现可对应到内置清单的线索，不代表运行库齐全。</Note>}
    {diagnostic.runtime_scan?.warnings.map((warning,index)=><Note key={index}>{warning}</Note>)}
   </Disclosure>}
   {loading&&<Loading title="正在检查前缀与安装台账…"/>}
   {error&&<Card title="组件状态读取失败" tone="warning"><Note>{error}</Note></Card>}
   {state&&<>
    <Card title={state.game.name} badge={<Badge tone={state.ready?'success':'warning'}>{state.ready?state.arch:'尚未就绪'}</Badge>}>
     {state.reason&&<Note>{state.reason}</Note>}
     <div className="ac-path">{state.prefix}</div>
    </Card>
    <div ref={selectorTarget}><SelectField name={`component-${appid}`} label="选择组件" value={selected} disabled={busy||loading} options={state.components.map(value=>({data:value.id,label:`${value.name}${value.state==='installed'?' · 已安装':value.state==='changed'?' · 需检查':''}`}))} onChange={setSelected}/></div>
    {item&&<Card title={item.name} badge={<Badge tone={item.state==='installed'?'success':item.state==='changed'?'warning':'normal'}>{item.state==='installed'?'已安装':item.state==='changed'?'需检查':'可选'}</Badge>}>
     <Note>{item.description}</Note><Note>下载 <Size bytes={item.bytes}/> · {item.source}</Note><Note>{item.detail}</Note>
     {item.state==='available'?<Action variant="primary" icon="download" focusKey="component-install" disabled={locked} onClick={event=>confirm(event,'install')}>仅为此游戏安装</Action>:<>
      <Action icon="check" focusKey="component-verify" disabled={locked} onClick={()=>void act(()=>start('verify',item))}>校验此组件</Action>
      <Action variant="danger" icon="restore" focusKey="component-remove" disabled={locked} onClick={event=>confirm(event,'remove')}>撤销并恢复原文件</Action>
     </>}
     <Disclosure id={`component-source-${appid}-${item.id}`} title="查看固定摘要"><div className="ac-path">SHA-256 · {item.sha256}</div><Note>只接受插件内置清单和固定摘要，不执行远程安装步骤。</Note></Disclosure>
    </Card>}
   </>}
   <Action variant="ghost" icon="refresh" disabled={busy||loading} onClick={()=>void act(refresh)}>刷新组件状态</Action>
   <Note>安装及恢复以游戏前缀属主运行。操作前退出游戏；不停止 Wine，不修改 Steam 启动设置，不改默认 Proton 模板或存档。</Note>
  </Disclosure>
  {ownJob&&<TaskStatus job={job} act={act}/>}
 </Section>;
}
