"""Use the host UI language for terminal messages and as a browser fallback."""
import locale
import os
import subprocess
import sys
from functools import lru_cache


@lru_cache(maxsize=1)
def system_language():
    try:
        if sys.platform == 'darwin':
            values = subprocess.check_output(
                ['/usr/bin/defaults', 'read', '-g', 'AppleLanguages'],
                stderr=subprocess.DEVNULL, timeout=2, text=True)
            language = values.strip().strip('()').split(',')[0].strip().strip('"')
        elif os.name == 'nt':
            import ctypes
            return 'zh-CN' if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff == 4 else 'en'
        else:
            language = locale.getlocale()[0]
    except (OSError, ValueError, subprocess.SubprocessError):
        language = os.getenv('LANG')
    return 'zh-CN' if (language or '').lower().startswith('zh') else 'en'


def local(zh, en):
    return zh if system_language() == 'zh-CN' else en
