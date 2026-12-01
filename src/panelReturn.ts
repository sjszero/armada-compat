import { findSP, Navigation, QuickAccessTab } from '@decky/ui';
type ReturnPoint={document:Document;page:string;key:string;scrollTop:number};
let point:ReturnPoint|null=null;
let timer:number|undefined;
let menuObserver:MutationObserver|undefined;
export function rememberPanelFocus(element:HTMLElement|null) {
 const root=element?.closest<HTMLElement>('.armada-compat');
 const key=element?.closest<HTMLElement>('[data-ac-focus]')?.dataset.acFocus;
 if(root&&key)point={document:root.ownerDocument,page:root.dataset.page||'',key,scrollTop:root.querySelector('.ac-body')?.scrollTop||0};
}
function restore(root:HTMLElement) {
 if(!point||root.dataset.page!==point.page)return false;
 const anchor=Array.from(root.querySelectorAll<HTMLElement>('[data-ac-focus]')).find(element=>element.dataset.acFocus===point?.key);
 const target=anchor?.matches('button,input,[role=combobox]')?anchor:anchor?.querySelector<HTMLElement>('[role=combobox],button,input');
 if(!target||target.matches(':disabled'))return false;
 target.focus({preventScroll:true});
 const scrollTop=point.scrollTop;const body=root.querySelector('.ac-body');if(body)body.scrollTop=scrollTop;
 // Steam schedules its own focus scroll after React commits. Restore afterwards.
 root.ownerDocument.defaultView?.setTimeout(()=>{if(root.isConnected&&root.ownerDocument.activeElement===target&&body)body.scrollTop=scrollTop;},0);
 point=null;return true;
}
export function watchPanelReturn(root:HTMLElement|null) {
 if(!root||!point||restore(root))return()=>{};
 const observer=new MutationObserver(()=>{if(restore(root))observer.disconnect();});
 observer.observe(root,{childList:true,subtree:true,attributes:true,attributeFilter:['disabled']});
 return()=>observer.disconnect();
}
export function watchPanelMenu() {
 menuObserver?.disconnect();
 const document=findSP()?.document;if(!document)return;
 let menu:Element|null=null;
 const check=()=>{
  if(!point){menuObserver?.disconnect();return;}
  if(!menu){const option=document.querySelector('[role=option]');menu=option?.closest('[role=menu],[role=listbox]')||option?.parentElement||null;}
  else if(!menu.isConnected){menuObserver?.disconnect();returnToPanel();}
 };
 menuObserver=new MutationObserver(check);menuObserver.observe(document.body,{childList:true,subtree:true});check();
}
export function returnToPanel() {
 // Native callbacks run before Steam finishes closing its menu/modal.
 if(timer!==undefined)window.clearTimeout(timer);
 timer=window.setTimeout(()=>{
  timer=undefined;if(!point)return;
  const root=point.document.querySelector<HTMLElement>('.armada-compat');
  if(root)restore(root);else Navigation.OpenQuickAccessMenu(QuickAccessTab.Decky);
 },100);
}
export function clearPanelReturn() {menuObserver?.disconnect();menuObserver=undefined;if(timer!==undefined)window.clearTimeout(timer);timer=undefined;point=null;}
