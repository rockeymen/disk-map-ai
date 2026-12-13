"""Track disappearances of scanned entries. No writes to the filesystem."""
from storage import WIN,link
import ctypes as C
import os,stat,threading,time,shutil
from collections import OrderedDict

def watch(root,changed,started):
    """Use macOS FSEvents without a third-party runtime."""
    cs=C.CDLL('/System/Library/Frameworks/CoreServices.framework/CoreServices')
    cf=C.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
    ptr=C.c_void_p
    def fn(lib,name,ret,*args):
        f=getattr(lib,name);f.argtypes=args;f.restype=ret
        return f
    cb=C.CFUNCTYPE(None,ptr,ptr,C.c_size_t,C.POINTER(C.c_char_p),C.POINTER(C.c_uint32),ptr)
    @cb
    def callback(stream,info,count,paths,flags,ids):
        pending=set()
        for i in range(count):
            # Removed and renamed items. Reconcile their parent, not file contents.
            if flags[i] & (0x200|0x800|0x100):
                p=os.path.dirname(os.fsdecode(paths[i]).rstrip('/'))
                if p and p not in pending:
                    pending.add(p);changed(p)
    s=fn(cf,'CFStringCreateWithFileSystemRepresentation',ptr,ptr,C.c_char_p)(None,os.fsencode(root))
    ary=fn(cf,'CFArrayCreate',ptr,ptr,C.POINTER(ptr),C.c_long,ptr)(None,(ptr*1)(s),1,None)
    stream=fn(cs,'FSEventStreamCreate',ptr,ptr,cb,ptr,ptr,C.c_uint64,C.c_double,C.c_uint32)(None,callback,None,ary,2**64-1,0.55,0x10)
    if not stream:return
    loop=fn(cf,'CFRunLoopGetCurrent',ptr)()
    mode=ptr.in_dll(cf,'kCFRunLoopDefaultMode')
    fn(cs,'FSEventStreamScheduleWithRunLoop',None,ptr,ptr,ptr)(stream,loop,mode)
    if fn(cs,'FSEventStreamStart',C.c_bool,ptr)(stream):
        started.set()
        fn(cf,'CFRunLoopRun',None)()

class Live:
    def __init__(self,meta,directory):
        self.root=meta['root']
        self.volume=self.root=='/System/Volumes/Data'
        self.dev=os.stat(self.root).st_dev
        self.directory=directory
        self.start=meta['idx']
        self.catalog=threading.RLock()
        self.lock=threading.RLock()
        self.events=OrderedDict()
        self.state={}
        self.revision=0
        self.ready=threading.Event()
        self.checked=OrderedDict()
        self.loss={}
        self.missing=set()
        self.baseline=shutil.disk_usage(self.root).free
        self.free=meta['free']
        if WIN:return
        threading.Thread(target=self.worker,daemon=True).start()
        threading.Thread(target=watch,args=('/' if self.volume else self.root,self.enqueue,self.ready),daemon=True).start()

    def enqueue(self,p):
        if self.volume and not p.startswith(self.root+'/'):
            if not p.startswith(('/Users/','/Applications/','/private/','/Library/','/opt/','/usr/local/')):return
            p=self.root+p
        if p==self.root:parts=()
        elif p.startswith(self.root+'/'):parts=tuple(p[len(self.root)+1:].split('/'))
        else:return
        with self.lock:
            if len(self.events)<5000:self.events[parts]=None

    def worker(self):
        while True:
            with self.lock:
                batch=[self.events.popitem(last=False)[0] for _ in range(min(128,len(self.events)))]
            for parts in batch:
                try:
                    with self.catalog:self.check(parts)
                except (OSError,ValueError,KeyError):pass
            time.sleep(.35 if not batch else .04)

    def check(self,parts,force=False):
        path=self.root
        idx=self.start
        chain=[]
        for n in parts:
            if not isinstance(n,str) or not n or n in ('.','..') or '/' in n:return
            entry=self.directory(idx).get(n)
            if not entry or entry[1]<0:return
            b,k,ino=entry
            path=os.path.join(path,n)
            try:st=os.lstat(path)
            except FileNotFoundError:
                return self.reconcile(os.path.dirname(path),idx,chain,True)
            if link(st) or st.st_dev!=self.dev or str(st.st_ino)!=ino or not stat.S_ISDIR(st.st_mode):
                return self.reconcile(os.path.dirname(path),idx,chain,True)
            chain.append((idx,n,b))
            idx=k
        self.reconcile(path,idx,chain,force)

    def reconcile(self,path,idx,chain,force):
        st=os.lstat(path)
        if link(st) or st.st_dev!=self.dev or not stat.S_ISDIR(st.st_mode):return
        with self.lock:
            if not force and self.checked.get(idx)==st.st_mtime_ns:return
        entries=self.directory(idx)
        # Only compare existing scan records; unscanned files are not exposed.
        names=set(os.listdir(path))
        if os.lstat(path).st_mtime_ns!=st.st_mtime_ns:return
        with self.lock:
            self.checked[idx]=st.st_mtime_ns
            if len(self.checked)>32768:self.checked.popitem(last=False)
            for n,(size,k,ino) in entries.items():
                key=(idx,n)
                if k==-3:continue
                gone=n not in names
                if gone==(key in self.missing):continue
                if not gone:
                    try:
                        if str(os.lstat(os.path.join(path,n)).st_ino)!=ino:continue
                    except OSError:continue
                residue=max(0,size-self.loss.get(key,0))
                if gone:self.missing.add(key)
                else:self.missing.discard(key)
                self.state[key]=-1 if gone else residue
                delta=residue if gone else -residue
                for parent,name,orig in reversed(chain):
                    above=(parent,name)
                    self.loss[above]=self.loss.get(above,0)+delta
                    if above in self.missing:break
                    self.state[above]=max(0,orig-self.loss[above])
                self.revision+=1

    def sync(self,req):
        parts=req.get('parts',[])
        if not isinstance(parts,list) or len(parts)>512:raise ValueError
        for end in range(len(parts)+1):
            try:self.check(parts[:end],bool(req.get('force')))
            except (OSError,KeyError):break
        free=self.free+shutil.disk_usage(self.root).free-self.baseline
        with self.lock:
            result=dict(rev=self.revision,free=free,watch=self.ready.is_set())
            if req.get('rev')!=self.revision:
                result['changes']=[[idx,n,v] for (idx,n),v in self.state.items()]
            return result
