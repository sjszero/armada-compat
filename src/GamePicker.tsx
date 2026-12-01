import { DropdownItem, TextField } from '@decky/ui';
import { useRef } from 'react';
import { rememberPanelFocus, returnToPanel, watchPanelMenu } from './panelReturn';
import type { Bootstrap } from './backend';
import { Card, Disclosure, Note } from './ui';

export type GameSelection={selected:string;manual:string};
export function selectedApp(selection:GameSelection) {return selection.manual.trim()||selection.selected;}
export function validApp(value:string) {return /^[1-9][0-9]{0,9}$/.test(value)&&Number(value)<=4294967295;}
export function GamePicker({config,value,onChange}:{config:Bootstrap;value:GameSelection;onChange:(value:GameSelection)=>void}) {
 const picker=useRef<HTMLDivElement>(null);
 return <div ref={picker} data-ac-focus="game-picker">
  {config.games.length>0?<div className="ac-field"><DropdownItem layout="below" childrenContainerWidth="max" onMenuWillOpen={show=>{rememberPanelFocus(picker.current?.querySelector('[role="combobox"]')||null);watchPanelMenu();show();}} label="已安装游戏 / 非 Steam 快捷方式" rgOptions={[{data:'',label:'请选择游戏'},...config.games.map(g=>({data:g.appid,label:`${g.name} · ${g.appid}`}))]} selectedOption={value.selected} onChange={o=>{onChange({selected:String(o.data),manual:''});returnToPanel();}}/></div>:<Card title="尚未扫描到已安装游戏">
   <Note>已检查 {config.libraries.length} 个 Steam 库。可重新扫描，或输入 AppID 检查已有配置与日志。</Note>
   {config.libraries.map(path=><div className="ac-path" key={path}>{path}</div>)}
  </Card>}
  <Disclosure id="manual-appid" title={value.manual?`手动 AppID · ${value.manual}`:'手动输入 AppID'} defaultOpen={!!value.manual||!config.games.length}><div className="ac-field"><TextField label="手动 AppID" value={value.manual} onChange={e=>onChange({selected:'',manual:e.target.value})} description="输入 Steam 商店 AppID；非 Steam 游戏使用其数字快捷方式 ID。"/>
  {value.manual.trim()&&!validApp(value.manual.trim())&&<Note>请输入有效的数字 AppID。</Note>}</div></Disclosure>
 </div>;
}