"""Install an Agent Skills folder or prepare a Claude upload. No network required."""
import argparse, shutil, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = ROOT.name
TARGETS = {'claude':None, 'claude-code':'.claude', 'gemini-cli':'.gemini',
           'antigravity':'.gemini/config', 'antigravity-cli':'.gemini/config',
           'codex':'.agents', 'cursor':'.cursor', 'github-copilot':'.copilot',
           'opencode':'.config/opencode', 'goose':'.config/goose'}
FILES = ['SKILL.md','profile.json','scripts/dj.py','scripts/rekordbox.py','scripts/install.py','agents/openai.yaml']

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('targets',nargs='*',help='Agent names, or omit for a menu')
    parser.add_argument('--project',type=Path,help='Local project directory instead of global installation')
    parser.add_argument('--output',type=Path,default=Path.cwd(),help='Claude ZIP destination directory')
    parser.add_argument('--dry-run',action='store_true')
    args = parser.parse_args()
    names = list(TARGETS)
    choices = args.targets
    if not choices:
        print('Install',NAME,'in',args.project or Path.home())
        for n,t in enumerate(names,1):
            print(n,t if n!=1 else 'Claude app / web (create upload ZIP)')
        choices=input('Select numbers separated by spaces: ').replace(',',' ').split()
    aliases={'gemini':'gemini-cli','anti-gravity':'antigravity','claude-app':'claude'}
    choices=[names[int(t)-1] if t in map(str,range(1,len(names)+1)) else aliases.get(t,t) for t in choices]
    if not choices or not set(choices)<=set(names):
        parser.error('Choose from '+', '.join(names))
    if any(not (ROOT/f).is_file() or ROOT not in (ROOT/f).resolve().parents for f in FILES):
        parser.error('Use a complete skill folder')
    if 'name: '+NAME not in (ROOT/'SKILL.md').read_text(encoding='utf8').splitlines():
        parser.error('Keep the original folder name')
    destinations=set()
    for target in choices:
        if target=='claude':
            destinations.add(args.output.resolve()/(NAME+'.zip'))
        elif args.project:
            sub={'claude-code':'.claude','goose':'.goose'}.get(target,'.agents')
            destinations.add(args.project.resolve()/sub/'skills'/NAME)
        else:
            destinations.add(Path.home()/TARGETS[target]/'skills'/NAME)
    for dest in sorted(destinations):
        print(dest)
        if dest.exists() or dest.is_symlink():
            parser.error('Destination already exists. No files replaced: '+str(dest))
    if 'claude' in choices:
        print('Upload the ZIP manually in Claude Skills. Review profile.json before sharing.')
    if args.dry_run:return
    for dest in sorted(destinations):
        dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.suffix=='.zip':
            with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED) as archive:
                for f in FILES:archive.write(ROOT/f,NAME+'/'+f)
        else:
            dest.mkdir()
            for f in FILES:
                (dest/f).parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(ROOT/f,dest/f)
if __name__=='__main__':main()
