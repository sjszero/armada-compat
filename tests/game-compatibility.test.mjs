import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import ts from 'typescript';

async function load(name) {
 const source=readFileSync(new URL(`../src/${name}.ts`,import.meta.url),'utf8');
 const {outputText}=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}});
 return import(`data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}`);
}
const api=await load('steamCompatibility');
const editorApi=await load('gameCompatibility');
const wrapper='/usr/libexec/armada/armada-game-launch';
function fixture(options={}) {
 const details={strLaunchOptions:options.launch??'PROTON_LOG=1 %command% --custom',strCompatToolName:options.tool??'steamlinuxruntime',nCompatToolPriority:options.priority??85};
 const writes=[];
 const store={
  SetAppLaunchOptions:async(id,value)=>{writes.push(['launch',id,value]);if(options.failLaunch)return false;if(!options.ignoreLaunch)details.strLaunchOptions=value;},
  SpecifyCompatTool:async(id,value)=>{writes.push(['tool',id,value]);if(options.failTool)return false;details.strCompatToolName=value;details.nCompatToolPriority=value?250:85;},
 };
 globalThis.window={setTimeout:callback=>setImmediate(callback),SteamClient:{Apps:store},appDetailsStore:{RequestAppDetails(){},GetAppDetails(){return options.unavailable?null:details}}};
 return {details,writes,store};
}

test('launch wrapper preserves custom environment and arguments and remains idempotent',()=>{
 const before={tool:'old-proton',launch_options:'PROTON_LOG=1 MANGOHUD=1 %command% --custom "two words"'};
 const result=api.planSteamCompatibility(before,'new-proton');
 assert.equal(result.launch_options,`PROTON_LOG=1 MANGOHUD=1 ${wrapper} %command% --custom "two words"`);
 assert.deepEqual(api.planSteamCompatibility(result,'new-proton'),result);
 assert.deepEqual(before,{tool:'old-proton',launch_options:'PROTON_LOG=1 MANGOHUD=1 %command% --custom "two words"'});
});
test('empty or argument-only options get a command placeholder and default tool clears pinning',()=>{
 assert.deepEqual(api.planSteamCompatibility({tool:'old',launch_options:''},api.FOLLOW_STEAM_COMPAT),{tool:'',launch_options:`${wrapper} %command%`});
 assert.equal(api.planSteamCompatibility({tool:'',launch_options:'--custom 123'},'').launch_options,`${wrapper} %command% --custom 123`);
});
test('automatic Linux runtime is not mistaken for an explicitly pinned tool',async()=>{
 const f=fixture();
 assert.equal((await api.readSteamCompatibility('42')).tool,'');
 f.details.nCompatToolPriority=250;f.details.strCompatToolName='pinned-proton';
 assert.equal((await api.readSteamCompatibility('42')).tool,'pinned-proton');
});
test('native writes are verified and identical writes are skipped',async()=>{
 const f=fixture();const before=await api.readSteamCompatibility('42');const target=api.planSteamCompatibility(before,'test-proton');
 await api.writeSteamCompatibility('42',target,before);
 assert.deepEqual(await api.readSteamCompatibility('42'),target);
 assert.deepEqual(f.writes.map(value=>value[0]),['launch','tool']);
 await api.writeSteamCompatibility('42',target);assert.equal(f.writes.length,2);
});
test('non-Steam shortcuts use their native launch-options setter',async()=>{
 const f=fixture();
 f.store.SetShortcutLaunchOptions=async(id,value)=>{f.writes.push(['shortcut',id,value]);f.details.strLaunchOptions=value;};
 const before=await api.readSteamCompatibility('4000000000');const target=api.planSteamCompatibility(before,'');
 await api.writeSteamCompatibility('4000000000',target,before,true);
 assert.deepEqual(f.writes,[['shortcut',4000000000,target.launch_options]]);
 assert.deepEqual(await api.readSteamCompatibility('4000000000'),target);
});
test('partial setter failure is reported and original options can be restored',async()=>{
 const f=fixture({failTool:true});const before=await api.readSteamCompatibility('42');const target=api.planSteamCompatibility(before,'test-proton');
 await assert.rejects(api.writeSteamCompatibility('42',target,before),/拒绝保存兼容工具/);
 assert.equal(f.details.strLaunchOptions,target.launch_options);
 await api.writeSteamCompatibility('42',before);
 assert.deepEqual(await api.readSteamCompatibility('42'),before);
});
test('a native setter which silently ignores a write fails verification',async()=>{
 fixture({ignoreLaunch:true});const before=await api.readSteamCompatibility('42');
 await assert.rejects(api.writeSteamCompatibility('42',api.planSteamCompatibility(before,'')),/回读未通过/);
});
test('an external Steam change after the saved snapshot is preserved',async()=>{
 const f=fixture();const before=await api.readSteamCompatibility('42');const target=api.planSteamCompatibility(before,'test-proton');
 f.details.strLaunchOptions='EXTERNAL=1 %command%';
 await assert.rejects(api.writeSteamCompatibility('42',target,before),/其他程序修改/);
 assert.equal(f.writes.length,0);
 assert.equal(f.details.strLaunchOptions,'EXTERNAL=1 %command%');
});
test('unavailable Steam details fail before mutations',async()=>{
 const f=fixture({unavailable:true});
 await assert.rejects(api.readSteamCompatibility('42'),/Steam 未就绪.*未提供此游戏/);
 assert.equal(f.writes.length,0);
});

test('missing Steam detail methods give a distinct interface error before mutations',async()=>{
 for(const missing of ['store','GetAppDetails','RequestAppDetails']){
  const f=fixture({unavailable:true});
  if(missing==='store')delete window.appDetailsStore;else delete window.appDetailsStore[missing];
  await assert.rejects(api.writeSteamCompatibility('42',{tool:'new',launch_options:'new'}),/接口缺失.*appDetailsStore/);
  assert.equal(f.writes.length,0);
 }
});
test('Steam detail interface may arrive during startup before the polling deadline',async()=>{
 const f=fixture();const store=window.appDetailsStore;delete window.appDetailsStore;
 let ticks=0;window.setTimeout=callback=>setImmediate(()=>{if(++ticks===2)window.appDetailsStore=store;callback();});
 assert.equal((await api.readSteamCompatibility('42')).launch_options,f.details.strLaunchOptions);
 assert.equal(ticks,2);assert.equal(f.writes.length,0);
});
test('cached details can be read even when the optional refresh method is missing',async()=>{
 const f=fixture();delete window.appDetailsStore.RequestAppDetails;
 assert.equal((await api.readSteamCompatibility('42')).launch_options,f.details.strLaunchOptions);
});

test('untouched custom fields and inherited settings produce no Armada patch',()=>{
 const state={local:{custom:true,fexProfile:'external-custom',env:{OTHER:'keep',PROTON_USE_WOW64:null}}};
 const editor=editorApi.compatibilityEditor(state,{tool:'',launch_options:''});
 assert.deepEqual(editorApi.compatibilityPatch(editor),{});
 assert.equal(editor.draft.fexProfile,'external-custom');
 assert.equal(editor.draft.wow64,'null');
});
test('draft patch contains only edited fields and explicit inheritance removes overrides',()=>{
 const state={local:{fexProfile:'fast',env:{PROTON_USE_WINED3D:'1',OTHER:'keep'}}};
 const editor=editorApi.compatibilityEditor(state,{tool:'',launch_options:''});
 editor.draft.fexProfile=editorApi.INHERIT;editor.draft.wined3d=editorApi.INHERIT;editor.draft.graphics='zink';editor.draft.tool='new-proton';
 assert.deepEqual(editorApi.compatibilityPatch(editor),{fexProfile:null,env:{PROTON_USE_WINED3D:null,MESA_LOADER_DRIVER_OVERRIDE:'zink'}});
 assert.equal(state.local.env.OTHER,'keep');
});
test('disabled override can be enabled without replacing its other settings',()=>{
 const editor=editorApi.compatibilityEditor({local:{enabled:false,fexProfile:'compatible',env:{CUSTOM:'1'}}},{tool:'test-proton',launch_options:'custom'});
 assert.equal(editor.draft.enabled,false);editor.draft.enabled=true;
 assert.deepEqual(editorApi.compatibilityPatch(editor),{enabled:true});
});
test('pending change summary includes Steam-only edits and clears when reverted',()=>{
 const state={local:{fexProfile:'fast',env:{CUSTOM:'keep'}}};
 const editor=editorApi.compatibilityEditor(state,{tool:'',launch_options:'custom'});
 assert.deepEqual(editorApi.compatibilityChanges(editor),[]);
 editor.draft.tool='test-proton';
 assert.deepEqual(editorApi.compatibilityChanges(editor),['Proton 工具']);
 assert.deepEqual(editorApi.compatibilityPatch(editor),{});
 editor.draft.enabled=false;editor.draft.graphics='zink';
 assert.deepEqual(editorApi.compatibilityChanges(editor),['OpenGL 驱动','Proton 工具','游戏覆盖']);
 const reset=editorApi.compatibilityEditor(editor.state,editor.steam);
 assert.deepEqual(editorApi.compatibilityChanges(reset),[]);
 assert.equal(reset.draft.tool,'__steam_default__');
 assert.deepEqual(state.local,{fexProfile:'fast',env:{CUSTOM:'keep'}});
});
test('native FEX editor leaves container Box64 fields unmanaged',()=>{
 const state={local:{box64Profile:'fast',fexProfile:'default'}};
 const editor=editorApi.compatibilityEditor(state,{tool:'',launch_options:''});
 assert.equal(Object.hasOwn(editor.draft,'box64Profile'),false);
 editor.draft.fexProfile='compatible';
 assert.deepEqual(editorApi.compatibilityPatch(editor),{fexProfile:'compatible'});
 assert.deepEqual(editorApi.compatibilityChanges(editor),['FEX']);
 assert.equal(state.local.box64Profile,'fast');
});
