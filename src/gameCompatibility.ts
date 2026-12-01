import type { Compatibility, SteamCompatibilityState } from './backend';

export const INHERIT='__inherit__';
export type CompatibilityDraft={box64Profile:string;fexProfile:string;wined3d:string;wow64:string;graphics:string;tool:string;enabled:boolean};
export type CompatibilityEditor={state:Compatibility;steam:SteamCompatibilityState;draft:CompatibilityDraft};
const own=(obj:Record<string,unknown>,key:string)=>Object.prototype.hasOwnProperty.call(obj,key)?String(obj[key]):INHERIT;
export function compatibilityEditor(state:Compatibility,steam:SteamCompatibilityState):CompatibilityEditor {
 const env=(state.local.env||{}) as Record<string,unknown>;
 return {state,steam,draft:{box64Profile:own(state.local,'box64Profile'),fexProfile:own(state.local,'fexProfile'),
  wined3d:own(env,'PROTON_USE_WINED3D'),wow64:own(env,'PROTON_USE_WOW64'),graphics:own(env,'MESA_LOADER_DRIVER_OVERRIDE'),
  tool:steam.tool||'__steam_default__',enabled:state.local.enabled!==false}};
}
export function compatibilityPatch(editor:CompatibilityEditor):Record<string,unknown> {
 const original=compatibilityEditor(editor.state,editor.steam).draft;
 const patch:Record<string,unknown>={};
 for(const key of ['box64Profile','fexProfile'] as const)if(editor.draft[key]!==original[key])patch[key]=editor.draft[key]===INHERIT?null:editor.draft[key];
 if(editor.draft.enabled!==original.enabled)patch.enabled=editor.draft.enabled;
 const env:Record<string,string|null>={};
 for(const [key,name] of [['wined3d','PROTON_USE_WINED3D'],['wow64','PROTON_USE_WOW64'],['graphics','MESA_LOADER_DRIVER_OVERRIDE']] as const){
  if(editor.draft[key]!==original[key])env[name]=editor.draft[key]===INHERIT?null:editor.draft[key];
 }
 if(Object.keys(env).length)patch.env=env;
 return patch;
}

// UI-only summary; applying still uses the existing field-level patch contract.
export function compatibilityChanges(editor:CompatibilityEditor):string[] {
 const original=compatibilityEditor(editor.state,editor.steam).draft;
 const labels:Record<keyof CompatibilityDraft,string>={box64Profile:'Box64',fexProfile:'FEX',wined3d:'DirectX 转译',wow64:'WoW64',graphics:'OpenGL 驱动',tool:'Proton 工具',enabled:'游戏覆盖'};
 return (Object.keys(labels) as (keyof CompatibilityDraft)[]).filter(key=>editor.draft[key]!==original[key]).map(key=>labels[key]);
}
