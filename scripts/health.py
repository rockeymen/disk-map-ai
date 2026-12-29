"""Read-only, bounded macOS and Windows measurements for the storage recommendations."""
import re, subprocess, time, threading, os
from pathlib import Path

def run(*cmd,limit=2):
    return subprocess.run(cmd,env=dict(os.environ,LC_ALL='C'),timeout=limit,
                          capture_output=True,text=True,errors='replace',check=True).stdout

def measurement(source,count,size):
    if count<0 or (size is not None and size<0):raise ValueError
    values=dict(trashSource=source,trashCount=count,trash=None,trashState='unknown')
    if size is None:return values
    if not count and size:
        values.update(trashState='verify',trashReported=size)
    else:values.update(trash=size,trashState='ok')
    return values

ERRORS=(OSError,subprocess.SubprocessError,ValueError,IndexError,OverflowError)
FINDER_SCRIPT="""tell application "Finder"
    set n to count of items of trash
    set b to physical size of trash
    if b is missing value then set b to size of trash
    if b is missing value then return (n as text) & "|?"
    return (n as text) & "|" & (b as text)
end tell"""

def mac_trash():
    folder=Path.home()/'.Trash'
    try:
        with os.scandir(folder) as entries:
            count=sum(1 for entry in entries if entry.name not in ('.DS_Store','.localized'))
        size=int(run('/usr/bin/du','-skx',str(folder),limit=6).split()[0])*1024 if count else 0
        return measurement('startup',count,size)
    except ERRORS as exc:
        denied=isinstance(exc,PermissionError)
    try:
        # Finder can return a cached size even when it reports no items.
        count,size=run('/usr/bin/osascript','-e',FINDER_SCRIPT,limit=6).strip().split('|')
        return measurement('finder',int(count),None if size=='?' else round(float(size.replace(',','.'))))
    except ERRORS:
        return dict(trash=None,trashState='denied' if denied else 'unknown')

def query_bin():
    import ctypes as c
    class Bin(c.Structure):
        # shellapi.h uses byte packing only on 32-bit Windows.
        if c.sizeof(c.c_void_p)==4:_pack_=1
        _fields_=[('size',c.c_uint32),('bytes',c.c_int64),('count',c.c_int64)]
    info=Bin(c.sizeof(Bin))
    query=c.windll.shell32.SHQueryRecycleBinW
    query.argtypes=[c.c_wchar_p,c.POINTER(Bin)]
    query.restype=c.c_int32
    if query(None,c.byref(info))!=0:raise OSError('SHQueryRecycleBinW')
    return measurement('windows',info.count,info.bytes)

EXPLORER_SCRIPT="""
$ErrorActionPreference = 'Stop'
$bin = (New-Object -ComObject Shell.Application).NameSpace(10)
if ($null -eq $bin) { throw 'Unavailable' }
$items = $bin.Items()
$count = $items.Count
[long]$bytes = 0
for ($i=0; $i -lt $count; $i++) {
    $entry = $items.Item($i)
    $size = $entry.ExtendedProperty('System.Size')
    if ($null -eq $size -or [long]$size -lt 0 -or $entry.IsFolder) {
        Write-Output "$count|?"
        exit
    }
    $bytes += [long]$size
}
Write-Output "$count|$bytes"
"""

def windows_trash(ps):
    try:
        primary=query_bin()
        if primary['trashState']=='ok':return primary
    except (OSError,AttributeError,ValueError):
        primary=None
    try:
        count,size=run(str(ps),'-NoProfile','-NonInteractive','-Command',EXPLORER_SCRIPT,limit=6).strip().split('|')
        fallback=measurement('explorer',int(count),None if size=='?' else int(size))
        if primary and not (fallback["trashCount"] and fallback["trash"]):return primary
        return fallback
    except ERRORS:
        return primary or dict(trash=None,trashState='unknown')


def read():
    result={'uptime':None,'swap':None,'trash':None,'trashState':'unknown'}
    if os.name=='nt':
        import ctypes as c
        tick=c.windll.kernel32.GetTickCount64
        tick.restype=c.c_uint64
        result['uptime']=tick()//1000
        ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        result.update(windows_trash(ps))
        try:
            mb=run(str(ps),'-NoProfile','-NonInteractive','-Command','(Get-CimInstance Win32_PageFileUsage | Measure-Object CurrentUsage -Sum).Sum',limit=5)
            result['swap']=int(mb.strip())*1048576
        except (ValueError,OSError,subprocess.SubprocessError):pass
        return result
    try:
        boot=int(re.search(r'sec\s*=\s*(\d+)',run('/usr/sbin/sysctl','-n','kern.boottime'))[1])
        result['uptime']=max(0,int(time.time())-boot)
    except (OSError,subprocess.SubprocessError,TypeError,ValueError):pass
    try:
        size,unit=re.search(r'\bused\s*=\s*([\d.]+)([KMGT]?)',run('/usr/sbin/sysctl','-n','vm.swapusage')).groups()
        result['swap']=round(float(size)*1024**(' KMGT'.index(unit) if unit else 0))
    except (OSError,subprocess.SubprocessError,AttributeError,ValueError):pass
    result.update(mac_trash())
    return result

class Monitor:
    def __init__(self,first):
        self.value=first
        self.next=time.monotonic()+30
        self.lock=threading.Lock()
    def get(self,force=False):
        now=time.monotonic()
        if (now>=self.next or (force and self.next-now<28)) and self.lock.acquire(False):
            def update():
                try:
                    self.value=read()
                    self.next=time.monotonic()+30
                finally:self.lock.release()
            threading.Thread(target=update,daemon=True).start()
        return self.value
