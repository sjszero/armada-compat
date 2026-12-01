import type { Bootstrap, Job } from './backend';
import { ComponentsPanel } from './ComponentsPanel';
import { GamePicker, selectedApp, validApp } from './GamePicker';
import type { GameSelection } from './GamePicker';
import { GameRecoveryPanel } from './GameRecoveryPanel';
import { Action, Badge, Card, EmptyState, Note, PageIntro, Section } from './ui';
import type { Act } from './ui';

export function GamesPage({config,busy,running,job,setJob,act,selection,onSelect,refresh}:{config:Bootstrap;busy:boolean;running:boolean;job:Job;setJob:(value:Job)=>void;act:Act;selection:GameSelection;onSelect:(v:GameSelection)=>void;refresh:()=>Promise<void>}) {
 const appid=selectedApp(selection);
 return <>
  <PageIntro title="游戏组件" icon="games" description="按 AppID 安装、校验与撤销可选运行库和字体。">
   <Badge>独立游戏前缀</Badge><Badge>9 类可选组件</Badge>
  </PageIntro>
  <Section title="兼容性设置">
   <Card title="Armada Control · 兼容性" icon="settings"><Note>转译预设、图形选项、游戏覆盖和 Proton 选择统一在 Armada Control 的“兼容性”页管理。</Note></Card>
  </Section>
  <Section title="目标游戏">
   <GamePicker config={config} value={selection} onChange={onSelect}/>
   <Action variant="ghost" icon="refresh" disabled={busy} onClick={()=>void act(refresh)}>重新扫描游戏与工具</Action>
   {!validApp(appid)&&<EmptyState title="选择需要组件的游戏" icon="games">先在“日志”页核对依赖线索，再按需安装组件。</EmptyState>}
  </Section>
  {validApp(appid)&&<>
   <ComponentsPanel key={appid} appid={appid} busy={busy||running} job={job} setJob={setJob} act={act}/>
   <GameRecoveryPanel key={`recovery-${appid}`} appid={appid} busy={busy||running} act={act}/>
  </>}
 </>;
}
