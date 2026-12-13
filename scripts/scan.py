"""Read allocated sizes without following symlinks or crossing volumes."""
from language import local
from storage import WIN,link,allocated
import os,sys,gzip,json,time,stat,base64,subprocess,plistlib
from pathlib import Path

class ScanStopped(Exception):pass

def scan(root,dest,progress=None,checkpoint=None):
    if WIN and link(os.lstat(root)):raise SystemExit(local('请选择本地目录，跳过联接点。','Choose a local directory instead of a junction.'))
    root=os.path.realpath(root)
    dev=os.stat(root).st_dev
    seen=set()
    total=errors=0
    blocks=[]
    def visit(path):
        nonlocal errors,total
        rows=[]
        size=0
        try:
            with os.scandir(path) as stream:
                for item in stream:
                    if checkpoint:checkpoint()
                    try:
                        st=os.lstat(item.path) if WIN else item.stat(follow_symlinks=False)
                    except OSError:
                        errors+=1
                        rows.append([item.name,0,-3,0])
                        continue
                    if st.st_dev!=dev:continue
                    total+=1
                    if progress and total%10000==0:progress(total)
                    n=allocated(item.path,st)
                    kind=-1
                    if WIN and link(st):kind=-2
                    elif stat.S_ISDIR(st.st_mode):
                        kind,sub=visit(item.path)
                        n+=sub
                    elif not stat.S_ISREG(st.st_mode):
                        kind=-2
                    elif st.st_nlink>1:
                        if st.st_ino in seen:n=0
                        seen.add(st.st_ino)
                    size+=n
                    rows.append([item.name,n,kind,str(st.st_ino)])
        except OSError:
            errors+=1
            if not rows:return -3,0
        if checkpoint:checkpoint()
        rows.sort(key=lambda k:-k[1])
        if not rows:return -4,0
        blocks.append(base64.b64encode(gzip.compress(json.dumps(rows,separators=(',',':')).encode(),compresslevel=2,mtime=0)).decode())
        if not progress and len(blocks)%25000==0:print(total,local('项','entries'),len(blocks),local('个目录','directories'),flush=True)
        return len(blocks)-1,size
    i,b=visit(root)
    if i<0:raise SystemExit(local('目录为空或没有读取权限。','Empty or unreadable root'))
    result=dict(root=root,idx=i,scan=b,err=errors,total=total,ts=time.strftime('%Y.%m.%d %H:%M'),blocks=blocks)
    if not progress:print(local('已扫描','Scanned'),total,local('项，读取错误','items. Read errors'),errors,flush=True)
    with open(dest,'x',encoding='utf-8') as f:
        for i,chunk in enumerate(json.JSONEncoder(separators=(',',':')).iterencode(result)):
            if checkpoint and not i%256:checkpoint()
            f.write(chunk)
    return result
if __name__=='__main__':
    os.umask(0o077)
    scan(sys.argv[1],sys.argv[2])
