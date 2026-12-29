"""Private per-root storage history. No file contents."""
import base64,gzip,hashlib,json,os,tempfile
from pathlib import Path

LIMIT=2_000_000
KEEP=6

def storage(root):
    base=Path(os.environ.get('LOCALAPPDATA') or Path.home()/'Library'/'Application Support')
    scope=os.path.normcase(os.path.realpath(root))
    return base/'DiskMapAI'/'history'/hashlib.sha256(os.fsencode(scope)).hexdigest()[:24]

def persist(snapshot):
    folder=storage(snapshot['root'])
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    path=folder/(str(snapshot['stamp'])+'.json.gz')
    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:tmp=Path(f.name)
    try:
        with gzip.open(tmp,'wt',encoding='utf-8',compresslevel=3) as f:
            json.dump(snapshot,f,separators=(',',':'))
        os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)
    files=sorted((int(f.name[:-8]),f) for f in folder.glob('*.json.gz') if f.name[:-8].isdigit())
    for _,f in files[:-KEEP]:f.unlink(missing_ok=True)

def current(meta,blocks,path):
    rows={}
    def visit(parent,idx):
        for n,size,k,*_ in json.loads(gzip.decompress(base64.b64decode(blocks[idx]))):
            if meta['total']>10000 and size<LIMIT and k!=-3:continue
            key=parent+'/'+n
            rows[key]=[None if k==-3 else size,k>=0 or k==-4]
            if k>=0:visit(key,k)
    try:
        visit('',meta['idx'])
        snap=dict(ts=meta['ts'],stamp=path.stat().st_mtime_ns,root=meta['root'],size=meta['scan'],
                  errors=meta['err'],count=meta['total'],rows=rows,partial=False)
        persist(snap)
        return snap
    except OSError:return None

def compare(now):
    if now is None:return {'error':True}
    previous=[]
    for path in storage(now['root']).glob('*.json.gz'):
        try:
            if int(path.name[:-8])>=now['stamp']:continue
            with gzip.open(path,'rt',encoding='utf-8') as f:item=json.load(f)
            if item['root']==now['root'] and isinstance(item['rows'],dict):previous.append(item)
        except (ValueError,OSError,KeyError,EOFError):continue
    previous.sort(key=lambda item:item['stamp'],reverse=True)
    return dict(limit=LIMIT,current=now,previous=previous[:KEEP-1])
