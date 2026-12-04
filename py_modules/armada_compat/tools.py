"""Official ARM64 release discovery and checksum-gated, side-by-side installs."""
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import shlex
import ssl
import subprocess
from functools import lru_cache
import tarfile
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path, PurePosixPath
from .common import state_json as atomic_json, read_state, file_lock, directory_fd, beneath, find_key, read_json, read_vdf, text

from .native import MANAGED_TOOLS, SYSTEM_TOOLS, register_tool

SOURCES = {
    'cachyos': {'name': 'CachyOS ARM64', 'repo': 'CachyOS/proton-cachyos',
                'pattern': r'(?i)arm64[.]tar[.](xz|gz)$'},
    'protonarmv8': {'name': 'Proton ARMv8.0', 'repo': 'sunshineinabox/proton-armv8',
                    'pattern': r'(?i)^proton-armv8-.*[.]tar[.](zst|gz|xz)$',
                    'description': '面向 ARMv8.0、无 LSE 原子指令 CPU 的 Proton；解包 .tar.zst 需要系统 zstd。'},
}
MIRRORS = (
    {'id': 'monlor', 'name': 'gh.monlor.com', 'prefix': 'https://gh.monlor.com/'},
    {'id': 'ghproxy', 'name': 'gh-proxy.com', 'prefix': 'https://gh-proxy.com/'},
    {'id': 'ghfast', 'name': 'ghfast.top', 'prefix': 'https://ghfast.top/'},
)
MAX_ARCHIVE = 2 * 1024**3
MAX_UNPACKED = 12 * 1024**3
MIRROR_PROBE_BYTES = 1024 * 1024
MIRROR_PROBE_SECONDS = 8
MIRROR_CACHE_SECONDS = 300


@lru_cache(maxsize=1)
def tls_context():
    # Decky's frozen Python may retain the build distro's CA paths.
    # Add the running system's trust bundle; keep hostname/TLS checks enabled.
    context = ssl.create_default_context()
    for name in ('/etc/pki/tls/certs/ca-bundle.crt',
                 '/etc/ssl/certs/ca-certificates.crt', '/etc/ssl/cert.pem'):
        if Path(name).is_file():
            context.load_verify_locations(cafile=name)
            break
    if not context.cert_store_stats().get('x509_ca'):
        raise RuntimeError('系统 CA 信任库不可用；已拒绝不安全的 HTTPS 连接')
    return context


def trusted_release_url(url):
    if (not isinstance(url, str) or len(url)>4096
        or any(char.isspace() or ord(char)<32 or ord(char)==127 or char=='\\' for char in url)):
        raise ValueError('拒绝为非受信任的 GitHub release 地址测速')
    parsed=urllib.parse.urlsplit(url)
    prefix=next((f"https://github.com/{spec['repo']}/releases/download/"
                 for spec in SOURCES.values()
                 if url.startswith(f"https://github.com/{spec['repo']}/releases/download/")),None)
    if (not prefix or parsed.query or parsed.fragment
        or len(url[len(prefix):].split('/'))<2
        or any(part in ('','.','..') for part in urllib.parse.unquote(parsed.path).split('/')[1:])):
        raise ValueError('拒绝为非受信任的 GitHub release 地址测速')
    return url


def fetch(url, limit=4*1024*1024):
    if urllib.parse.urlparse(url).scheme != 'https':
        raise ValueError('只允许 HTTPS 下载')
    request = urllib.request.Request(url, headers={'User-Agent': 'Armada-Compat/dev',
        'Accept': 'application/vnd.github+json' if 'api.github.com' in url else '*/*'})
    with urllib.request.urlopen(request, timeout=25, context=tls_context()) as response:
        if not response.url.startswith('https://'):
            raise ValueError('拒绝降级到 HTTP')
        result = response.read(limit+1)
        if len(result)>limit:raise ValueError('响应超过大小限制')
        return result


def tool_info(path):
    data = find_key(read_vdf(path/'compatibilitytool.vdf'), 'compat_tools') or {}
    names = list(data) if isinstance(data, dict) else []
    display = next((v.get('display_name') for v in data.values() if isinstance(v, dict)), path.name) if isinstance(data, dict) else path.name
    return names, display


def launcher_findings(root):
    """Inspect Steam's tool-relative command without ever executing it.

    Freedom ships Proton, FEX and Lepton tools; only Proton uses /proton.
    Older Proton archives without a toolmanifest retain the legacy check.
    """
    manifest_path = root / 'toolmanifest.vdf'
    if not manifest_path.is_file():
        return [] if (root / 'proton').is_file() else ['toolmanifest.vdf: missing launcher manifest']
    manifest = read_vdf(manifest_path).get('manifest', {})
    command = manifest.get('commandline') if isinstance(manifest, dict) else None
    if not isinstance(command, str) or not command.strip():
        return ['toolmanifest.vdf: missing commandline']
    try:
        args = shlex.split(command)
    except ValueError:
        return ['toolmanifest.vdf: invalid commandline']
    # Steam resolves a leading slash relative to the compatibility tool.
    relative = args[0].removeprefix('/') if args else ''
    path = PurePosixPath(relative)
    if not relative or path.is_absolute() or '..' in path.parts or '%' in relative:
        return ['toolmanifest.vdf: invalid tool-relative launcher']
    launcher = root / path
    if not launcher.is_file():
        return [relative + ': missing launcher']
    if not launcher.stat().st_mode & 0o111:
        return [relative + ': launcher is not executable']
    return []


def safe_extract(archive, destination, cancelled=lambda: False):
    destination = Path(destination)
    total = 0
    count = 0
    process = None
    if str(archive).lower().endswith('.tar.zst'):
        executable = shutil.which('zstd')
        if not executable:
            raise ValueError('解包 .tar.zst 需要系统 zstd；请安装 zstd 后重试')
        process = subprocess.Popen([executable, '-q', '-d', '-c', '--', str(archive)],
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        stream = process.stdout
        mode = 'r|'
    else:
        stream = None
        mode = 'r:*'
    try:
        source = tarfile.open(fileobj=stream, mode=mode) if process else tarfile.open(archive, mode)
        with source as tf:
            for member in tf:
                if cancelled():raise RuntimeError('解包已取消')
                count += 1
                total += max(0, member.size)
                name = PurePosixPath(member.name)
                if (count>200000 or total>MAX_UNPACKED or name.is_absolute() or '..' in name.parts
                    or not (member.isfile() or member.isdir() or member.issym() or member.islnk())):
                    raise ValueError('归档含不安全路径、特殊文件或超过限制')
                if not beneath(destination/member.name, destination):
                    raise ValueError('归档路径越界')
                tf.extract(member, destination, filter='data')
        if process:
            process.stdout.close()
            if process.wait(timeout=120) != 0:raise ValueError('zstd 解压失败；归档可能已损坏')
    except Exception:
        if process and process.poll() is None:
            process.kill();process.wait()
        if process and process.stdout:process.stdout.close()
        raise
    for p in destination.rglob('*'):
        if p.is_symlink():
            if not beneath(p, destination):raise ValueError('符号链接越界')
        else:
            mode = p.stat().st_mode
            p.chmod(0o755 if p.is_dir() or mode & 0o111 else 0o644)
    return total


class Tools:
    def __init__(self, steam, data, target=None):
        self.steam = steam
        self.data = Path(data)
        self.native_target = target is None
        self.target = Path(target) if target is not None else MANAGED_TOOLS
        self.receipts = self.data/'receipts.json'
        self.cache = {}
        self.route_cache = {}

    def ledger(self):
        if not self.receipts.exists():return {}
        try:
            result=read_state(self.receipts,64*1024*1024)
            if not isinstance(result,dict):raise ValueError('台账不是对象')
            return result
        except (ValueError,TypeError) as error:
            raise ValueError('安装台账不可读取或损坏；请检查 receipts.json 后重试') from error

    def inventory(self):
        ledger = self.ledger()
        others = {self.steam.root/'compatibilitytools.d'}
        if self.native_target:
            others.add(SYSTEM_TOOLS)
        paths = [self.target, *sorted(others - {self.target})]
        result=[]
        seen=set()
        for parent in paths:
            try:children=sorted(parent.iterdir())
            except OSError:continue
            for p in children:
                if p.name.startswith('.') or not p.is_dir():continue
                if not (p/'compatibilitytool.vdf').is_file():continue
                canonical=p.resolve()
                if canonical in seen:continue
                seen.add(canonical)
                names,display=tool_info(p)
                receipt=ledger.get(str(p), {})
                writable=bool(p.stat().st_mode & 0o002)
                result.append({'id':str(p),'name':display or p.name,'path':str(p),'internal_names':names,
                    'managed':bool(receipt),'tag':receipt.get('tag',''),'source':receipt.get('source',''),
                    'archive_sha256':receipt.get('sha256',''),'world_writable':writable})
        return result

    def _route_url(self, url, route):
        return route.get('prefix', '') + url

    def _probe_route(self, url, route):
        started=time.monotonic()
        result={'id':route['id'],'name':route['name'],'ok':False,'seconds':None,'bytes_per_second':0}
        try:
            request=urllib.request.Request(self._route_url(url,route),headers={
                'User-Agent':'Armada-Compat/dev','Range':f'bytes=0-{MIRROR_PROBE_BYTES-1}'})
            with urllib.request.urlopen(request,timeout=8,context=tls_context()) as response:
                if not response.url.startswith('https://'):raise ValueError('不安全的 HTTPS 重定向')
                received=0
                while received<MIRROR_PROBE_BYTES and time.monotonic()-started<MIRROR_PROBE_SECONDS:
                    block=response.read1(min(64*1024,MIRROR_PROBE_BYTES-received))
                    if not block:break
                    received+=len(block)
            elapsed=max(time.monotonic()-started,0.001)
            if not received:raise ValueError('测速响应为空')
            result.update(ok=True,seconds=round(elapsed,3),bytes_per_second=int(received/elapsed))
        except Exception as error:
            result['error']=str(error)[:180]
        return result

    def download_routes(self, url, refresh=False):
        trusted_release_url(url)
        cached=self.route_cache.get(url)
        if not refresh and cached and time.monotonic()-cached[0]<MIRROR_CACHE_SECONDS:
            return cached[1]
        candidates=[{'id':'github','name':'GitHub 直连','prefix':''},*MIRRORS]
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(candidates)) as pool:
            results=list(pool.map(lambda route:self._probe_route(url,route),candidates))
        measurements={item['id']:item for item in results}
        ordered=sorted(candidates,key=lambda route:(not measurements[route['id']]['ok'],
            -(measurements[route['id']]['bytes_per_second'] or 0)))
        self.route_cache[url]=(time.monotonic(),ordered,measurements)
        return ordered

    def mirror_status(self, url, refresh=False):
        routes=self.download_routes(url,bool(refresh))
        measurements=self.route_cache[url][2]
        fastest=routes[0]['id'] if routes and measurements[routes[0]['id']]['ok'] else ''
        return {'routes':[measurements[route['id']] for route in routes],'fastest':fastest}

    def releases(self, source, refresh=False):
        if source not in SOURCES:raise ValueError('未知或已移交 Armada Store 的工具来源')
        if not refresh and source in self.cache and time.monotonic()-self.cache[source][0]<900:
            return self.cache[source][1]
        spec=SOURCES[source]
        data=json.loads(fetch(f"https://api.github.com/repos/{spec['repo']}/releases?per_page=12"))
        if not isinstance(data,list):raise ValueError('上游 release 响应无效')
        result=[]
        for release in data:
            if release.get('draft'):continue
            for asset in release.get('assets',[]):
                if not re.search(spec['pattern'],asset.get('name','')) or 'bionic' in asset.get('name','').lower():continue
                url=asset.get('browser_download_url','')
                expected=f"https://github.com/{spec['repo']}/releases/download/"
                if not url.startswith(expected):continue
                result.append({'id':str(asset['id']), 'source':source,'tag':release['tag_name'],
                    'name':asset['name'],'size':asset['size'],'url':url,
                    'published':release.get('published_at',''),'prerelease':bool(release.get('prerelease')),
                    'digest':asset.get('digest') or '',
                    'checksums':[a for a in release.get('assets',[]) if a.get('name','').endswith(('.sha512sum','.sha256sum','.sha256','.sha512'))]})
        self.cache[source]=(time.monotonic(),result)
        return result

    def expected_digest(self, release):
        digest=release.get('digest','')
        if re.fullmatch(r'sha256:[0-9a-fA-F]{64}',digest):
            return 'sha256',digest.split(':')[1].lower()
        base=re.sub(r'[.]tar[.](xz|gz|zst)$','',release['name'])
        spec=SOURCES[release['source']]
        for item in release.get('checksums',[]):
            if not item['name'].startswith(base):continue
            url=item.get('browser_download_url','')
            if not url.startswith(f"https://github.com/{spec['repo']}/releases/download/"):continue
            for line in fetch(url,64*1024).decode().splitlines():
                parts=line.strip().split()
                if len(parts)<2 or parts[-1].lstrip('*').removeprefix('./')!=release['name']:continue
                checksum=parts[0].lower()
                if re.fullmatch('[0-9a-f]{128}',checksum):return 'sha512',checksum
                if re.fullmatch('[0-9a-f]{64}',checksum):return 'sha256',checksum
        raise ValueError('没有可验证的上游摘要，已拒绝安装')

    def install(self, source, asset_id, progress, cancelled, preferred_route=''):
        if source not in SOURCES:raise ValueError('未知或已移交 Armada Store 的工具来源')
        with file_lock(self.receipts):
            return self._install(source, asset_id, progress, cancelled, preferred_route)

    def _install(self, source, asset_id, progress, cancelled, preferred_route=''):
        if preferred_route and preferred_route not in ['github',*(r['id'] for r in MIRRORS)]:
            raise ValueError('未知的优先下载地址')
        release=next((r for r in self.releases(source,True) if r['id']==str(asset_id)),None)
        if not release:raise ValueError('Release 已变化，请重新检查')
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]{0,230}',release['name']):
            raise ValueError('SEC_PATH：上游归档文件名无效')
        if not 0<release['size']<=MAX_ARCHIVE:raise ValueError('压缩包大小超出限制')
        algorithm,expected=self.expected_digest(release)
        with directory_fd(self.target, create=True) as target_fd:
            if self.native_target:
                # Separate from private state; Steam must be able to read tools.
                os.fchmod(target_fd, 0o755)
        if self.target.is_symlink() or self.target.stat().st_mode&0o022:
            raise ValueError('安装目录可被其他用户写入；请先修复其权限')
        if shutil.disk_usage(self.target).free<release['size']+MAX_UNPACKED+128*1024**2:
            raise ValueError('安装至少需要压缩包大小加 12 GiB 临时空间')
        self.data.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.armada-compat-',dir=self.target) as stage:
            stage=Path(stage);archive=stage/release['name'];extracted=stage/'unpacked';extracted.mkdir()
            progress('measuring',0,release['size'])
            routes=self.download_routes(release['url'])
            if preferred_route:
                routes=sorted(routes,key=lambda r:r['id']!=preferred_route)
            last_error=None;downloaded=0;sha256=None
            for route in routes:
                if cancelled():raise RuntimeError('下载已取消')
                downloaded=0;hasher=hashlib.new(algorithm);sha256=hashlib.sha256()
                archive.unlink(missing_ok=True)
                request=urllib.request.Request(self._route_url(release['url'],route),headers={'User-Agent':'Armada-Compat/dev'})
                progress('downloading',0,release['size'],route['name'])
                try:
                    with urllib.request.urlopen(request,timeout=30,context=tls_context()) as response,archive.open('wb') as out:
                        if not response.url.startswith('https://'):raise ValueError('不安全的下载重定向')
                        while chunk:=response.read(1024*1024):
                            if cancelled():raise RuntimeError('下载已取消')
                            downloaded+=len(chunk)
                            if downloaded>release['size'] or downloaded>MAX_ARCHIVE:raise ValueError('下载大小不符')
                            hasher.update(chunk);sha256.update(chunk);out.write(chunk)
                            progress('downloading',downloaded,release['size'],route['name'])
                    if downloaded!=release['size'] or hasher.hexdigest()!=expected:
                        raise ValueError(f"{route['name']} 下载大小或上游摘要校验失败")
                    break
                except RuntimeError:
                    raise
                except Exception as error:
                    last_error=error
                    continue
            else:
                raise ValueError('所有 GitHub 下载地址均失败；最后错误：'+str(last_error or '没有可用地址'))
            if cancelled():raise RuntimeError('下载已取消')
            progress('extracting',downloaded,release['size'])
            safe_extract(archive,extracted,cancelled)
            candidates=[p.parent for p in extracted.rglob('compatibilitytool.vdf') if p.is_file()]
            if len(candidates)!=1:raise ValueError('归档应只包含一个兼容工具')
            tool=candidates[0]
            if not (tool/'proton').is_file():raise ValueError('归档缺少 proton 启动器')
            for link in tool.rglob('*'):
                if link.is_symlink() and not beneath(link,tool):raise ValueError('工具根目录外的符号链接')
            names,_=tool_info(tool)
            if not names:raise ValueError('兼容工具描述无效')
            # Isolate the Steam registration so upgrades coexist with old pins.
            if len(names)!=1:raise ValueError('暂不支持多个内部工具名的归档')
            registration=f'armada-{source}-{asset_id}'
            definition=tool/'compatibilitytool.vdf'
            original=text(definition)
            pattern=r'("'+re.escape(names[0])+r'"(?:\s|//[^\n]*)*\{)'
            matches=list(re.finditer(pattern,original))
            if len(matches)!=1:raise ValueError('无法安全隔离兼容工具注册名')
            match=matches[0]
            patched=original[:match.start()]+match.group().replace(names[0],registration,1)+original[match.end():]
            display_pattern=r'("display_name"\s*")[^"]*(")'
            display=f"{SOURCES[source]['name']} · {release['tag']} [Armada]"
            patched=re.sub(display_pattern,lambda m:m[1]+display.replace(chr(34),'')+m[2],patched)
            definition.write_text(patched)
            suffix=re.sub('[^a-zA-Z0-9._-]','_',release['tag'])[:85]
            dest=self.target/f'armada-{source}-{suffix}-{asset_id}'
            if dest.exists():raise ValueError('目标已存在，拒绝覆盖')
            progress('recording',downloaded,release['size'])
            hashes={}
            links={}
            for f in sorted(tool.rglob('*')):
                if cancelled():raise RuntimeError('安装已取消')
                if f.is_symlink():links[str(f.relative_to(tool))]=os.readlink(f)
                elif f.is_file():
                    with f.open('rb') as stream:hashes[str(f.relative_to(tool))]=hashlib.file_digest(stream,'sha256').hexdigest()
            receipt={'source':source,'tag':release['tag'],'asset':release['name'],
                     'sha256':sha256.hexdigest(),'checksum_algorithm':algorithm,
                     'upstream_digest':expected,'installed_at':time.time(),'registration':registration,'files':hashes,'links':links}
            ledger=self.ledger()
            # Write ledger first; failed rename rolls the record back.
            if cancelled():raise RuntimeError('安装已取消')
            ledger[str(dest)]=receipt;atomic_json(self.receipts,ledger)
            moved=False
            try:
                os.rename(tool,dest);moved=True
                if self.native_target:
                    register_tool(self.steam.root,dest)
            except Exception:
                ledger.pop(str(dest),None);atomic_json(self.receipts,ledger)
                if moved:
                    if self.native_target:
                        try:register_tool(self.steam.root,dest,remove=True)
                        except Exception:pass  # A stale user link grants no privileges.
                    shutil.rmtree(dest)
                raise
        return {'path':str(dest),'sha256':receipt['sha256'],'note':'安装完成；请自行重启 Steam 后选择新工具。'}

    def repair_permissions(self, ident):
        item=next((t for t in self.inventory() if t['id']==ident),None)
        if not item:raise ValueError('工具不存在')
        root=Path(item['path'])
        allowed=[self.target,self.steam.root/'compatibilitytools.d']
        if root.is_symlink() or not root.is_dir() or not any(beneath(root,parent) for parent in allowed):
            raise ValueError('拒绝修复不在 Steam 兼容工具目录内的路径')
        # Root only repairs its own, trusted system tree. User-owned tools must be
        # repaired by their owner, never by privileged traversal through mutable paths.
        import stat
        if os.geteuid() == 0:
            try:
                with directory_fd(root):
                    pass
            except (OSError, ValueError) as error:
                raise ValueError('SEC_PATH：用户工具目录请以 Steam 用户修复权限；root 已拒绝遍历') from error
        counts = {'files_fixed': 0, 'directories_fixed': 0}
        def walk(fd):
            info = os.fstat(fd)
            if info.st_uid != os.geteuid():
                raise ValueError('SEC_OWNER：拒绝修改其他属主的文件')
            if info.st_mode & 0o002:
                os.fchmod(fd, stat.S_IMODE(info.st_mode) & ~0o002)
                counts['directories_fixed' if stat.S_ISDIR(info.st_mode) else 'files_fixed'] += 1
            if not stat.S_ISDIR(info.st_mode):
                return
            for name in os.listdir(fd):
                meta = os.stat(name, dir_fd=fd, follow_symlinks=False)
                if not (stat.S_ISREG(meta.st_mode) or stat.S_ISDIR(meta.st_mode)):
                    continue
                try:
                    child = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK |
                                    os.O_CLOEXEC | (os.O_DIRECTORY if stat.S_ISDIR(meta.st_mode) else 0), dir_fd=fd)
                except OSError:
                    raise ValueError('SEC_PATH：修复期间目录发生变化，已停止')
                try:
                    actual = os.fstat(child)
                    if actual.st_nlink != 1 and stat.S_ISREG(actual.st_mode):
                        raise ValueError('SEC_PATH：拒绝修复硬链接文件')
                    if (actual.st_dev, actual.st_ino) != (meta.st_dev, meta.st_ino):
                        raise ValueError('SEC_PATH：修复期间目录发生变化，已停止')
                    walk(child)
                finally:
                    os.close(child)
        with directory_fd(root) as fd:
            walk(fd)
        return {'tool':item['name'],'tool_id':ident,**counts,
                'note':'已移除其他用户的写权限；文件内容、所有者与 Steam 配置未修改。'}

    def verify(self, ident):
        item=next((t for t in self.inventory() if t['id']==ident),None)
        if not item:raise ValueError('工具不存在')
        root=Path(item['path']);ledger=self.ledger().get(str(root),{})
        findings=[];checked=0;world=0
        if not item['internal_names']:findings.append('compatibilitytool.vdf: invalid registration')
        findings.extend(launcher_findings(root))
        for p in root.rglob('*'):
            if p.is_symlink():continue
            if p.stat().st_mode&0o002:world+=1
        for relative,expected in ledger.get('files',{}).items():
            p=root/relative
            if not beneath(p,root) or p.is_symlink() or not p.is_file():
                findings.append(relative+': missing/unsafe');continue
            with p.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
            checked+=1
            if actual!=expected:findings.append(relative+': checksum mismatch')
        for relative,expected in ledger.get('links',{}).items():
            p=root/relative
            if not p.is_symlink() or os.readlink(p)!=expected:findings.append(relative+': symlink mismatch')
        if ledger:
            known=set(ledger.get('files',{}))|set(ledger.get('links',{}))
            for p in root.rglob('*'):
                if (p.is_file() or p.is_symlink()) and str(p.relative_to(root)) not in known:findings.append(str(p.relative_to(root))+': unrecorded file')
        return {'tool':item['name'],'tool_id':ident,'hashes_checked':checked,'world_writable_files':world,
            'findings':findings[:100], 'ok':not findings if ledger else None,
            'integrity':'verified' if ledger and not findings else 'mismatch' if findings else 'unavailable',
            'note':'已对照本插件安装时台账检查' if ledger else '外部安装：没有历史摘要，仅检查结构和权限，不能证明内容完整'}