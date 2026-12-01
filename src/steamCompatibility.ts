import type { SteamCompatibilityState } from './backend';

export const FOLLOW_STEAM_COMPAT='__steam_default__';
const WRAPPER='/usr/libexec/armada/armada-game-launch';
const delay=(ms:number)=>new Promise(resolve=>window.setTimeout(resolve,ms));
type Details={strLaunchOptions?:string;strCompatToolName?:string;nCompatToolPriority?:number};
const apps=():any=>(window as any).SteamClient?.Apps;
function current(appid:string):Details|null {
 try { return (window as any).appDetailsStore?.GetAppDetails?.(Number(appid))||null; } catch { return null; }
}
function request(appid:string) {
 try{(window as any).appDetailsStore?.RequestAppDetails?.(Number(appid));}catch{/* Retry below. */}
}
export async function readSteamCompatibility(appid:string):Promise<SteamCompatibilityState> {
 let hasDetailsInterface=false;
 for(let i=0;i<20;i++){
  const store=(window as any).appDetailsStore;
  hasDetailsInterface=typeof store?.GetAppDetails==='function'&&typeof store?.RequestAppDetails==='function';
  if(hasDetailsInterface)request(appid);
  const value=current(appid);
  if(value&&typeof value.strLaunchOptions==='string')return {
   tool:Number(value.nCompatToolPriority||0)>=250?String(value.strCompatToolName||''):'',
   launch_options:value.strLaunchOptions,
  };
  await delay(100);
 }
 throw Error(hasDetailsInterface?
  'Steam 未就绪：尚未提供此游戏的启动设置，请在游戏库打开该游戏，等待详情加载后重试':
  'Steam 启动设置接口缺失（appDetailsStore.GetAppDetails）；请等待 Steam 加载，若持续出现请检查 Steam/Decky 版本兼容性');
}
export function planSteamCompatibility(before:SteamCompatibilityState,tool:string):SteamCompatibilityState {
 const options=before.launch_options;
 const launch_options=options.includes(WRAPPER)?options:options.includes('%command%')?
  options.replace('%command%',`${WRAPPER} %command%`):`${WRAPPER} %command%${options.trim()?' '+options.trim():''}`;
 return {launch_options,tool:tool===FOLLOW_STEAM_COMPAT?'':tool};
}
export async function writeSteamCompatibility(appid:string,target:SteamCompatibilityState,expected?:SteamCompatibilityState,shortcut=false):Promise<void> {
 const store=apps();
 const before=await readSteamCompatibility(appid);
 if(expected&&(['tool','launch_options'] as const).some(key=>before[key]!==expected[key]&&before[key]!==target[key]))throw Error('Steam 启动设置已被其他程序修改，请刷新后重试');
 if(before.launch_options!==target.launch_options){
  const method=shortcut?'SetShortcutLaunchOptions':'SetAppLaunchOptions';
  if(typeof store?.[method]!=='function')throw Error('Steam 启动选项接口不可用');
  if(await store[method](Number(appid),target.launch_options)===false)throw Error('Steam 拒绝保存启动选项');
 }
 if(before.tool!==target.tool){
  if(typeof store?.SpecifyCompatTool!=='function')throw Error('Steam 兼容工具接口不可用');
  if(await store.SpecifyCompatTool(Number(appid),target.tool)===false)throw Error('Steam 拒绝保存兼容工具');
 }
 for(let i=0;i<30;i++){
  const value=await readSteamCompatibility(appid);
  if(value.launch_options===target.launch_options&&value.tool===target.tool)return;
  await delay(100);
 }
 throw Error('Steam 设置回读未通过；新安装的 Proton 需要重启 Steam 后再选择，可重试或恢复原配置');
}