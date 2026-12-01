import type { Diagnostic, Job, MirrorStatus } from './backend';
import type { CompatibilityEditor } from './gameCompatibility';
import type { GameSelection } from './GamePicker';
import { componentIds } from './componentGuidance';
export type Page='tools'|'games'|'logs'|'memory';
export type UiState={
 tab:Page;selection:GameSelection|null;busy:boolean;message:string;job:Job;
 source:string;releaseSelections:Record<string,string>;expanded:string;
 mirrors:Record<string,MirrorStatus>;preferredRoutes:Record<string,string>;withGame:boolean;
 compatibilityEditors:Record<string,CompatibilityEditor>;compatibilityMessages:Record<string,string>;diagnostics:Record<string,Diagnostic>;
 disclosures:Record<string,boolean>;dismissedJob:string;componentSelections:Record<string,string>;componentFocus:string;
};
// Steam destroys the QuickAccess React tree while displaying native menus.
// Keep session choices outside that tree, including callbacks from an old mount.
let state:UiState={tab:'tools',selection:null,busy:false,message:'',job:{status:'idle'},
 source:'cachyos',releaseSelections:{},expanded:'',mirrors:{},preferredRoutes:{},withGame:false,
 compatibilityEditors:{},compatibilityMessages:{},diagnostics:{},disclosures:{},dismissedJob:'',componentSelections:{},componentFocus:''};
const listeners=new Set<()=>void>();
export const readUiState=()=>state;
export function subscribeUiState(listener:()=>void) {listeners.add(listener);return()=>{listeners.delete(listener);};}
function updateUiState(patch:Partial<UiState>) {
 if(Object.entries(patch).every(([key,value])=>Object.is(state[key as keyof UiState],value)))return;
 state={...state,...patch};
 for(const listener of listeners)listener();
}
export function setUiState<K extends keyof UiState>(key:K,action:UiState[K]|((previous:UiState[K])=>UiState[K])) {
 const value=typeof action==='function'?action(state[key]):action;
 updateUiState({[key]:value} as Pick<UiState,K>);
}
export function initialiseGameSelection(appid?:string) {
 if(state.selection===null)setUiState('selection',{selected:appid||'',manual:''});
}
export function retainAvailableRelease(source:string,releases:{id:string}[]) {
 const saved=state.releaseSelections[source];
 const next=releases.some(release=>release.id===saved)?saved:(releases[0]?.id||'');
 setUiState('releaseSelections',previous=>({...previous,[source]:next}));
 return next;
}
export function openGameComponent(appid:string,componentId:string) {
 if(!/^[1-9][0-9]{0,9}$/.test(appid)||Number(appid)>4294967295||!componentIds.has(componentId))return false;
 updateUiState({tab:'games',selection:{selected:appid,manual:''},componentFocus:appid+':'+componentId,
  componentSelections:{...state.componentSelections,[appid]:componentId},
  disclosures:{...state.disclosures,[`game-components-${appid}`]:true}});
 return true;
}