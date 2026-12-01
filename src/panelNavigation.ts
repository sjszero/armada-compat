import type { Page } from './uiState';

type ShoulderEvent=CustomEvent<{button:number;is_repeat?:boolean}>;
type Navigation={
 pages:readonly Page[];
 left:number;
 right:number;
 readPage:()=>Page;
 selectPage:(page:Page)=>void;
};

/** Move focus off content before React removes it, without scrolling any ancestor. */
export function focusPanelPage(root:HTMLElement|null,page:Page) {
 root?.querySelector<HTMLButtonElement>(`[data-ac-page="${page}"]`)?.focus({preventScroll:true});
}

/** Own the complete shoulder press inside this plugin, before child/native handlers. */
export function watchPanelNavigation(root:HTMLElement|null,navigation:Navigation):()=>void {
 if(!root)return()=>{};
 const held=new Set<number>();
 const capture={capture:true};
 const isShoulder=(button:number)=>button===navigation.left||button===navigation.right;
 const down=(event:Event)=>{
  const e=event as ShoulderEvent,button=e.detail?.button;
  if(!isShoulder(button))return;
  e.preventDefault();e.stopPropagation();
  if(e.detail.is_repeat||held.has(button))return;
  const alreadyHeld=held.size>0;held.add(button);
  if(alreadyHeld)return;
  // Read the store for every press: React may batch several presses in one render.
  const index=navigation.pages.indexOf(navigation.readPage());
  if(index<0||!navigation.pages.length)return;
  const direction=button===navigation.right?1:-1;
  navigation.selectPage(navigation.pages[(index+direction+navigation.pages.length)%navigation.pages.length]);
 };
 const up=(event:Event)=>{
  const e=event as ShoulderEvent,button=e.detail?.button;
  if(!isShoulder(button))return;
  e.preventDefault();e.stopPropagation();held.delete(button);
 };
 const reset=()=>held.clear();
 const leave=(event:Event)=>{if(!root.contains((event as FocusEvent).relatedTarget as Node|null))reset();};
 const view=root.ownerDocument.defaultView;
 root.addEventListener('vgp_onbuttondown',down,capture);
 root.addEventListener('vgp_onbuttonup',up,capture);
 root.addEventListener('focusout',leave);
 view?.addEventListener('blur',reset);
 return()=>{
  reset();root.removeEventListener('vgp_onbuttondown',down,capture);
  root.removeEventListener('vgp_onbuttonup',up,capture);root.removeEventListener('focusout',leave);
  view?.removeEventListener('blur',reset);
 };
}