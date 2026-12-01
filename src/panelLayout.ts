/** Keep Decky's outer panel still; only .ac-body owns content scrolling. */
export function fitPanelToHost(element:HTMLElement|null):()=>void {
 if(!element)return()=>{};
 const view=element.ownerDocument.defaultView;if(!view)return()=>{};
 const host=element.parentElement;
 let scroller=host;
 while(scroller&&!/(auto|scroll)/.test(view.getComputedStyle(scroller).overflowY))scroller=scroller.parentElement;
 if(!scroller)return()=>{};
 const parent=scroller;
 const height=host?.style.getPropertyValue('height')||'';
 const priority=host?.style.getPropertyPriority('height')||'';
 // Decky's height:100% wrapper also has top padding and a preceding title.
 // Its resulting overflow scrolls the whole plugin, even with a bounded body.
 // Adjust only this plugin's direct host, never a shared scrolling container.
 const fitHost=host!==null&&host!==parent&&height==='100%';
 if(fitHost)host.style.setProperty('height','auto');
 parent.scrollTop=0;
 const resize=()=>{
  const top=element.getBoundingClientRect().top-parent.getBoundingClientRect().top+parent.scrollTop;
  element.style.setProperty('--ac-height',`${Math.max(180,parent.clientHeight-top-16)}px`);
 };
 resize();
 const observer=new view.ResizeObserver(resize);observer.observe(parent);
 view.addEventListener('resize',resize);
 return()=>{
  observer.disconnect();view.removeEventListener('resize',resize);
  // Do not overwrite a host change made by Decky after this effect mounted.
  if(fitHost&&host.style.getPropertyValue('height')==='auto'&&!host.style.getPropertyPriority('height'))host.style.setProperty('height',height,priority);
 };
}
