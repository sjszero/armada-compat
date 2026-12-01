import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import ts from 'typescript';
let {outputText}=ts.transpileModule(readFileSync(new URL('../src/uiState.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}});
const guidance=ts.transpileModule(readFileSync(new URL('../src/componentGuidance.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
outputText=outputText.replace("'./componentGuidance'",JSON.stringify('data:text/javascript;base64,'+Buffer.from(guidance).toString('base64')));
let generation=0;
const fixture=()=>import('data:text/javascript;base64,'+Buffer.from(outputText).toString('base64')+'#'+generation++);
test('component jump publishes a complete immutable state in one notification',async()=>{
 const api=await fixture();const before=api.readUiState();const observed=[];
 api.setUiState('source','protonarmv8');
 const unsubscribe=api.subscribeUiState(()=>observed.push(api.readUiState()));
 assert.equal(api.openGameComponent('42','xinput'),true);
 assert.equal(observed.length,1);
 assert.equal(observed[0].tab,'games');assert.equal(observed[0].selection.selected,'42');
 assert.equal(observed[0].componentSelections['42'],'xinput');
 assert.equal(observed[0].disclosures['game-components-42'],true);
 assert.equal(observed[0].componentFocus,'42:xinput');assert.equal(observed[0].source,'protonarmv8');
 assert.equal(before.tab,'tools');assert.equal(before.selection,null);assert.deepEqual(before.componentSelections,{});
 assert.equal(api.openGameComponent('../42','xinput'),false);assert.equal(observed.length,1);
 api.setUiState('tab','games');assert.equal(observed.length,1);unsubscribe();
});

test('native menu callback after unmount saves the game and original tab',async()=>{
 const api=await fixture();api.setUiState('tab','games');
 let oldRenders=0;const unmount=api.subscribeUiState(()=>oldRenders++);
 const onChange=value=>api.setUiState('selection',{selected:value,manual:''});
 unmount();onChange('413150');
 assert.equal(oldRenders,0);assert.equal(api.readUiState().tab,'games');
 assert.deepEqual(api.readUiState().selection,{selected:'413150',manual:''});
});
test('callback from old menu updates an already remounted subscriber',async()=>{
 const api=await fixture();const onChange=value=>api.setUiState('selection',{selected:value,manual:''});
 let renders=0;const unmount=api.subscribeUiState(()=>renders++);onChange('1070560');
 assert.equal(renders,1);assert.equal(api.readUiState().selection.selected,'1070560');unmount();
});
test('bootstrap cannot override a choice or an intentional clear',async()=>{
 const api=await fixture();api.initialiseGameSelection('413150');
 assert.equal(api.readUiState().selection.selected,'413150');
 api.setUiState('selection',{selected:'',manual:'570'});api.initialiseGameSelection('413150');
 assert.equal(api.readUiState().selection.manual,'570');
 api.setUiState('selection',{selected:'',manual:''});api.initialiseGameSelection('413150');
 assert.deepEqual(api.readUiState().selection,{selected:'',manual:''});
});
test('version refetch preserves each upstream choice rather than first entry',async()=>{
 const api=await fixture();api.setUiState('source','protonarmv8');
 api.setUiState('releaseSelections',{cachyos:'second',protonarmv8:'deck'});
 assert.equal(api.retainAvailableRelease('cachyos',[{id:'first'},{id:'second'}]),'second');
 assert.equal(api.retainAvailableRelease('protonarmv8',[{id:'deck-new'},{id:'deck'}]),'deck');
 assert.equal(api.readUiState().source,'protonarmv8');
 assert.deepEqual(api.readUiState().releaseSelections,{cachyos:'second',protonarmv8:'deck'});
});
test('removed release falls back safely including empty upstream',async()=>{
 const api=await fixture();api.setUiState('releaseSelections',{cachyos:'removed',protonarmv8:'keep'});
 assert.equal(api.retainAvailableRelease('cachyos',[{id:'valid'}]),'valid');
 assert.equal(api.retainAvailableRelease('cachyos',[]),'');
 assert.equal(api.readUiState().releaseSelections.protonarmv8,'keep');
});
test('log mode and download routes survive and stay scoped by release',async()=>{
 const api=await fixture();api.setUiState('withGame',true);
 api.setUiState('preferredRoutes',{'cachyos:one':'monlor'});
 api.setUiState('preferredRoutes',previous=>({...previous,'protonarmv8:two':'github'}));
 assert.equal(api.readUiState().withGame,true);
 assert.deepEqual(api.readUiState().preferredRoutes,{'cachyos:one':'monlor','protonarmv8:two':'github'});
});
test('recovery status and result stay scoped by AppID across remounts',async()=>{
 const api=await fixture();
 api.setUiState('gameRecoveries',{'42':{game:{appid:'42',name:'Test'},restore_available:true}});
 const oldCallback=()=>api.setUiState('recoveryMessages',previous=>({...previous,'42':'restored'}));
 const unmount=api.subscribeUiState(()=>{});unmount();
 api.setUiState('gameRecoveries',previous=>({...previous,'43':{game:{appid:'43',name:'Other'},restore_available:false}}));
 oldCallback();
 assert.equal(api.readUiState().gameRecoveries['42'].restore_available,true);
 assert.equal(api.readUiState().gameRecoveries['43'].restore_available,false);
 assert.equal(api.readUiState().recoveryMessages['42'],'restored');
});
test('diagnostic cache and recovery messages remain available after panel remount',async()=>{
 const api=await fixture();api.setUiState('diagnostics',{'42':{game:{appid:'42'},notes:['saved']}});
 api.setUiState('recoveryMessages',{'42':'restored'});api.setUiState('tab','logs');
 assert.equal(api.readUiState().diagnostics['42'].notes[0],'saved');
 assert.equal(api.readUiState().recoveryMessages['42'],'restored');
});
test('confirmation callbacks keep job progress and errors after unmount',async()=>{
 const api=await fixture();api.setUiState('busy',true);
 api.setUiState('job',{status:'running',kind:'install'});
 assert.equal(api.readUiState().busy,true);assert.equal(api.readUiState().job.kind,'install');
 api.setUiState('message','download failed');api.setUiState('busy',false);
 assert.equal(api.readUiState().message,'download failed');assert.equal(api.readUiState().busy,false);
});
test('disclosure state survives a native menu and preserves independent sections',async()=>{
 const api=await fixture();
 api.setUiState('disclosures',{'installed-tools':true,'memory-policy':false});
 const oldCallback=()=>api.setUiState('disclosures',previous=>({...previous,'manual-appid':true}));
 const unmount=api.subscribeUiState(()=>{});unmount();oldCallback();
 assert.deepEqual(api.readUiState().disclosures,{'installed-tools':true,'memory-policy':false,'manual-appid':true});
 api.setUiState('disclosures',previous=>({...previous,'installed-tools':false}));
 assert.equal(api.readUiState().disclosures['manual-appid'],true);
});
test('component selection survives an old native callback and stays scoped by AppID',async()=>{
 const api=await fixture();
 const oldCallback=value=>api.setUiState('componentSelections',previous=>({...previous,'42':value}));
 const unmount=api.subscribeUiState(()=>{});unmount();
 api.setUiState('componentSelections',{'43':'cjkfonts'});
 oldCallback('xinput');api.setUiState('tab','logs');api.setUiState('tab','games');
 assert.deepEqual(api.readUiState().componentSelections,{'42':'xinput','43':'cjkfonts'});
 let renders=0;const remount=api.subscribeUiState(()=>renders++);
 oldCallback('vcrun2013');assert.equal(renders,1);
 assert.deepEqual(api.readUiState().componentSelections,{'42':'vcrun2013','43':'cjkfonts'});remount();
});