import type { Diagnostic } from './backend';
import { componentTarget } from './componentGuidance';
import { openGameComponent } from './uiState';
import { Action, Card, copy, Disclosure, Note, Section } from './ui';
import type { Act } from './ui';

export function DiagnosticView({diagnostic,act}:{diagnostic:Diagnostic;act:Act}) {
 return <>
  <Section title={`${diagnostic.game.name} · ${diagnostic.game.appid}`}>
   <Card title="兼容工具">
    <Note>{diagnostic.steam_tool||'Steam 未显式指定兼容工具。'}</Note>
    {!!diagnostic.preset.windowsCompatTool&&<Note>Armada 默认工具：{String(diagnostic.preset.windowsCompatTool)}</Note>}
    <Note>这里是配置和日志线索，不代表游戏当前进程已经使用了该设置。</Note>
   </Card>
   <Card title={diagnostic.prefix?'已发现 Proton 前缀':'尚未发现 Proton 前缀'}>
    {diagnostic.prefix?<div className="ac-path">{diagnostic.prefix}</div>:(diagnostic.prefix_candidates?.length||0)>1?<><Note>多个库中发现同一 AppID 的前缀，未自动选取。</Note>{diagnostic.prefix_candidates?.map(path=><div className="ac-path" key={path}>{path}</div>)}</>:<Note>可能未首次启动、属于原生游戏，或使用了自定义路径。</Note>}
    <Note>Winetricks：{diagnostic.winetricks_records.join(', ')||'无安装记录'}</Note>
   </Card>
   <Card title={`Proton 日志 · ${diagnostic.proton_logs.length} 份`}>
    {diagnostic.proton_logs.map(path=><div className="ac-path" key={path}>{path}</div>)}
    {!diagnostic.proton_logs.length&&<Note>可临时添加 PROTON_LOG=1 %command%，重现问题后再恢复原启动选项。</Note>}
   </Card>
   <Action variant="ghost" icon="copy" onClick={()=>void act(async()=>copy('PROTON_LOG=1 %command%'))}>复制日志启动选项</Action>
  </Section>
  <Section title="运行库线索">
   <Note>结合 Proton 报错、Steam 依赖清单、安装脚本和随游戏附带的文件。声明依赖或已有 DLL 都不代表缺失；优先让 Steam 安装游戏自带运行库。</Note>
   {diagnostic.diagnosed_at&&<Note>检查时间：{new Date(diagnostic.diagnosed_at).toLocaleString()}</Note>}
   {!diagnostic.runtime_findings.length&&<Card title="未匹配已知依赖线索"><Note>这是有界扫描，不能据此判断运行库齐全。</Note></Card>}
   {diagnostic.runtime_findings.map((finding,index)=><Card key={index} title={finding.component} tone={finding.source==='proton-log'?'warning':'normal'}>
    <Note>{finding.source_label||'历史诊断线索'} · 线索强度：{finding.confidence_level==='high'?'高':finding.confidence_level==='medium'?'中':'低'}（不是缺失概率）。{finding.confidence}</Note><pre>{finding.evidence}</pre>
    {finding.source_path&&<div className="ac-path">{finding.source_path}</div>}
    {componentTarget(finding)?<Action icon="search" focusKey={`inspect-component-${index}`} onClick={()=>openGameComponent(diagnostic.game.appid,componentTarget(finding))}>查看此游戏的对应组件</Action>:<Note>此项不在内置安装清单中，请先核实游戏要求。</Note>}
   </Card>)}
   {diagnostic.runtime_scan&&<Note>目录扫描：{diagnostic.runtime_scan.entries} 项，最多深入 {diagnostic.runtime_scan.max_depth} 层；{diagnostic.runtime_scan.truncated?'已达到扫描上限':'未达到预算上限'}，仍可能存在未识别依赖。</Note>}
   {diagnostic.runtime_scan?.warnings.map((warning,index)=><Note key={index}>{warning}</Note>)}
   {diagnostic.commands.map(command=><Action key={command} onClick={()=>void act(async()=>copy(command))}>复制命令：{command}</Action>)}
  </Section>
  <Section title="Armada 配置记录">
   <Disclosure id={`diagnostic-preset-${diagnostic.game.appid}`} title="查看合并预设与环境变量">
   {Object.entries(diagnostic.preset).filter(([key])=>key!=='env').map(([key,value])=><Card title={key} key={key}><Note>{typeof value==='object'?JSON.stringify(value):String(value)}</Note></Card>)}
   {Object.entries((diagnostic.preset.env||{}) as Record<string,unknown>).map(([key,value])=><Note key={key}>{key}={String(value)}</Note>)}
   {!Object.keys(diagnostic.preset).filter(key=>key!=='env').length&&!Object.keys((diagnostic.preset.env||{}) as object).length&&<Note>没有 Armada 游戏预设。</Note>}
   </Disclosure>
   {diagnostic.launch_options.map((option,index)=><Card key={index} title="Steam 启动选项记录"><Note>{option.options}</Note></Card>)}
  </Section>
  {(diagnostic.notes.length>0||diagnostic.installscript)&&<Section title="诊断备注">
   {diagnostic.notes.map((note,index)=><Note key={index}>{note}</Note>)}
   {diagnostic.installscript&&<Card title="installscript.vdf"><pre>{diagnostic.installscript}</pre></Card>}
  </Section>}
 </>;
}