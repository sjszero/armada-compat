import { useUiState } from './useUiState';
import type { Job } from './backend';
import { rpc } from './backend';
import { Action, Card, copy, Note, Size } from './ui';
import type { Act } from './ui';

export function TaskStatus({job,act}:{job:Job;act:Act}) {
 const [dismissed,setDismissed]=useUiState('dismissedJob');
 const key=JSON.stringify(job);
 if(job.status==='idle'||key===dismissed)return null;
 const running=job.status==='running';
 const title=job.kind==='component-install'?'组件安装':job.kind==='component-remove'?'组件撤销':job.kind==='component-verify'?'组件校验':job.kind==='install'?'工具安装':job.kind==='export'?'日志导出':job.kind==='repair'?'权限修复':'工具检查';
 const phase:Record<string,string>={starting:'准备中',cached:'使用已校验的缓存',downloaded:'下载校验完成',applying:'备份并写入组件',checking:'安装后校验',restoring:'恢复原文件与注册表',measuring:'正在测速并选择下载地址',downloading:'正在下载',extracting:'正在解包',recording:'正在登记文件摘要'};
 const result=job.result;
 return <div className="ac-result" data-task-status={job.status} role="status" aria-live="polite">
  <Card title={`${title} · ${running?(phase[job.phase||'']||'处理中'):job.status==='done'?'完成':'未完成'}`} tone={job.status==='error'?'warning':job.status==='done'?'success':'normal'} icon={running?'clock':job.status==='done'?'check':'warning'}>
   {running&&job.route&&<Note>当前下载地址：{job.route}</Note>}
    {running&&!!job.total&&<><Note><Size bytes={job.done||0}/> / <Size bytes={job.total}/> · {((job.done||0)/job.total*100).toFixed(1)}%</Note><progress aria-label={`${title}进度`} max={job.total} value={job.done||0}/></>}
   {job.error&&<Note>{job.error}</Note>}
   {result&&<>
    {typeof result.path==='string'&&<div className="ac-path">{result.path}</div>}
    {typeof result.bytes==='number'&&<Note><Size bytes={result.bytes}/> · {Number(result.files||0)} 个文件</Note>}
    {typeof result.hashes_checked==='number'&&<Note>已核对 {result.hashes_checked} 个文件摘要 · 所有用户可写 {Number(result.world_writable_files||0)} 项</Note>}
    {typeof result.files_fixed==='number'&&<Note>已修复 {result.files_fixed} 个文件、{Number(result.directories_fixed||0)} 个目录的其他用户写权限。</Note>}
    {result.integrity==='unavailable'&&<Note>外部安装无历史台账，无法证明内容完整。</Note>}
    {Array.isArray(result.findings)&&result.findings.map((f,i)=><Note key={i}>{String(f)}</Note>)}
    {typeof result.note==='string'&&<Note>{result.note}</Note>}
   </>}
  </Card>
  {running&&(job.kind==='install'||job.kind==='component-install')&&<Action onClick={()=>void act(async()=>{await rpc('cancel_job');})}>取消下载 / 安装</Action>}
  {!running&&<Action variant="ghost" onClick={()=>setDismissed(key)}>收起任务结果</Action>}
  {typeof result?.path==='string'&&<Action variant="ghost" icon="copy" onClick={()=>void act(async()=>copy(String(result.path)))}>复制结果路径</Action>}
 </div>;
}