"""Bounded metadata pages. Only server-issued row numbers can select children."""
import json

LIMIT=1000
EXTRA=3

class Pages:
    def __init__(self,root,index,catalog,older=None):
        self.root=root
        self.index=index
        self.catalog=catalog
        self.older=older
        self.path=()
        self.offset=0
        self.pages={}
        self.load()

    def load(self):
        if self.path not in self.pages:
            # The callback resolves only snapshot indices, never OS paths.
            current=self.catalog(self.index) if self.index>=0 else {}
            old=self.older.get(self.path,{}) if self.older is not None else {}
            rows=[]
            for name in current.keys()|old.keys():
                size,idx=current.get(name,(None,-1))
                before,folder=old.get(name,(None,False))
                kind='dir' if idx>=0 or idx==-4 or (name not in current and folder) else 'file'
                if idx==-3:kind='unknown'
                if idx==-2:kind='link'
                rows.append((name,size,idx,before,kind))
            rows.sort(key=lambda r:(-(r[1] if r[1] is not None else -1),-(r[3] or 0),r[0]))
            self.pages[self.path]=rows
        self.rows=self.pages[self.path]
        self.visible=self.rows[self.offset:self.offset+LIMIT]

    def metadata(self):
        def entry(i,r):
            name,size,idx,before,kind=r
            return [i,name,kind,size]+([before] if self.older is not None else [])
        remaining=self.rows[self.offset+len(self.visible):]
        data=dict(folder=self.path[-1] if self.path else self.root,offset=self.offset,total=len(self.rows),
                  columns=['id','name','type','bytes'],items=[entry(i,r) for i,r in enumerate(self.visible,1)],
                  remaining_count=len(remaining),remaining_known_bytes=sum(r[1] or 0 for r in remaining),
                  remaining_unknown=sum(r[1] is None for r in remaining))
        if self.older is not None:
            data['columns'].append('before_bytes')
            data['remaining_known_before_bytes']=sum(r[3] or 0 for r in remaining)
            data['remaining_unknown_before']=sum(r[3] is None for r in remaining)
        return data

    def advance(self,op):
        if op=='next' and self.offset+LIMIT<len(self.rows):
            self.offset+=LIMIT
        elif type(op) is int and 1<=op<=len(self.visible):
            name,_,idx,_,kind=self.visible[op-1]
            if kind!='dir':return False
            self.index=idx
            self.path+=(name,)
            self.offset=0
        elif op=='root' and (self.path or self.offset):
            self.path=()
            self.offset=0
        else:return False
        self.load()
        return True

def request(answer):
    try:data=json.loads(answer)
    except ValueError:return None
    if isinstance(data,dict) and 'disk_page' in data and set(data)<={'disk_page','findings'}:
        op=data['disk_page']
        if type(op) is int or op in ('next','root'):
            note=data.get('findings','')
            return op,note[:600] if isinstance(note,str) else ''
    return None
