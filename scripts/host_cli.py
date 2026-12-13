"""Resolve the launching host once, never from HTTP input or CLI install order."""
import os,sys
from pathlib import Path

LABEL={'codex':'Codex CLI','claude':'Claude Code CLI','workbuddy':'WorkBuddy CLI','unknown':'未识别启动方'}

def detect(agent='auto'):
    if agent!='auto':return agent
    markers={'workbuddy':('WORKBUDDY','WORKBUDDY_SESSION_ID','CODEBUDDY','CODEBUDDY_SESSION_ID','CODEBUDDY_CLI'),
             'claude':('CLAUDECODE','CLAUDE_CODE_ENTRYPOINT','CLAUDE_CODE_SESSION_ID'),
             'codex':('CODEX_THREAD_ID','CODEX_SHELL','CODEX_CI')}
    matches=[k for k,keys in markers.items() if any(os.getenv(x) for x in keys)]
    return matches[0] if len(matches)==1 else 'unknown'

def tool(name):
    dirs=[x for x in os.get_exec_path() if os.path.isabs(x)]
    dirs.extend(str(Path.home()/x) for x in ('.local/bin','.npm-global/bin'))
    if os.name=='nt' and os.getenv('APPDATA'):dirs.append(str(Path(os.environ['APPDATA'])/'npm'))
    for directory in dirs:
        for ext in (('.exe','.cmd','.bat') if os.name=='nt' else ('',)):
            p=Path(directory)/(name+ext)
            if p.is_file() and os.access(p,os.X_OK):return str(p)

def command(agent):
    if agent=='codex' and sys.platform=='darwin':
        for path in ('/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex','/Applications/Codex.app/Contents/Resources/codex'):
            if os.access(path,os.X_OK):return [path]
    if agent=='workbuddy':
        roots=[Path('/Applications/WorkBuddy.app/Contents/Resources'),Path.home()/'Applications/WorkBuddy.app/Contents/Resources']
        if os.name=='nt':
            roots=[Path(os.environ[k])/sub/'resources' for k in ('LOCALAPPDATA','ProgramFiles') if k in os.environ for sub in ('Programs/WorkBuddy','WorkBuddy')]
        versions=Path.home()/'.workbuddy/binaries/node/versions'
        node=next((str(p) for p in sorted(versions.glob('*/node.exe' if os.name=='nt' else '*/bin/node'),reverse=True) if p.is_file()),None) or tool('node')
        for root in roots:
            entry=root/'app.asar.unpacked/cli/dist/codebuddy-lite-wb.mjs'
            if node and entry.is_file():return [node,str(entry)]
        path=tool('codebuddy') or tool('cbc') or tool('workbuddy')
    elif agent in ('codex','claude'):path=tool(agent)
    else:return []
    return [path] if path else []
