import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import ts from 'typescript';
const transpile=name=>ts.transpileModule(readFileSync(new URL('../src/'+name,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const url=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const guidanceUrl=url(transpile('componentGuidance.ts'));
const guidance=await import(guidanceUrl);
const stateSource=transpile('uiState.ts').replace("'./componentGuidance'",JSON.stringify(guidanceUrl));
let generation=0;
const fixture=()=>import(url(stateSource)+'#guidance'+generation++);

test('only a current allowlisted component ID produces an action',()=>{
 assert.equal(guidance.componentTarget({component_id:'d3dcompiler_47'}),'d3dcompiler_47');
 for(const item of [{component_id:'ucrt'},{component_id:'../../other'},{verb:'vcrun2022'},{}])assert.equal(guidance.componentTarget(item),'');
});
test('candidates merge repeated origins and retain first evidence',()=>{
 const findings=[{component_id:'vcrun2012',source:'proton-log'},{component_id:'',source:'installscript'},{component_id:'vcrun2012',source:'steam-depot'},{component_id:'d3dcompiler_47',source:'shipped-dll'}];
 assert.deepEqual(guidance.componentCandidates(findings),[findings[0],findings[3]]);
});
test('diagnostic action opens the same game and component in one notification',async()=>{
 const api=await fixture();api.setUiState('tab','logs');api.setUiState('selection',{selected:'43',manual:''});
 api.setUiState('componentSelections',{'43':'cjkfonts'});api.setUiState('disclosures',{'memory-policy':true});
 const views=[];const detach=api.subscribeUiState(()=>views.push(api.readUiState()));
 assert.equal(api.openGameComponent('42','d3dcompiler_47'),true);
 assert.equal(views.length,1);const next=views[0];
 assert.equal(next.tab,'games');assert.deepEqual(next.selection,{selected:'42',manual:''});
 assert.deepEqual(next.componentSelections,{'42':'d3dcompiler_47','43':'cjkfonts'});
 assert.equal(next.disclosures['game-components-42'],true);assert.equal(next.disclosures['memory-policy'],true);
 assert.equal(next.job.status,'idle');detach();
});
test('unsupported component or invalid AppID leaves all session state untouched',async()=>{
 const api=await fixture();const before=api.readUiState();
 for(const [id,component] of [['0','xinput'],['4294967296','xinput'],['../42','xinput'],['42','physx'],['42','']])assert.equal(api.openGameComponent(id,component),false);
 assert.strictEqual(api.readUiState(),before);
});
test('jump after panel unmount preserves drafts and does not start a job',async()=>{
 const api=await fixture();api.setUiState('compatibilityEditors',{'42':{draft:{box64Profile:'compatible'}}});
 const callback=()=>api.openGameComponent('42','xinput');const detach=api.subscribeUiState(()=>{});detach();
 callback();assert.equal(api.readUiState().tab,'games');
 assert.equal(api.readUiState().compatibilityEditors['42'].draft.box64Profile,'compatible');
 assert.deepEqual(api.readUiState().job,{status:'idle'});
});