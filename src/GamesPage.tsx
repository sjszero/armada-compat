import { ConfirmModal, DropdownItem, showModal } from '@decky/ui';
import { useEffect, useRef, useState } from 'react';
import { finishGameRestore, getCompatibility, restoreGameCompatibility, setGameCompatibility } from './backend';
import type { Bootstrap, CompatibilityProfile, Job } from './backend';
import { ComponentsPanel } from './ComponentsPanel';
import { GamePicker, selectedApp, validApp } from './GamePicker';
import type { GameSelection } from './GamePicker';
import { compatibilityChanges, compatibilityEditor, compatibilityPatch, INHERIT } from './gameCompatibility';
import type { CompatibilityDraft, CompatibilityEditor } from './gameCompatibility';
import { FOLLOW_STEAM_COMPAT, planSteamCompatibility, readSteamCompatibility, writeSteamCompatibility } from './steamCompatibility';
import { readUiState } from './uiState';
import { useUiState } from './useUiState';
import { rememberPanelFocus, returnToPanel, watchPanelMenu } from './panelReturn';
import { Action, Badge, Card, Disclosure, EmptyState, Loading, Note, PageIntro, Section } from './ui';
import { Icon } from './icons';
import type { Act } from './ui';

type Option={data:string;label:string};
function Setting({name,label,value,options,disabled,onChange}:{name:string;label:string;value:string;options:Option[];disabled:boolean;onChange:(value:string)=>void}) {
 const root=useRef<HTMLDivElement>(null);
 const available=options.some(option=>option.data===value)?options:[...options,{data:value,label:`当前自定义值 · ${value}`}];
 return <div className="ac-field" ref={root} data-ac-setting={name} data-ac-focus={`compat-${name}`}><DropdownItem layout="below" childrenContainerWidth="max" label={label} disabled={disabled} rgOptions={available} selectedOption={value} onMenuWillOpen={show=>{rememberPanelFocus(root.current?.querySelector('[role="combobox"]')||null);watchPanelMenu();show();}} onChange={option=>{onChange(String(option.data));returnToPanel();}}/></div>;
}
const profileOptions=(profiles:CompatibilityProfile[],inherited:unknown):Option[]=>[{data:INHERIT,label:`跟随全局 · ${profiles.find(p=>p.id===inherited)?.label||String(inherited||'均衡')}`},...profiles.map(p=>({data:p.id,label:p.label}))];

export function GamesPage({config,busy,running,job,setJob,act,selection,onSelect,refresh}:{config:Bootstrap;busy:boolean;running:boolean;job:Job;setJob:(value:Job)=>void;act:Act;selection:GameSelection;onSelect:(v:GameSelection)=>void;refresh:()=>Promise<void>}) {
 const [editors,setEditors]=useUiState('compatibilityEditors');
 const [messages,setMessages]=useUiState('compatibilityMessages');
 const [loading,setLoading]=useState(false);
 const [error,setError]=useState('');
 const appid=selectedApp(selection);
 const editor=editors[appid];
 const message=messages[appid];
 const load=async(ident:string)=>{
  const [state,steam]=await Promise.all([getCompatibility(ident),readSteamCompatibility(ident)]);
  setEditors(previous=>({...previous,[ident]:compatibilityEditor(state,steam)}));
 };
 useEffect(()=>{
  let live=true;setError('');
  if(!validApp(appid)||readUiState().compatibilityEditors[appid]){setLoading(false);return;}
  setLoading(true);
  Promise.all([getCompatibility(appid),readSteamCompatibility(appid)]).then(([state,steam])=>{
   setEditors(previous=>previous[appid]?previous:{...previous,[appid]:compatibilityEditor(state,steam)});
  }).catch(e=>{if(live)setError(String(e));}).finally(()=>{if(live)setLoading(false);});
  return()=>{live=false;};
 },[appid]);
 const change=(key:keyof CompatibilityDraft,value:string|boolean)=>setEditors(previous=>{
  const entry=previous[appid];return entry?{...previous,[appid]:{...entry,draft:{...entry.draft,[key]:value}}}:previous;
 });
 const apply=async(chosen:CompatibilityEditor)=>{
  setMessages(previous=>({...previous,[appid]:''}));
  const before=await readSteamCompatibility(appid);
  const originalTool=chosen.steam.tool||FOLLOW_STEAM_COMPAT;
  const target=planSteamCompatibility(before,chosen.draft.tool===originalTool?(before.tool||FOLLOW_STEAM_COMPAT):chosen.draft.tool);
  try{
   const state=await setGameCompatibility(appid,compatibilityPatch(chosen),chosen.state.revision,before,target);
   setEditors(previous=>({...previous,[appid]:compatibilityEditor(state,before)}));
   await writeSteamCompatibility(appid,target,before,!!chosen.state.game.non_steam);
   await load(appid);
   setMessages(previous=>({...previous,[appid]:'已应用，下次启动此游戏时生效。可随时恢复本插件保存的原配置。'}));
  }catch(e){await load(appid).catch(()=>{});throw e;}
 };
 const restore=async()=>{
  setMessages(previous=>({...previous,[appid]:''}));
  try{
   const current=await readSteamCompatibility(appid);
   const result=await restoreGameCompatibility(appid,current);
   setEditors(previous=>({...previous,[appid]:compatibilityEditor(result.state,current)}));
   await writeSteamCompatibility(appid,result.steam,current,!!result.state.game.non_steam);
   const state=await finishGameRestore(appid,result.token);
   setEditors(previous=>({...previous,[appid]:compatibilityEditor(state,result.steam)}));
   setMessages(previous=>({...previous,[appid]:result.preserved.length?`已恢复。保留了其他程序后续修改的项目：${result.preserved.join('、')}`:'已恢复本插件修改前的配置，下次启动游戏时生效。'}));
  }catch(e){await load(appid).catch(()=>{});throw e;}
 };
 const confirm=(event:MouseEvent,restoring=false)=>{
  if(!editor)return;
  const button=event.currentTarget as HTMLButtonElement;rememberPanelFocus(button);
  showModal(<ConfirmModal onCancel={returnToPanel} strTitle={restoring?'恢复游戏原配置':'应用游戏兼容性设置'} strDescription={restoring?'恢复本插件改过的项目及 Steam 启动设置；保留其他程序之后改过的字段。下次启动游戏时生效。':`为 ${editor.state.game.name} 保存所选设置，保留已有启动参数并接入 Armada 启动包装器。下次启动游戏时生效。`} onOK={()=>{void act(restoring?restore:()=>apply(editor));returnToPanel();}}/>,button.ownerDocument.defaultView||undefined,{strTitle:'Armada Compat',bNeverPopOut:true});
 };
 const changes=editor?compatibilityChanges(editor):[];
 const locked=busy||loading;
 const toolOptions:Option[]=[{data:FOLLOW_STEAM_COMPAT,label:'跟随 Steam / Armada 默认'}];
 for(const tool of config.tools)for(const name of tool.internal_names||[])if(!toolOptions.some(option=>option.data===name))toolOptions.push({data:name,label:tool.name});
 return <>
  <PageIntro title="按游戏快速适配" icon="games" description="只调整所选游戏，保留全局设置。保存后于下次启动生效。">
   <Badge>独立 AppID 配置</Badge><Badge>可恢复原设置</Badge>
  </PageIntro>
  <Section title="目标游戏">
   <GamePicker config={config} value={selection} onChange={onSelect}/>
   <Disclosure id="game-refresh" title="重新读取与扫描">
    {changes.length>0&&<Note>重新读取配置会丢弃当前游戏尚未应用的草稿。</Note>}
    <Action variant="ghost" icon="refresh" disabled={busy||!validApp(appid)} onClick={()=>void act(async()=>{setError('');await load(appid);})}>刷新此游戏配置</Action>
    <Action variant="ghost" icon="search" disabled={busy} onClick={()=>void act(refresh)}>重新扫描游戏与工具</Action>
   </Disclosure>
   {loading&&<Loading title="正在读取游戏配置…">同步 Armada 与 Steam 设置。</Loading>}
   {error&&<Card title="未能读取游戏设置" tone="warning"><Note>{error}</Note></Card>}
   {!validApp(appid)&&<EmptyState title="选择要适配的游戏" icon="games">设置仅作用于此 AppID。诊断和日志导出请前往“日志”页。</EmptyState>}
  </Section>
   {validApp(appid)&&<ComponentsPanel key={appid} appid={appid} busy={busy||running} job={job} setJob={setJob} act={act}/>}
   {editor&&<>
   <Section title={`${editor.state.game.name} · ${appid}`}>
    {message&&<div role="status"><Card title="操作结果" tone="success"><Note>{message}</Note></Card></div>}
    {!editor.state.wrapper_available&&<Card title="缺少 Armada 游戏启动器" tone="warning"><Note>请先修复 Armada 系统组件，再应用兼容性设置。</Note></Card>}
    <Card title="Armada 单游戏覆盖" icon="settings" badge={<Badge tone={changes.length?'warning':'normal'}>{changes.length?'待应用':'已读取'}</Badge>}>
     <Note>{editor.draft.enabled?'启用 · 使用下方的游戏专属设置':'暂停 · 跟随全局转译与图形设置'}。Proton 工具选择独立生效。</Note>
     <Action variant="ghost" disabled={locked} onClick={()=>change('enabled',!editor.draft.enabled)}>{editor.draft.enabled?'暂停此游戏的 Armada 覆盖':'启用此游戏的 Armada 覆盖'}</Action>
    </Card>
   </Section>
   <Section title="转译预设">
    <Setting name="box64" label="Box64" value={editor.draft.box64Profile} options={profileOptions(editor.state.box64_profiles,editor.state.global.box64Profile)} disabled={locked||!editor.draft.enabled} onChange={value=>change('box64Profile',value)}/>
    <Setting name="fex" label="FEX" value={editor.draft.fexProfile} options={profileOptions(editor.state.fex_profiles,editor.state.global.fexProfile)} disabled={locked||!editor.draft.enabled} onChange={value=>change('fexProfile',value)}/>
    <Disclosure id="profile-help" title="如何选择转译预设？">
     <div className="ac-kv"><span>均衡</span><strong>日常使用</strong></div><div className="ac-kv"><span>性能优先</span><strong>可能牺牲兼容性</strong></div><div className="ac-kv"><span>兼容优先</span><strong>排查异常</strong></div>
     <Note>启动器只应用实际使用的 Box64 或 FEX 配置。系统级设置仍由 Armada Control 管理。</Note>
    </Disclosure>
   </Section>
   <Section title="图形与 Wine 兼容">
    <Setting name="wined3d" label="DirectX 转译" value={editor.draft.wined3d} options={[{data:INHERIT,label:'跟随全局'},{data:'0',label:'Vulkan · DXVK / VKD3D'},{data:'1',label:'OpenGL · WineD3D'}]} disabled={locked||!editor.draft.enabled} onChange={value=>change('wined3d',value)}/>
    <Setting name="graphics" label="OpenGL 驱动" value={editor.draft.graphics} options={[{data:INHERIT,label:'跟随全局'},{data:'',label:'默认驱动'},{data:'zink',label:'Zink · OpenGL 转 Vulkan'}]} disabled={locked||!editor.draft.enabled} onChange={value=>change('graphics',value)}/>
    <Setting name="wow64" label="Wine WoW64" value={editor.draft.wow64} options={[{data:INHERIT,label:'跟随全局'},{data:'1',label:'启用 WoW64'},{data:'0',label:'关闭 WoW64'}]} disabled={locked||!editor.draft.enabled} onChange={value=>change('wow64',value)}/>
    <Note>实际效果取决于游戏、驱动及 Proton 版本，并非越多开启越好。</Note>
   </Section>
   <Section title="Steam 兼容工具">
    <Setting name="tool" label="此游戏使用的工具" value={editor.draft.tool} options={toolOptions} disabled={locked} onChange={value=>change('tool',value)}/>
    {!!editor.state.effective.windowsCompatTool&&<Note>Armada 默认：{String(editor.state.effective.windowsCompatTool)}</Note>}
    <Note>原生 Linux 游戏通常保持默认；新装工具需先由 Steam 识别。</Note>
    <Disclosure id={`launch-options-${appid}`} title="查看已有启动参数"><div className="ac-path">{editor.steam.launch_options||'尚未设置启动参数'}</div><Note>应用设置会保留这些参数，并接入 Armada 启动器。</Note></Disclosure>
   </Section>
   <Section title="保存与恢复">
    {changes.length>0?<div className="ac-draft-bar" role="status"><Icon name="clock" size={17}/><span>{changes.length} 项修改未应用<br/>{changes.join(' · ')}</span></div>:<Note>当前显示已读取的配置。应用后会检查 Steam 设置并接入启动器。</Note>}
    <Action variant="primary" icon="check" focusKey="compat-apply" disabled={locked||!editor.state.wrapper_available} onClick={event=>confirm(event)}>应用此游戏设置</Action>
    {changes.length>0&&<Action variant="ghost" disabled={locked} onClick={()=>setEditors(previous=>({...previous,[appid]:compatibilityEditor(editor.state,editor.steam)}))}>放弃未应用修改</Action>}
    <Action variant="ghost" icon="restore" focusKey="compat-restore" disabled={locked||!editor.state.restore_available} onClick={event=>confirm(event,true)}>恢复本插件修改前的配置</Action>
    <Note>不打断运行中的游戏。恢复时保留其他程序后续改动的字段。</Note>
   </Section>
  </>}
 </>;
}
