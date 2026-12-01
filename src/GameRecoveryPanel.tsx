import { ConfirmModal, showModal } from '@decky/ui';
import { useEffect, useState } from 'react';
import { finishGameRestore, getGameRecovery, restoreGameCompatibility } from './backend';
import { rememberPanelFocus, returnToPanel } from './panelReturn';
import { readSteamCompatibility, writeSteamCompatibility } from './steamCompatibility';
import { useUiState } from './useUiState';
import { Action, Card, Disclosure, Note, Section } from './ui';
import type { Act } from './ui';

export function GameRecoveryPanel({appid,busy,act}:{appid:string;busy:boolean;act:Act}) {
 const [states,setStates]=useUiState('gameRecoveries');
 const [messages,setMessages]=useUiState('recoveryMessages');
 const [loading,setLoading]=useState(true);
 const [error,setError]=useState('');
 const state=states[appid];
 const load=async()=>{
  const value=await getGameRecovery(appid);
  setStates(previous=>({...previous,[appid]:value}));
 };
 useEffect(()=>{
  let live=true;
  getGameRecovery(appid).then(value=>{
   if(live)setStates(previous=>({...previous,[appid]:value}));
  }).catch(e=>{if(live)setError(String(e));}).finally(()=>{if(live)setLoading(false);});
  return()=>{live=false;};
 },[appid]);
 const restore=async()=>{
  setMessages(previous=>({...previous,[appid]:''}));
  try{
   const current=await readSteamCompatibility(appid);
   const result=await restoreGameCompatibility(appid,current);
   await writeSteamCompatibility(appid,result.steam,current,!!result.state.game.non_steam);
   const value=await finishGameRestore(appid,result.token);
   setStates(previous=>({...previous,[appid]:value}));
   setMessages(previous=>({...previous,[appid]:result.preserved.length?`已恢复旧版设置。保留了其他程序后续修改的项目：${result.preserved.join('、')}`:'已恢复旧版插件修改前的设置。后续兼容性设置请在 Armada Control 管理。'}));
  }catch(e){await load().catch(()=>{});throw e;}
 };
 const confirm=(event:MouseEvent)=>{
  const button=event.currentTarget as HTMLButtonElement;rememberPanelFocus(button);
  showModal(<ConfirmModal onCancel={returnToPanel} strTitle="恢复旧版插件设置" strDescription="按旧版备份恢复本插件改过的 Armada 与 Steam 字段，保留其他程序后续修改的值。下次启动游戏时生效。" onOK={()=>{void act(restore);returnToPanel();}}/>,button.ownerDocument.defaultView||undefined,{strTitle:'Armada Compat',bNeverPopOut:true});
 };
 if(!state?.restore_available&&!error&&!messages[appid])return null;
 return <Section title="旧版设置恢复">
  {messages[appid]&&<div role="status"><Card title="恢复结果" tone="success"><Note>{messages[appid]}</Note></Card></div>}
  {error&&<Card title="旧版恢复记录暂不可用" tone="warning"><Note>{error}</Note><Action disabled={busy||loading} onClick={()=>void act(async()=>{await load();setError('');})}>重新读取恢复记录</Action></Card>}
  {state?.restore_available&&<Disclosure id={`legacy-recovery-${appid}`} title="恢复旧版 Compat 修改前的配置">
   <Note>此游戏有旧版插件保存的原配置。现有设置继续生效；后续编辑统一在 Armada Control 管理。</Note>
   <Action variant="ghost" icon="restore" focusKey="compat-restore" disabled={busy||loading} onClick={confirm}>恢复旧版修改前的配置</Action>
  </Disclosure>}
 </Section>;
}
