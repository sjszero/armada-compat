"""Local-only support bundle with explicit allowlist and bounded, redacted text."""
import datetime
import hashlib
import ipaddress
import json
import os
import re
import socket
import stat
import tempfile
import zipfile
import secrets
from pathlib import Path
from .common import VERSION, appid, beneath, text, directory_fd, regular_info

MAX_FILE=1024*1024
MAX_TOTAL=12*1024*1024
STEAM_LOGS=['bootstrap_log.txt','console-linux.txt','compat_log.txt','shader_log.txt',
            'cef_log.txt','webhelper.txt','content_log.txt','systemdisplaymanager.txt']


class Redactor:
    def __init__(self,steam):
        self.homes={str(steam.root.parent.parent.parent),str(getattr(steam,'home',steam.root.parent.parent.parent)),'/home/armada','/var/home/armada'}
        self.identities={socket.gethostname()}
        for f in (steam.root/'userdata').glob('*'):
            if f.name.isdigit():self.identities.add(f.name)

    def scrub(self,value):
        value=str(value)
        value=re.sub(r'(?im)^(\s*(?:authorization|proxy-authorization|cookie|set-cookie)\s*:\s*)[^\r\n]*',lambda m:m[1]+'<REDACTED>',value)
        value=re.sub(r"""(?i)(--(?:password|passwd|token|api-key|access-token)(?:=|\s+))("[^"]*"|'[^']*'|[^\s]+)""",lambda m:m[1]+'<REDACTED>',value)
        for home in sorted(self.homes,key=len,reverse=True):
            if home not in ['/','/home','/var/home']:value=value.replace(home,'<HOME>')
        for identity in sorted(self.identities,key=len,reverse=True):
            if len(identity)>=3:value=re.sub(r'(?<![a-zA-Z0-9])'+re.escape(identity)+r'(?![a-zA-Z0-9])','<IDENTITY>',value)
        value=re.sub(r"""/((?:var/)?home)/[^/\s"']+""",r'/\1/<USER>',value)
        value=re.sub(r'(?i)\b(?:bearer\s+)[A-Za-z0-9._~+/=-]+','Bearer <TOKEN>',value)
        secret_pattern=r"""(?i)(["']?(?:access[_-]?token|refresh[_-]?token|token|password|passwd|authorization|api[_-]?key|cookie|steamloginsecure|sessionid)["']?\s*[:=]\s*)("[^"\n]*"|'[^'\n]*'|[^\s,;{}\]\n]+)"""
        def redact_secret(match):
            raw=match[2]
            quoted=len(raw)>1 and raw[0] in [chr(34),chr(39)]
            return match[1]+(raw[0]+'<REDACTED>'+raw[-1] if quoted else '<REDACTED>')
        value=re.sub(secret_pattern,redact_secret,value)
        value=re.sub(r'(?i)(https?://)[^/\s:@]+:[^/@\s]+@',r'\1<REDACTED>@',value)
        value=re.sub(r"""(?i)(https?://[^\s?"']+)\?[^\s"']+""",r'\1?<QUERY-REMOVED>',value)
        value=re.sub(r'\b7656119[0-9]{10}\b','<STEAMID>',value)
        value=re.sub(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}','<EMAIL>',value)
        value=re.sub(r'(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b','<MAC>',value)
        def redact_ip(match):
            try:ipaddress.ip_address(match.group());return '<IP>'
            except ValueError:return match.group()
        value=re.sub(r'(?<![0-9.])(?:[0-9]{1,3}[.]){3}[0-9]{1,3}(?![0-9.])',redact_ip,value)
        value=re.sub(r'(?i)(?<![0-9a-f:])(?:[0-9a-f]{0,4}:){2,7}[0-9a-f]{0,4}(?![0-9a-f:])',redact_ip,value)
        return '\n'.join(line[:8192] for line in value.splitlines())


def export_bundle(steam,memory,tools,data,ident='',minimal=False):
    if ident:ident=appid(ident)
    if not isinstance(minimal,bool):raise ValueError('无效的导出模式')
    export=Path(data)/'exports'
    protect_exports(data)
    redactor=Redactor(steam)
    entries={};skipped=[];used=0
    def add(name,content):
        nonlocal used
        content=redactor.scrub(content).encode('utf-8')[:MAX_FILE]
        if used+len(content)>MAX_TOTAL:skipped.append(name+': total size limit');return
        used+=len(content);entries[name]=content
    add('system/os-release.txt',text('/etc/os-release',8192) or text('/usr/lib/os-release',8192))
    add('system/kernel.txt',str(os.uname()))
    if not minimal:add('system/memory.json',json.dumps(memory.snapshot(),ensure_ascii=False,indent=2))
    inventory=tools.inventory()
    if minimal:inventory=[{key:tool.get(key,'') for key in ('name','tag','source','managed')} for tool in inventory]
    add('compatibility/tools.json',json.dumps(inventory,ensure_ascii=False,indent=2))
    if ident:
        diagnostic=steam.diagnostic(ident,minimal=True) if minimal else steam.diagnostic(ident)
        if minimal:
            diagnostic={'appid':ident,'steam_tool':diagnostic.get('steam_tool',''),
                'findings':[{key:item.get(key,'') for key in ('component','confidence','confidence_level','source_label')} for item in diagnostic.get('runtime_findings',[])]}
        add('game/diagnostic.json',json.dumps(diagnostic,ensure_ascii=False,indent=2))
        for i,p in enumerate([] if minimal else steam.proton_logs(ident)[:2]):
            add(f'game/proton-{i}.log',text(p,MAX_FILE,tail=True))
    base=steam.root/'logs'
    for name in ([] if minimal else STEAM_LOGS):
        p=base/name
        if not p.is_file() or p.is_symlink() or not beneath(p,base):continue
        add('steam/'+name,text(p,MAX_FILE,tail=True))
    # Only this session's user journal; never collect root/system-wide auth logs.
    add('README.txt','Armada Compat '+VERSION+' support bundle\nLocal export; no upload.\nText files are tail-limited to 1 MiB; total input limited to 12 MiB.\nCookies, Steam account files, registry and saves are excluded.\nRedaction is best effort: review all files before public sharing.\nNo missing-library finding is a proof of complete dependencies.\n')
    manifest={'version':VERSION,'appid':ident,'mode':'minimal' if minimal else 'full','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'redaction':'best-effort; review before sharing','skipped':skipped,
        'files':{name:{'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()} for name,body in entries.items()}}
    entries['manifest.json']=json.dumps(manifest,indent=2).encode()
    stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    suffix=secrets.token_hex(6)
    final=export/f'armada-support-{ident or "system"}-{stamp}-{suffix}.zip'
    with directory_fd(export, private=True) as parent:
        tmp='.export-'+secrets.token_hex(12)
        fd=os.open(tmp,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=parent)
        try:
            with os.fdopen(fd,'w+b') as output:
                with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as bundle:
                    for name,body in entries.items():bundle.writestr(name,body)
                output.flush();os.fsync(output.fileno())
                output.seek(0);sha256=hashlib.file_digest(output,'sha256').hexdigest()
                size=os.fstat(output.fileno()).st_size
            os.replace(tmp,final.name,src_dir_fd=parent,dst_dir_fd=parent)
            os.fsync(parent)
        finally:
            try:os.unlink(tmp,dir_fd=parent)
            except FileNotFoundError:pass
    return {'path':str(final),'bytes':size,'files':len(entries),'sha256':sha256,
        'mode':'minimal' if minimal else 'full',
        'note':'仅保存到本机，未上传；root 私有目录与 0600 文件。可在插件内查看摘要，分享前需由管理员检查原包。'}


def bundle_name(name):
    return isinstance(name,str) and re.fullmatch(r'armada-support-(system|[1-9][0-9]{0,9})-[0-9]{8}-[0-9]{6}-[a-zA-Z0-9_-]+[.]zip',name)


def protect_exports(data):
    """Migrate old world-readable exports using pinned fds, never chmod a link."""
    with directory_fd(Path(data)/'exports',create=True,private=True) as parent:
        for name in os.listdir(parent):
            if not bundle_name(name):continue
            fd=None
            try:
                fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,dir_fd=parent)
                regular_info(fd,owner=True);os.fchmod(fd,0o600)
            except (OSError,ValueError):
                continue
            finally:
                if fd is not None:os.close(fd)


def export_summary(data,name):
    if not bundle_name(name):raise ValueError('SEC_PATH：无效的日志包名称')
    with directory_fd(Path(data)/'exports') as parent:
        fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,dir_fd=parent)
        with os.fdopen(fd,'rb') as source:
            if regular_info(source.fileno(),owner=True).st_size>16*1024*1024:
                raise ValueError('日志包超过预览大小限制')
            with zipfile.ZipFile(source) as bundle:
                files=bundle.infolist()
                if len(files)>32 or sum(f.file_size for f in files)>MAX_TOTAL+1024*1024:
                    raise ValueError('日志包超过预览范围')
                meta=bundle.getinfo('manifest.json')
                if meta.file_size>128*1024:raise ValueError('清单过大')
                manifest=json.loads(bundle.read(meta))
                return {'name':name,'mode':manifest.get('mode','full'),
                    'created_utc':str(manifest.get('created_utc',''))[:80],
                    'files':[{'name':f.filename[:120],'bytes':f.file_size} for f in files],
                    'note':'仅本机读取清单；未上传，未解包，未展示原始日志。脱敏有遗漏风险。'}


def export_history(data):
    """List recent local support bundles; do not follow links or open their contents."""
    directory=Path(data)/'exports'
    if directory.is_symlink():return []
    result=[]
    for path in directory.glob('armada-support-*.zip'):
        match=re.fullmatch(r'armada-support-(system|[1-9][0-9]{0,9})-[0-9]{8}-[0-9]{6}-[a-zA-Z0-9_-]+[.]zip',path.name)
        if not match or path.is_symlink():continue
        try:
            info=path.stat()
            if not stat.S_ISREG(info.st_mode):continue
            result.append({'path':str(path),'name':path.name,'appid':'' if match[1]=='system' else match[1],
                'bytes':info.st_size,'created_utc':datetime.datetime.fromtimestamp(info.st_mtime,datetime.timezone.utc).isoformat()})
        except OSError:continue
    return sorted(result,key=lambda item:item['created_utc'],reverse=True)[:8]