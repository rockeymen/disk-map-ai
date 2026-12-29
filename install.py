"""Install the checked-out skill for one host and optionally start its local map."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from scripts.language import local

NAME = 'disk-map-ai'
SOURCE = Path(__file__).resolve().parent
HOSTS = {'codex': '.codex', 'claude': '.claude', 'workbuddy': '.workbuddy'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--agent', required=True, choices=HOSTS)
    parser.add_argument('--run', action='store_true', help=local('安装后启动地图','Start the map after installation'))
    parser.add_argument('--root', type=Path, help=local('只扫描指定目录','Limit the scan to one directory'))
    args = parser.parse_args()
    home = Path.home() / HOSTS[args.agent]
    if args.agent == 'codex' and os.environ.get('CODEX_HOME'):
        home = Path(os.environ['CODEX_HOME']).expanduser()
    skills = home / 'skills'
    dest = skills / NAME
    files = [Path('SKILL.md'), Path('LICENSE')]
    for folder, pattern in [('assets', '*.html'), ('assets', '*.js'), ('scripts', '*.py')]:
        files.extend(p.relative_to(SOURCE) for p in (SOURCE / folder).glob(pattern))
    if Path('scripts/launch.py') not in files or Path('assets/map.html') not in files:
        parser.error(local('请先下载完整仓库。','Download the complete repository before installing.'))
    skills.mkdir(parents=True, exist_ok=True)
    if dest.is_symlink():
        parser.error(local('安装位置是符号链接，未做修改。','Destination is a symbolic link. No changes made.'))
    if dest.exists():
        if any(not (dest / f).is_file() or (dest / f).read_bytes() != (SOURCE / f).read_bytes() for f in files):
            parser.error(local('已安装不同版本，请先检查当前文件。','A different installation exists. Review it before replacing any files.'))
        print(local('已安装于','Already installed:'), dest, flush=True)
    else:
        with tempfile.TemporaryDirectory(dir=skills) as tmp:
            stage = Path(tmp) / NAME
            for f in files:
                (stage / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(SOURCE / f, stage / f)
            stage.rename(dest)
        print(local('已安装到','Installed:'), dest, flush=True)
    if args.run:
        cmd = [sys.executable, '-B', str(dest / 'scripts/launch.py'), '--agent', args.agent]
        if args.root:
            cmd.extend(['--root', str(args.root)])
        if os.name == 'nt':
            sys.exit(subprocess.call(cmd))
        os.execv(sys.executable, cmd)


if __name__ == '__main__':
    main()
