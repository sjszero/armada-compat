import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import ts from 'typescript';
const {outputText}=ts.transpileModule(readFileSync(new URL('../src/panelNavigation.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}});
const {watchPanelNavigation,focusPanelPage}=await import('data:text/javascript;base64,'+Buffer.from(outputText).toString('base64'));
function fixture(){
 const root=new EventTarget(),view=new EventTarget(),selections=[],focus=[];
 let page='tools';
 root.ownerDocument={defaultView:view};root.contains=target=>target===root;
 root.querySelector=selector=>({focus:options=>focus.push({selector,options})});
 const cleanup=watchPanelNavigation(root,{pages:['tools','games','logs','memory'],left:5,right:6,readPage:()=>page,selectPage:value=>{page=value;selections.push(value);}});
 function event(type,button,repeat=false){const e=new CustomEvent(type,{cancelable:true,detail:{button,is_repeat:repeat}});root.dispatchEvent(e);return e;}
 const down=(button,repeat=false)=>event('vgp_onbuttondown',button,repeat),up=button=>event('vgp_onbuttonup',button);
 const press=button=>{down(button);up(button);};
 return {root,view,focus,selections,cleanup,down,up,press,page:()=>page};
}
test('one R1/L1 press advances one page in visual order with wraparound',()=>{
 const f=fixture();for(const button of [6,6,6,6,5,5,5,5])f.press(button);
 assert.deepEqual(f.selections,['games','logs','memory','tools','memory','logs','games','tools']);f.cleanup();
});
test('several presses before a render read the latest store value',()=>{
 const f=fixture();f.press(6);f.press(6);f.press(6);assert.equal(f.page(),'memory');f.cleanup();
});
test('long hold ignores repeat events and duplicate downs without repeat flags',()=>{
 const f=fixture();f.down(6);for(let i=0;i<8;i++){f.down(6,true);f.down(6);}
 assert.deepEqual(f.selections,['games']);f.up(6);f.press(6);assert.equal(f.page(),'logs');f.cleanup();
});
test('an orphan repeat is consumed without navigating',()=>{
 const f=fixture();assert.equal(f.down(5,true).defaultPrevented,true);assert.equal(f.page(),'tools');f.press(5);assert.equal(f.page(),'memory');f.cleanup();
});
test('both down and up are consumed while unrelated inputs remain untouched',()=>{
 const f=fixture();assert.equal(f.down(6).defaultPrevented,true);assert.equal(f.up(6).defaultPrevented,true);
 for(const b of [1,2,7,8,9,10,11,12]){assert.equal(f.down(b).defaultPrevented,false);assert.equal(f.up(b).defaultPrevented,false);}
 assert.deepEqual(f.selections,['games']);f.cleanup();
});
test('simultaneous opposing shoulders do not oscillate between pages',()=>{
 const f=fixture();f.down(6);f.down(5);f.down(5,true);f.up(6);f.down(5,true);f.up(5);
 assert.deepEqual(f.selections,['games']);f.press(5);assert.equal(f.page(),'tools');f.cleanup();
});
test('window blur clears a held button when its release occurs elsewhere',()=>{
 const f=fixture();f.down(6);f.view.dispatchEvent(new Event('blur'));f.press(6);assert.equal(f.page(),'logs');f.cleanup();
});
test('focus moves within the plugin preserve held state, leaving clears it',()=>{
 const f=fixture();f.down(6);let e=new Event('focusout');Object.defineProperty(e,'relatedTarget',{value:f.root});f.root.dispatchEvent(e);f.down(6);assert.equal(f.page(),'games');
 e=new Event('focusout');Object.defineProperty(e,'relatedTarget',{value:null});f.root.dispatchEvent(e);f.press(6);assert.equal(f.page(),'logs');f.cleanup();
});
test('cleanup removes all handlers and remounting does not duplicate navigation',()=>{
 const f=fixture();f.cleanup();assert.equal(f.down(6).defaultPrevented,false);assert.equal(f.up(6).defaultPrevented,false);assert.equal(f.page(),'tools');
 const cleanup=watchPanelNavigation(f.root,{pages:['tools','games'],left:5,right:6,readPage:f.page,selectPage:page=>f.selections.push(page)});f.press(6);assert.deepEqual(f.selections,['games']);cleanup();
});
test('focus restoration prevents ancestor scrolling and tolerates missing nodes',()=>{
 const f=fixture();focusPanelPage(f.root,'logs');assert.deepEqual(f.focus,[{selector:'[data-ac-page="logs"]',options:{preventScroll:true}}]);
 focusPanelPage(null,'tools');f.root.querySelector=()=>null;assert.doesNotThrow(()=>focusPanelPage(f.root,'tools'));f.cleanup();
});
test('missing plugin root installs nothing',()=>assert.doesNotThrow(()=>watchPanelNavigation(null,{})()));
