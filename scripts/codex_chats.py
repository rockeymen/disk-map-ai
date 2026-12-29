"""Local Codex transcript sizes. Mutations use only the native thread/delete RPC."""
from storage import WIN,link,allocated
import os,sys,re,sqlite3,subprocess,time,json,threading,queue,secrets,stat,hashlib
if WIN:import msvcrt
else:import fcntl
from pathlib import Path
from contextlib import closing
from host_cli import command

UUID=r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}'
ROLL=re.compile(r'rollout-\d{4}-\d\d-\d\dT\d\d-\d\d-\d\d-('+UUID+')(?:_'+UUID+r')?\.jsonl(?:\.zst)?$')

def transcripts(base):
    if not base.is_dir() or link(base.lstat()):return
    for directory,dirs,files in os.walk(base,followlinks=False):
        if WIN:dirs[:]=[n for n in dirs if not link((Path(directory)/n).lstat())]
        for name in files:
            if ROLL.fullmatch(name):yield Path(directory)/name

def db(path):
    if path.is_symlink() or not path.is_file():raise ValueError('无法读取 Codex 索引。')
    return closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=3))

def owned(path):
    st=path.lstat()
    return stat.S_ISREG(st.st_mode) and st.st_nlink==1 and (WIN or st.st_uid==os.getuid()) and not link(st) and path.resolve()==path

def locked(home,tid):
    path=home/'thread-writer-locks'/(tid+'.lock')
    try:
        with path.open('rb') as f:
            if WIN:msvcrt.locking(f.fileno(),msvcrt.LK_NBRLCK,1)
            else:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            return False
    except FileNotFoundError:return False
    except OSError:return True

class Native:
    def __init__(self,home):
        cli=command('codex')
        if not cli:raise ValueError('未检测到 Codex CLI。')
        self.p=subprocess.Popen(cli+['app-server','--listen','stdio://'],cwd=str(home.anchor),env=dict(os.environ,CODEX_HOME=str(home)),
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8')
        self.stream=queue.Queue()
        self.seq=0
        threading.Thread(target=self.reader,daemon=True).start()
        try:
            self.call('initialize',{'clientInfo':{'name':'diskmap','version':'1.0'},'capabilities':{'experimentalApi':True}})
            self.send({'method':'initialized'})
        except Exception:
            self.close()
            raise
    def reader(self):
        try:
            for line in self.p.stdout:
                msg=json.loads(line)
                if 'id' in msg:self.stream.put(msg)
        finally:self.stream.put(None)
    def send(self,d):
        self.p.stdin.write(json.dumps(d)+'\n');self.p.stdin.flush()
    def call(self,method,params):
        self.seq+=1
        self.send(dict(method=method,id=self.seq,params=params))
        while True:
            msg=self.stream.get(timeout=20)
            if msg is None:raise ValueError('Codex CLI 已断开。')
            if msg.get('id')==self.seq:
                if 'error' in msg or 'result' not in msg:raise ValueError('Codex 未确认删除。')
                return msg['result']
    def close(self):
        try:self.p.stdin.close();self.p.wait(timeout=3)
        except (OSError,subprocess.TimeoutExpired):self.p.terminate()

def chat_error(message,english):
    if not english:return message[:150]
    return {
        '无法读取 Codex 索引。':'Cannot read the Codex index.',
        '未检测到 Codex CLI。':'Codex CLI was not found.',
        'Codex CLI 已断开。':'Codex CLI disconnected.',
        'Codex 未确认删除。':'Codex did not confirm deletion.',
        '项目列表已变化，请刷新。':'The project list changed. Refresh to continue.',
        '未指定清理范围。':'Choose which chats to delete.',
        '该对话正在使用或已变化，请刷新。':'This chat is in use or has changed. Refresh and try again.',
        '确认已失效，请重新核对。':'Confirmation expired. Review the selection again.',
        '列表在确认期间已发生变化，未执行删除。请重新核对。':'The selection changed. Nothing was deleted. Review it again.'
    }.get(message,'Could not verify chat data. Refresh and try again.')

class Chats:
    def __init__(self):
        self.home=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex').expanduser().resolve()
        self.host=os.environ.get('CODEX_THREAD_ID')
        self.lock=threading.Lock()
        self.plans={}
        self.progress=None
    def scan(self,english=False):
        def label(zh,en):return en if english else zh
        home=self.home
        grouped={}
        for sub in ('sessions','archived_sessions'):
            base=home/sub
            if base.is_symlink():continue
            for p in transcripts(base):
                match=ROLL.fullmatch(p.name)
                if not match:continue
                try:
                    if not owned(p):continue
                    st=p.stat()
                    grouped.setdefault(match[1],[]).append((str(p),st.st_dev,st.st_ino,st.st_mtime_ns,allocated(p,st)))
                except OSError:continue
        active=set()
        if (home/'thread_history_1.sqlite').exists():
            with db(home/'thread_history_1.sqlite') as con:
                active={r[0] for r in con.execute("SELECT thread_id FROM thread_turns WHERE status='inProgress'")}
        with db(home/'state_5.sqlite') as con:
            rows=con.execute("SELECT id,rollout_path,cwd,substr(coalesce(nullif(name,''),title),1,100),updated_at,archived,source LIKE '%subagent%',is_pinned FROM threads").fetchall()
            roots=dict(con.execute('SELECT r.path,p.name FROM project_roots r JOIN projects p ON p.id=r.project_id'))
        project={}
        for tid,path,cwd,title,updated,archived,agent,pinned in rows:
            files=sorted(grouped.pop(tid,[]))
            if not files:continue
            reason=''
            if not re.fullmatch(UUID,tid) or not any(Path(f[0]) in (Path(path),Path(path+'.zst')) for f in files):reason=label('索引待核对','Check index')
            elif tid==self.host:reason=label('当前对话','Current chat')
            elif tid in active or locked(home,tid):reason=label('使用中','In use')
            elif pinned:reason=label('已置顶','Pinned')
            elif not cwd or not os.path.isabs(cwd):reason=label('未关联项目','No project')
            root=max((r for r in roots if Path(r)==Path(cwd) or Path(r) in Path(cwd).parents),key=len,default=cwd)
            gid=hashlib.sha256(root.encode()).hexdigest()[:24]
            group=project.setdefault(gid,dict(key=gid,name=roots.get(root) or Path(root).name or label('未关联项目','No project'),path=root,items=[],size=0))
            size=sum(f[-1] for f in files)
            stamp=hashlib.sha256(repr((files,updated,archived,root,cwd,title)).encode()).hexdigest()
            group['items'].append(dict(id=tid,title=(label('辅助会话 · ','Subagent · ')+tid[-8:] if agent else ' '.join((title or '').split())[:78] or label('未命名对话 · ','Untitled · ')+tid[-8:]),updated=updated,size=size,
                archived=bool(archived),agent=bool(agent),reason=reason,stamp=stamp,segments=len(files)))
            group['size']+=size
        for g in project.values():g['items'].sort(key=lambda t:-t['size'])
        return dict(groups=sorted(project.values(),key=lambda g:-g['size']),unmatched=sum(f[-1] for fs in grouped.values() for f in fs))
    def api(self,req):
        # Keep polling independent of the long-running mutation lock.
        if req['op']=='codexProgress':
            status=self.progress
            if not status:return {'active':False}
            return dict(status,elapsed=int(time.monotonic()-status['start']))
        with self.lock:
            if req['op']!='codexCommit':return self._locked(req)
            try:return self._locked(req)
            finally:
                if self.progress:self.progress=dict(self.progress,active=False)

    def _locked(self,req):
        now=time.monotonic()
        self.plans={k:v for k,v in self.plans.items() if v[0]>now}
        op=req['op']
        english=req.get('lang')=='en'
        if op=='codexList':return self.scan(english)
        if op not in ('codexPrepare','codexCommit'):raise ValueError
        if op=='codexPrepare':
            result=self.scan(english)
            g=next((g for g in result['groups'] if g['key']==req.get('group')),None)
            if not g:raise ValueError('项目列表已变化，请刷新。')
            single=req.get('thread')
            scope=req.get('scope')
            if scope=='project' and single is None and 'threads' not in req:
                wanted=None
            elif scope=='thread' and 'threads' not in req and isinstance(single,str) and re.fullmatch(UUID,single):
                wanted={single}
            elif scope=='selection' and single is None:
                ids=req.get('threads')
                if not isinstance(ids,list) or not ids or not all(isinstance(i,str) and re.fullmatch(UUID,i) for i in ids) or len(set(ids))!=len(ids):
                    raise ValueError('未指定清理范围。')
                wanted=set(ids)
            else:raise ValueError('未指定清理范围。')
            items=[t for t in g['items'] if not t['reason'] and (wanted is None or t['id'] in wanted)]
            if not items or (wanted is not None and len(items)!=len(wanted)):raise ValueError('该对话正在使用或已变化，请刷新。')
            key=secrets.token_urlsafe(32)
            self.plans[key]=(now+120,g['key'],{t['id']:t['stamp'] for t in items})
            return dict(token=key,items=items,name=g['name'],path=g['path'],skipped=0 if wanted is not None else len(g['items'])-len(items))
        plan=self.plans.pop(req.get('token'),None)
        if not plan or req.get('confirm')!=('DELETE CHATS' if english else '删除聊天'):raise ValueError('确认已失效，请重新核对。')
        _,gid,selected=plan
        self.progress=dict(active=True,start=time.monotonic(),total=len(selected),processed=0,phase='checking',current='')
        valid=self.valid(self.scan(english),gid,selected)
        if len(valid)!=len(selected):raise ValueError('列表在确认期间已发生变化，未执行删除。请重新核对。')
        client=Native(self.home)
        attempted=[]
        try:
            for i,tid in enumerate(selected):
                self.progress=dict(self.progress,phase='deleting',processed=i,current=tid[-8:])
                if tid not in self.valid(self.scan(),gid,selected):
                    self.progress=dict(self.progress,processed=i+1)
                    continue
                try:
                    client.call('thread/delete',{'threadId':tid})
                    attempted.append(tid)
                    self.progress=dict(self.progress,processed=i+1)
                except (OSError,queue.Empty,ValueError):break
        finally:
            self.progress=dict(self.progress,phase='verifying',current='')
            client.close()
        with db(self.home/'state_5.sqlite') as con:
            remaining={r[0] for r in con.execute('SELECT id FROM threads')}
        for d in ('sessions','archived_sessions'):
            for p in transcripts(self.home/d):
                m=ROLL.fullmatch(p.name)
                if m:remaining.add(m[1])
        done=len(set(attempted)-remaining)
        return dict(done=done,unconfirmed=len(selected)-done)
    def valid(self,result,gid,selected):
        return {t['id'] for g in result['groups'] if g['key']==gid for t in g['items'] if not t['reason'] and t['stamp']==selected.get(t['id'])}
