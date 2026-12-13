"""Scan one local volume or folder and keep its private map running."""
import argparse,os,sys,tempfile,subprocess
from pathlib import Path
from language import local
from host_cli import detect,LABEL,command
from scan import scan

def main():
    if os.name=="nt":sys.stdout.reconfigure(encoding="utf-8")
    parser=argparse.ArgumentParser()
    parser.add_argument('--agent',choices=('auto','codex','workbuddy','claude'),default='auto')
    parser.add_argument('--root',type=Path)
    parser.add_argument('--minutes',type=int,default=60)
    opt=parser.parse_args()
    agent=detect(opt.agent)
    if agent=='unknown':parser.error(local('未识别宿主，请用 --agent 指定 codex、claude 或 workbuddy。','Unknown host. Set --agent codex, claude or workbuddy.'))
    if not command(agent):print(local('未找到 '+LABEL[agent]+'，仍可浏览地图。','CLI not found: '+LABEL[agent]+'. Map available without AI.'),flush=True)
    root=opt.root or (Path(os.environ['SystemRoot']).anchor if os.name=='nt' else '/System/Volumes/Data')
    os.umask(0o077)
    run=Path(tempfile.mkdtemp(prefix='disk-map-'))
    print(LABEL[agent],run,flush=True)
    scan(root,run/'scan.json')
    args=[sys.executable,'-B',str(Path(__file__).with_name('map.py')),str(run/'scan.json'),
          '--serve','--agent',agent,'--minutes',str(opt.minutes),'--queue',str(run/'review.jsonl')]
    if os.name=='nt':sys.exit(subprocess.call(args))
    os.execv(sys.executable,args)

if __name__=='__main__':main()
