"""Read-only, bounded macOS measurements for the storage recommendations."""
import re, subprocess, time, threading, os
from pathlib import Path

def run(*cmd,limit=2):
    return subprocess.run(cmd,env=dict(os.environ,LC_ALL='C'),timeout=limit,
                          capture_output=True,text=True,errors='replace',check=True).stdout

def read():
    result={'uptime':None,'swap':None,'trash':None,'trashState':'unknown'}
    if os.name=='nt':
        import ctypes as c
        class Bin(c.Structure):
            _pack_=1
            _fields_=[('size',c.c_uint32),('bytes',c.c_int64),('count',c.c_int64)]
        info=Bin(c.sizeof(Bin))
        tick=c.windll.kernel32.GetTickCount64
        tick.restype=c.c_uint64
        result['uptime']=tick()//1000
        if c.windll.shell32.SHQueryRecycleBinW(None,c.byref(info))==0:
            result.update(trash=info.bytes,trashState='ok')
        try:
            ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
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
    try:
        folder=Path.home()/'.Trash'
        with os.scandir(folder) as entries:
            empty=next(entries,None) is None
        result['trash']=0 if empty else int(run('/usr/bin/du','-skx',str(folder),limit=6).split()[0])*1024
        result['trashState']='ok'
    except PermissionError:result['trashState']='denied'
    except (OSError,subprocess.SubprocessError,ValueError,IndexError):pass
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
