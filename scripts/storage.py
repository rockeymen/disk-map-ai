"""Platform-specific allocation and link handling."""
import os,stat
WIN=os.name=='nt'
if WIN:
    import ctypes as C
    from ctypes import wintypes as W
    compressed=C.WinDLL('kernel32',use_last_error=True).GetCompressedFileSizeW
    compressed.argtypes=[W.LPCWSTR,C.POINTER(W.DWORD)]
    compressed.restype=W.DWORD

def link(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st,'st_file_attributes',0)&0x400)

def allocated(path,st):
    if not WIN:return st.st_blocks*512
    if not stat.S_ISREG(st.st_mode) or link(st):return 0
    high=W.DWORD()
    C.set_last_error(0)
    low=compressed(str(path),C.byref(high))
    if low==0xffffffff and C.get_last_error():return st.st_size
    return high.value<<32 | low

def reveal(path):
    import subprocess
    if WIN:
        exe=os.path.join(os.environ['SystemRoot'],'explorer.exe')
        subprocess.Popen([exe,'/select,',str(path)])
    else:subprocess.run(['/usr/bin/open','-R',str(path)],check=True,timeout=10)
