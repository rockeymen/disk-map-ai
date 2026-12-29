"""Export an offline map or start a private, time-limited loopback session."""
from language import system_language
from storage import WIN,link,reveal
import tempfile,threading
import argparse,base64,datetime,functools,gzip,json,os,plistlib,secrets,shutil,stat,subprocess,time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

def node(n,b,p='',**kw):
    return dict(n=n,b=b,p=p,c=[],**kw)

def metadata(d):
    data=node('数据卷',d['scan'],d['root'],idx=d['idx'],kind='dir')
    disk=node('整块磁盘',0)
    disk['c']=[data]
    u=shutil.disk_usage(d['root'])
    cap,free=u.total,u.free
    if d['root']=='/System/Volumes/Data':
        raw=subprocess.check_output(['/usr/sbin/diskutil','apfs','list','-plist'])
        dev=subprocess.check_output(['/usr/sbin/diskutil','info','-plist',d['root']])
        ident=plistlib.loads(dev)['DeviceIdentifier']
        c=next(c for c in plistlib.loads(raw)['Containers'] if any(v.get('DeviceIdentifier')==ident for v in c['Volumes']))
        cap,free=c['CapacityCeiling'],c['CapacityFree']
        names={'VM':'虚拟内存','System':'macOS 系统卷','Preboot':'预启动卷','Update':'更新卷','Recovery':'恢复卷'}
        for v in c['Volumes']:
            if v.get('DeviceIdentifier')==ident:
                data['b']=v['CapacityInUse']
                continue
            role=(v.get('Roles') or [''])[0]
            disk['c'].append(node(names.get(role,v['Name']),v['CapacityInUse'],h='独立 APFS 卷。本次扫描范围是数据卷。'))
    else:
        data['n']=Path(d['root']).name or Path(d['root']).anchor
        disk['n']='所在磁盘'
        data['p']=d['root']
    disk['b']=cap
    disk['c'].append(node('可用空间',free,h='扫描时的可用空间。'))
    delta=cap-sum(n['b'] for n in disk['c'])
    if delta>0:disk['c'].append(node('容器开销' if d['root']=='/System/Volumes/Data' else '其余占用',delta,h='容量与已列项目的差值。'))
    d.update(windows=WIN,d=disk,free=free,home=str(Path.home()))
    return d

def encode(x):return json.dumps(x,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('snapshot',type=Path)
    parser.add_argument('--html',type=Path)
    parser.add_argument('--serve',action='store_true')
    parser.add_argument('--minutes',type=int,default=60)
    parser.add_argument('--queue',type=Path)
    from host_cli import detect,LABEL
    parser.add_argument('--agent',choices=['auto','codex','claude','workbuddy'],default='auto')
    opt=parser.parse_args()
    agent=detect(opt.agent)
    os.umask(0o077)
    with opt.snapshot.open(encoding='utf-8') as f:meta=json.load(f)
    blocks=meta.pop('blocks')
    metadata(meta)
    import health
    meta["health"]=health.read()
    monitor=health.Monitor(meta["health"])
    template=(Path(__file__).resolve().parents[1]/'assets/map.html').read_text(encoding='utf-8').replace('/*SYSTEM_LANGUAGE*/',system_language())
    if opt.serve:
        template=template.replace('/*CHANGES*/',(Path(__file__).resolve().parents[1]/'assets/changes.js').read_text(encoding='utf-8'))
    if opt.html:
        a,b=template.split('<!--PACK-->')
        with opt.html.open('w',encoding='utf-8') as out:
            out.write(a)
            for i in range(0,len(blocks),2048):
                out.write('<script type="application/json" id="part'+str(i//2048)+'">'+encode(blocks[i:i+2048])+'</script>\n')
            out.write(b.replace('/*DATA*/',encode(meta)))
    if not opt.serve:return
    import history
    summary=history.current(meta,blocks,opt.snapshot)
    token=secrets.token_urlsafe(32)
    route='/'+token+'/'
    meta['agent']=agent
    from codex_chats import Chats,chat_error
    root=Path(meta['root'])
    chats=Chats() if agent=='codex' and (meta['root']=='/System/Volumes/Data' or root==Path.home()/'.codex' or (WIN and root==Path(root.anchor) and root.drive.lower()==Path.home().drive.lower())) else None
    codex_page=(Path(__file__).resolve().parents[1]/'assets/codex.html').read_bytes().replace(b'/*SYSTEM_LANGUAGE*/',system_language().encode())
    generation=secrets.token_hex(8)
    def render(data,version):
        return template.replace('/*DATA*/',encode(dict(data,version=version,cli=LABEL[agent],live=True,codex=bool(chats),queue=bool(opt.queue)))).encode()
    page=render(meta,generation)
    @functools.lru_cache(maxsize=64)
    def directory(idx):
        if not 0<=idx<len(blocks):raise ValueError
        return {r[0]:r[1:] for r in json.loads(gzip.decompress(base64.b64decode(blocks[idx])))}
    def verify(parts):
        if not isinstance(parts,list) or not parts:raise ValueError
        idx=meta['idx']
        p=Path(meta['root'])
        if str(p.resolve(strict=True))!=str(p):raise ValueError
        device=p.stat().st_dev
        for name in parts:
            if not isinstance(name,str) or name in ('','.','..') or '/' in name or (WIN and ('\\' in name or ':' in name)):raise ValueError
            size,idx,ino=directory(idx)[name]
            p=p/name
            st=p.lstat()
            if link(st) or st.st_dev!=device or str(st.st_ino)!=ino or not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):raise ValueError
        return p,st,size
    from live import Live
    live=Live(meta,directory)
    from assess import Reviews
    reviews=Reviews(meta,directory,live)
    from scan import scan,ScanStopped
    stop=threading.Event()
    def checkpoint():
        if stop.is_set():raise ScanStopped()
    status=dict(phase='idle',count=0)
    origin=Path(meta['root'])
    identity=origin.stat()
    def rescan():
        nonlocal page,generation,until,summary
        try:
            if origin.resolve(strict=True)!=origin or not os.path.samestat(identity,origin.stat()):raise ValueError
            with tempfile.TemporaryDirectory(dir=opt.snapshot.parent) as tmp:
                target=Path(tmp)/'scan.json'
                fresh=scan(str(origin),target,lambda n:status.update(count=n),checkpoint)
                checkpoint()
                if fresh['root']!=str(origin) or not os.path.samestat(identity,origin.stat()):raise ValueError
                catalog=fresh.pop('blocks')
                fresh['agent']=agent
                metadata(fresh)
                checkpoint()
                fresh['health']=health.read()
                version=secrets.token_hex(8)
                html=render(fresh,version)
                baseline=shutil.disk_usage(origin).free
                with live.catalog,live.lock:
                    checkpoint()
                    os.replace(target,opt.snapshot)
                    summary=history.current(fresh,catalog,opt.snapshot)
                    directory.cache_clear()
                    blocks[:]=catalog
                    meta.clear()
                    meta.update(fresh)
                    live.start=meta['idx']
                    for bucket in (live.state,live.checked,live.loss,live.missing):bucket.clear()
                    live.revision=0
                    live.baseline,live.free=baseline,meta['free']
                    monitor.value=meta['health']
                    page,generation=html,version
                    until=max(until,time.monotonic()+120)
                    status.update(phase='done',count=meta['total'])
        except (Exception,SystemExit) as exc:
            with live.catalog:
                until=max(until,time.monotonic()+120)
                if stop.is_set():status.update(phase='stopped')
                else:
                    print('Rescan failed:',type(exc).__name__,flush=True)
                    status.update(phase='failed')
    class Handler(BaseHTTPRequestHandler):
        timeout=12
        def log_message(self,*args):pass
        def send(self,code,blob=b'',mime='application/json'):
            self.send_response(code)
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(blob)))
            self.send_header('Cache-Control','no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('X-Frame-Options','SAMEORIGIN')
            self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-src 'self'; frame-ancestors 'self'; form-action 'none'")
            self.end_headers()
            self.wfile.write(blob)
        def do_GET(self):
            if self.headers.get('Host')!=host:return self.send(404)
            if chats and self.path==route+'codex':return self.send(200,codex_page,'text/html; charset=utf-8')
            if self.path!=route:return self.send(404)
            self.send(200,page,'text/html; charset=utf-8')
        def do_POST(self):
            if self.headers.get('Host')!=host or self.headers.get('Origin')!='http://'+host or self.path!=route+'api' or self.headers.get('Content-Type')!='application/json':return self.send(403)
            try:
                length=int(self.headers['Content-Length'])
                if not 0<length<=1048576:raise ValueError
                req=json.loads(self.rfile.read(length))
                op=req['op']
                if length>16384 and op!='codexPrepare':raise ValueError
                english=req.get('lang')=='en'
                if chats and op in ('codexList','codexPrepare','codexCommit','codexProgress'):
                    try:out=chats.api(req)
                    except ValueError as exc:out=dict(problem=chat_error(str(exc),english))
                    except Exception:out=dict(problem='Check your Codex version and local index, then refresh.' if english else '无法核实对话状态，请检查 Codex 版本和本地索引后刷新。')
                    return self.send(200,encode(out).encode())
                if op=='namePolicy' and opt.queue:
                    return self.send(200,encode(reviews.policy(req)).encode())
                if op in ('review','changeReview','chat'):
                    mode=reviews.policy({})['mode']
                    if not opt.queue or not mode or mode!=req.get('mode'):raise ValueError
                    names=mode=='names'
                if op=='history':
                    return self.send(200,encode(history.compare(summary)).encode())
                if op=='chat' and opt.queue:
                    return self.send(200,encode(reviews.chat(req['question'],english,names)).encode())
                if op=='reports':return self.send(200,encode(reviews.snapshot()).encode())
                with live.catalog:
                    if req.get('version',generation)!=generation:
                        return self.send(200 if op=='sync' else 409,encode(dict(version=generation)).encode())
                    if op in ('rescan','stopScan'):
                        if req.get('version')!=generation:raise ValueError
                        if op=='stopScan':
                            if status['phase']=='running' and req.get('job')==status['job']:
                                status.update(phase='stopping')
                                stop.set()
                        elif req.get('confirmed') is not True:raise ValueError
                        elif status['phase'] not in ('running','stopping'):
                            stop.clear()
                            status.update(phase='running',count=0,job=secrets.token_hex(8))
                            threading.Thread(target=rescan,daemon=True).start()
                        return self.send(200,encode(status).encode())
                    if op=='changeReview':
                        if not opt.queue:raise ValueError
                        change,children=history.change(summary,req['baseline'],req['key'])
                        job=reviews.change(req['key'][1:].split('/'),change,children,english,names)
                        return self.send(200,encode(job).encode())
                    if op=='sync':
                        result=live.sync(req)
                        result.update(version=generation,rescan=status)
                        result['health']=monitor.get(req.get('force',False))
                        return self.send(200,encode(result).encode())
                    if op=='read':
                        ids=req['ids']
                        if not isinstance(ids,list) or len(ids)>64 or not all(type(i)==int and 0<=i<len(blocks) for i in ids):raise ValueError
                        return self.send(200,encode([blocks[i] for i in ids]).encode())
                    if op not in ('finder','review'):raise ValueError
                    p,st,size=verify(req['parts'])
                    if op=='finder':
                        reveal(p)
                    else:
                        if not opt.queue:raise ValueError
                        record=dict(id=secrets.token_hex(6),time=int(time.time()),path=str(p),inode=st.st_ino,device=st.st_dev,modified_ns=st.st_mtime_ns,bytes=size,action='review_for_trash')
                        job=reviews.submit(req['parts'],p,st,record,opt.queue,english,names)
                        return self.send(200,encode(job).encode())
                    return self.send(200,b'{}')
            except (OSError,TypeError,KeyError,ValueError,subprocess.SubprocessError):return self.send(400,b'{}')
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        host='127.0.0.1:'+str(server.server_port)
        server.timeout=2
        print('http://'+host+route,flush=True)
        until=time.monotonic()+opt.minutes*60
        while status['phase'] in ('running','stopping') or time.monotonic()<until:server.handle_request()
if __name__=='__main__':main()
