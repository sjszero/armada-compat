import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import ts from 'typescript';

const source=readFileSync(new URL('../src/steamSettings.ts',import.meta.url),'utf8');
const {outputText}=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}});
let generation=0;
async function fixture(initial={},failOn='') {
 const keys=['library_low_perf_mode','library_low_bandwidth_mode','library_disable_community_content','accessibility_reduce_motion'];
 const settings=Object.fromEntries(keys.map(key=>[key,initial[key]??false]));
 const saved=new Map();const writes=[];
 globalThis.localStorage={getItem:key=>saved.get(key)??null,setItem:(key,value)=>saved.set(key,value),removeItem:key=>saved.delete(key)};
 globalThis.window={settingsStore:{GetClientSetting(key){return [settings[key],async value=>{writes.push([key,value]);if(key===failOn)return false;settings[key]=value;return true}];}}};
 const api=await import(`data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}#${generation++}`);
 return {api,settings,saved,writes,keys};
}

test('enable, reload, and restore preserve the original mixed Steam settings',async()=>{
 const f=await fixture({library_low_perf_mode:true});
 assert.deepEqual(f.api.lightweightState(),{active:false,restorable:false});
 assert.deepEqual(await f.api.setLightweight(true),{active:true,restorable:true});
 assert.equal(f.writes.length,3);
 assert.equal(JSON.parse([...f.saved.values()][0]).library_low_perf_mode,true);
 const reloaded=await import(`data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}#reload`);
 assert.deepEqual(reloaded.lightweightState(),{active:true,restorable:true});
 await reloaded.setLightweight(false);
 assert.equal(f.settings.library_low_perf_mode,true);
 assert.equal(f.settings.library_low_bandwidth_mode,false);
 assert.equal(f.settings.accessibility_reduce_motion,false);
 assert.equal(f.saved.size,0);
});

test('partial native setter failure keeps a usable original backup',async()=>{
 const f=await fixture({},'library_disable_community_content');
 await assert.rejects(f.api.setLightweight(true),/拒绝保存/);
 assert.equal(f.settings.library_low_perf_mode,true);
 assert.equal(f.settings.library_disable_community_content,false);
 assert.equal(f.saved.size,1);
 assert.equal(JSON.parse([...f.saved.values()][0]).library_low_perf_mode,false);
 // Failed enable did not touch the failing key, so restoring needs no setter for it.
 await f.api.setLightweight(false);
 assert.ok(f.keys.every(key=>f.settings[key]===false));
 assert.equal(f.saved.size,0);
});

test('unsupported native settings fail before any mutation',async()=>{
 const f=await fixture();delete f.settings.accessibility_reduce_motion;
 await assert.rejects(f.api.setLightweight(true),/不支持设置/);
 assert.equal(f.writes.length,0);assert.equal(f.saved.size,0);
});

test('repeated enable cannot overwrite the original backup',async()=>{
 const f=await fixture();await f.api.setLightweight(true);await f.api.setLightweight(true);
 assert.equal(JSON.parse([...f.saved.values()][0]).library_low_perf_mode,false);
 await f.api.setLightweight(false);assert.ok(f.keys.every(key=>f.settings[key]===false));
});

test('restore without a plugin backup fails without changing Steam',async()=>{
 const f=await fixture();await assert.rejects(f.api.setLightweight(false),/没有本插件保存/);
 assert.equal(f.writes.length,0);
});