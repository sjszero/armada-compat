import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import ts from 'typescript';
const source=readFileSync(new URL('../src/steamSettings.ts',import.meta.url),'utf8');
const {outputText}=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}});
let generation=0;
async function fixture(shape='array') {
 const keys=['library_low_perf_mode','library_low_bandwidth_mode','library_disable_community_content','accessibility_reduce_motion'];
 const settings=Object.fromEntries(keys.map(key=>[key,false]));const saved=new Map();const writes=[];
 globalThis.localStorage={getItem:key=>saved.get(key)??null,setItem:(key,value)=>saved.set(key,value),removeItem:key=>saved.delete(key)};
 const set=async(key,value)=>{writes.push([key,value]);settings[key]=value;return true;};
 globalThis.window={settingsStore:{GetClientSetting(key){return shape==='object'?{value:settings[key],setValue(value){return set(key,value);}}:[settings[key],value=>set(key,value)];}}};
 const api=await import(`data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}#release-${generation++}`);
 return {api,settings,saved,writes,keys};
}
test('explicit object adapter can enable and restore with readback',async()=>{
 const f=await fixture('object');await f.api.setLightweight(true);assert.ok(f.keys.every(key=>f.settings[key]));
 await f.api.setLightweight(false);assert.ok(f.keys.every(key=>!f.settings[key]));assert.equal(f.saved.size,0);
});
test('getter-only and unknown shapes fail before any write or backup',async()=>{
 const f=await fixture();window.settingsStore.GetClientSetting=()=>[false,null];
 await assert.rejects(f.api.setLightweight(true),/STEAM_API/);assert.equal(f.saved.size,0);assert.equal(f.writes.length,0);
});
test('future backup version is retained byte-for-byte and blocks writes',async()=>{
 const f=await fixture();const value=JSON.stringify({...f.settings,schema_version:99});f.saved.set('armada-compat-lightweight-settings-v1',value);
 await assert.rejects(f.api.setLightweight(true),/STATE_SCHEMA/);assert.equal(f.saved.values().next().value,value);assert.equal(f.writes.length,0);
});
test('failed restore preserves original backup and can be retried',async()=>{
 const f=await fixture();await f.api.setLightweight(true);const before=[...f.saved.values()][0];
 const normal=window.settingsStore.GetClientSetting;
 window.settingsStore.GetClientSetting=key=>{const [value,set]=normal(key);return [value,key===f.keys[1]?async()=>false:set];};
 await assert.rejects(f.api.setLightweight(false),/恢复未完成.*备份已保留/);
 assert.equal([...f.saved.values()][0],before);
 window.settingsStore.GetClientSetting=normal;await f.api.setLightweight(false);assert.equal(f.saved.size,0);
});
test('simultaneous lightweight writes are rejected until the first settles',async()=>{
 const f=await fixture();const first=f.api.setLightweight(true);await assert.rejects(f.api.setLightweight(false),/STEAM_BUSY/);await first;
 await f.api.setLightweight(false);assert.equal(f.saved.size,0);
});