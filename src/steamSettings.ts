// Capability adapters: only explicitly recognized getter/setter shapes may write.
const keys=['library_low_perf_mode','library_low_bandwidth_mode','library_disable_community_content','accessibility_reduce_motion'] as const;
type Key=typeof keys[number];
type Values=Record<Key,boolean>;
const backupKey='armada-compat-lightweight-settings-v1';
let changing=false;
function setting(key:Key):{value:boolean;set:(value:boolean)=>unknown} {
 const store=(window as any).settingsStore;
 if(typeof store?.GetClientSetting!=='function')throw Error('STEAM_API：当前 Steam 未提供可用的设置接口；已停止写入');
 const raw=store.GetClientSetting(key);
 if(Array.isArray(raw)&&typeof raw[0]==='boolean'&&typeof raw[1]==='function')return {value:raw[0],set:raw[1]};
 if(raw&&typeof raw.value==='boolean'&&typeof raw.setValue==='function')return {value:raw.value,set:raw.setValue.bind(raw)};
 throw Error(`STEAM_API：Steam 不支持设置 ${key} 或接口形状已变化；请更新插件后重试`);
}
function values():Values {
 return Object.fromEntries(keys.map(key=>[key,setting(key).value])) as Values;
}
function backup():Values|null {
 const text=localStorage.getItem(backupKey);if(!text)return null;
 let value:any;
 try{value=JSON.parse(text);}catch{throw Error('STATE_SCHEMA：轻量设置备份损坏；保留备份并停止写入');}
 if(!value||typeof value!=='object'||![undefined,1].includes(value.schema_version)||!keys.every(key=>typeof value[key]==='boolean'))throw Error('STATE_SCHEMA：轻量设置备份版本不支持或不完整；请保留备份');
 return value;
}
export function lightweightState() {
 const current=values();
 return {active:keys.every(key=>current[key]),restorable:!!backup()};
}
export async function setLightweight(enabled:boolean) {
 if(changing)throw Error('STEAM_BUSY：设置操作正在进行，请稍后重试');
 changing=true;
 try {
  const before=values(); // Validate every getter AND setter before saving or mutating.
  const saved=backup();
  const target=enabled?Object.fromEntries(keys.map(key=>[key,true])) as Values:saved;
  if(!target)throw Error('没有本插件保存的原设置');
  if(enabled&&!saved)localStorage.setItem(backupKey,JSON.stringify({...before,schema_version:1}));
  try {
   for(const key of keys){
    if(before[key]===target[key])continue;
    if(await setting(key).set(target[key])===false)throw Error(`Steam 拒绝保存 ${key}`);
   }
   const deadline=Date.now()+5000;
   while(keys.some(key=>values()[key]!==target[key])){
    if(Date.now()>deadline)throw Error('Steam 设置回读超时');
    await new Promise(resolve=>setTimeout(resolve,100));
   }
  } catch(error) {
   throw Error(`STEAM_RESTORE：${String(error)}；${enabled?'部分设置可能已生效':'恢复未完成'}，原备份已保留。请检查 Steam 设置，接口恢复后再次点击恢复`);
  }
  if(!enabled)localStorage.removeItem(backupKey);
  return lightweightState();
 } finally {changing=false;}
}