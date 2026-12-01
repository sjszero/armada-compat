import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import ts from 'typescript';
const {outputText}=ts.transpileModule(readFileSync(new URL('../src/panelLayout.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}});
const {fitPanelToHost}=await import('data:text/javascript;base64,'+Buffer.from(outputText).toString('base64'));
function style(initial={}){
 const values=new Map(Object.entries(initial).map(([key,value])=>[key,{value,priority:''}]));
 return {getPropertyValue:key=>values.get(key)?.value||'',getPropertyPriority:key=>values.get(key)?.priority||'',setProperty:(key,value,priority='')=>values.set(key,{value,priority})};
}
function fixture(height='100%'){
 const instances=[],listeners=new Map();
 const view={getComputedStyle:e=>({overflowY:e.overflow||'visible'}),addEventListener:(name,fn)=>listeners.set(name,fn),removeEventListener:(name,fn)=>{if(listeners.get(name)===fn)listeners.delete(name);},ResizeObserver:class{
  constructor(callback){this.callback=callback;instances.push(this);}observe(element){this.element=element;}disconnect(){this.disconnected=true;}
 }};
 const parent={overflow:'auto',parentElement:null,scrollTop:34,clientHeight:588,style:style(),getBoundingClientRect:()=>({top:14})};
 const host={parentElement:parent,style:style({'height':height,'padding-top':'16px'})};
 const root={parentElement:host,ownerDocument:{defaultView:view},style:style(),getBoundingClientRect:()=>({top:64-parent.scrollTop})};
 return {root,host,parent,view,instances,listeners};
}
test('missing root, window, or scrolling ancestor has no side effects',()=>{
 assert.doesNotThrow(()=>fitPanelToHost(null)());
 const f=fixture();f.root.ownerDocument.defaultView=null;fitPanelToHost(f.root)();assert.equal(f.host.style.getPropertyValue('height'),'100%');
 const g=fixture();g.parent.overflow='visible';fitPanelToHost(g.root)();assert.equal(g.host.style.getPropertyValue('height'),'100%');assert.equal(g.instances.length,0);
});
test('Decky percentage host fits content without changing shared ancestors',()=>{
 const f=fixture();const cleanup=fitPanelToHost(f.root);
 assert.equal(f.host.style.getPropertyValue('height'),'auto');assert.equal(f.host.style.getPropertyValue('padding-top'),'16px');
 assert.equal(f.parent.style.getPropertyValue('height'),'');assert.equal(f.parent.scrollTop,0);assert.equal(f.root.style.getPropertyValue('--ac-height'),'522px');cleanup();
});
test('outer resize and window resize update only the bounded panel height',()=>{
 const f=fixture();const cleanup=fitPanelToHost(f.root);
 assert.equal(f.instances[0].element,f.parent);f.parent.clientHeight=700;f.parent.scrollTop=12;f.instances[0].callback();assert.equal(f.root.style.getPropertyValue('--ac-height'),'634px');
 f.parent.clientHeight=500;f.listeners.get('resize')();assert.equal(f.root.style.getPropertyValue('--ac-height'),'434px');cleanup();
});
test('cleanup restores original host value and priority and removes observers',()=>{
 const f=fixture();f.host.style.setProperty('height','100%','important');const cleanup=fitPanelToHost(f.root);cleanup();
 assert.equal(f.host.style.getPropertyValue('height'),'100%');assert.equal(f.host.style.getPropertyPriority('height'),'important');assert.equal(f.host.style.getPropertyValue('padding-top'),'16px');
 assert.equal(f.instances[0].disconnected,true);assert.equal(f.listeners.has('resize'),false);
});
test('a direct scrolling host is never resized to auto',()=>{
 const f=fixture();f.root.parentElement=f.parent;f.parent.style.setProperty('height','100%');const cleanup=fitPanelToHost(f.root);
 assert.equal(f.parent.style.getPropertyValue('height'),'100%');cleanup();assert.equal(f.parent.style.getPropertyValue('height'),'100%');
});
test('non-percentage host layouts remain untouched',()=>{
 for(const height of ['', 'auto','400px','80vh']){const f=fixture(height);const cleanup=fitPanelToHost(f.root);assert.equal(f.host.style.getPropertyValue('height'),height);cleanup();assert.equal(f.host.style.getPropertyValue('height'),height);}
});
test('cleanup preserves a later external host edit',()=>{
 const f=fixture();const cleanup=fitPanelToHost(f.root);f.host.style.setProperty('height','75vh');cleanup();assert.equal(f.host.style.getPropertyValue('height'),'75vh');
});