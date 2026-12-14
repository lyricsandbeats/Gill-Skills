"""Local helper. Network research and review are performed by the skill host."""
import sys, os, json, re, subprocess, hashlib, shutil, unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PROFILE=Path(os.environ.get("DJ_PROFILE",str(Path.home()/".config"/ROOT.name/"profile.json"))).expanduser()
def require(ok,msg):
    if not ok: raise ValueError(msg)
def norm(s): return unicodedata.normalize("NFC",s)
def key(s): return re.sub(r'[\W_]+','',norm(s).casefold())
def clean(artist,title,genre,cfg):
    title=re.sub(r'(?i)\s*[\[(](?:official\s+)?(?:audio|lyric video|music video|visuali[sz]er|video|\d+\s*k(?:bps)?)[\])]','',title).strip()
    pieces=re.split(r'\s+[-–—]\s+',title)
    while len(pieces)>1 and key(artist) and key(pieces[0])==key(artist): pieces.pop(0)
    while len(pieces)>1 and key(artist) and key(pieces[-1])==key(artist): pieces.pop()
    title=' - '.join(pieces)
    genre=cfg['genre_map'].get(genre,genre)
    g=re.sub(r'\s*/\s*','/',genre.lower())
    if any(re.search(r'(?<!\w)'+re.escape(v.lower())+r'(?!\w)',g) for v in cfg['original_mix_genres']) and not re.search(r'(?i)\b(?:mix(?:ed)?|remix|extended|edit|dub|version|bootleg|rework|reprise|instrumental|vip|mashup|remaster(?:ed)?|live|acapella|a cappella)\b',title):
        title+=' (Original Mix)'
    return title,genre
def quote(s):
    require(isinstance(s,str) and not any(ord(c)<32 for c in s),'Invalid control character')
    return json.dumps(s,ensure_ascii=False)
def music(body):
    script='with timeout of 12 seconds\ntell application "/System/Applications/Music.app"\n'+body+'\nend tell\nend timeout'
    return subprocess.run(['osascript','-'],input=script,text=True,capture_output=True,check=True,timeout=60).stdout.rstrip('\n')
def pool(cfg):
    return 'set pl to user playlist '+quote(cfg['playlist'])+'\nif (count tracks of pl) > 1000 then error "Choose a smaller playlist"\nset trackPool to get tracks of pl\n'
def inventory(cfg,root):
    raw=music(pool(cfg)+'''
set buf to ""
repeat with t in trackPool
 try
  set p to POSIX path of (location of t as alias)
  set d to date added of t
  set stamp to (year of d as text) & "-" & (month of d as integer) & "-" & day of d
  set buf to buf & (persistent ID of t) & tab & stamp & tab & p & tab & (artist of t) & tab & (name of t) & tab & (genre of t) & tab & (album of t) & linefeed
 on error number errNum
  if errNum is -1712 then error "Timeout"
  set buf to buf & "SKIP" & linefeed
 end try
end repeat
return buf''')
    rows=[]
    for line in raw.splitlines():
        fields=line.split('\t')
        if len(fields)!=7:
            print('Skipped unreadable playlist row',file=sys.stderr);continue
        uid,date,p,*tags=fields
        path=Path(p).resolve()
        if root in path.parents and path.is_file() and path.suffix.lower() in ('.mp3','.aif','.aiff','.m4a','.wav','.alac'):
            rows.append(dict(id=uid,date='-'.join(v.zfill(2) for v in date.split('-')),path=p,before=tags))
    require(len(set(r['id'] for r in rows))==len(rows),'Duplicate IDs in playlist')
    return rows
def change(cfg,rows):
    body=pool(cfg)+'set ids to get persistent ID of every track of pl\nset verified to ""\n'
    for r in rows:
        uid=quote(r['id'])
        body+='set k to 0\nrepeat with j from 1 to count ids\nif item j of ids is '+uid+' then set k to j\nend repeat\nif k is 0 then error "Missing track"\nset t to item k of trackPool\n'
        guard='if persistent ID of t is not '+uid+' then error "ID mismatch"\n'
        body+=guard+'if (POSIX path of (location of t as alias)) is not '+quote(r['path'])+' then error "Path changed"\nconsidering case and punctuation\n'
        names=['artist','name','genre','album']
        def checks(values):
            return ''.join('if ('+field+' of t as text) is not '+quote(val)+' then error "Check '+field+'"\n' for field,val in zip(names,values))
        body+=checks(r['before'])
        for i in (2,3,0,1):
            if r['before'][i]!=r['after'][i]:
                body+=guard+'set '+names[i]+' of t to '+quote(r['after'][i])+'\n'
        body+=guard+checks(r['after'])+'end considering\nset verified to verified & (persistent ID of t) & linefeed\n'
    return body+'return verified'
def digest(path):
    with open(path,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(path,obj):
    with open(path,'x',encoding='utf8') as f:json.dump(obj,f,ensure_ascii=False,indent=2)
def main(args):
    cmd,*a=args
    if cmd == "rekordbox":
        import rekordbox
        return rekordbox.main(a)
    if cmd=='setup':
        cfg=json.load(open(a[0] if a else ROOT/'profile.json'))
        require(cfg['folder'] and cfg['sources'] and cfg['playlist'],'Choose folder, sources and playlist')
        root=Path(cfg['folder']).expanduser().resolve(strict=True)
        require(root.is_dir() and root!=Path('/') and os.access(root,os.R_OK|os.X_OK),'Folder unavailable')
        cfg['folder']=str(root)
        PROFILE.parent.mkdir(parents=True,exist_ok=True)
        if PROFILE.exists():require('--replace' in a,'Profile exists. Use --replace after reviewing settings.')
        tmp=PROFILE.with_suffix('.new')
        save(tmp,cfg);tmp.chmod(0o600);tmp.replace(PROFILE);print(PROFILE);return
    cfg=json.load(open(PROFILE));root=Path(cfg['folder']).resolve(strict=True)
    if cmd=='preview':
        rows=inventory(cfg,root)
        if len(a)>1:rows=[r for r in rows if r['date']==a[1]]
        for r in rows:
            ar,ti,ge,al=r['before'];ti,ge=clean(ar,ti,ge,cfg)
            r['after']=[ar,ti,ge,al]
        save(a[0],rows);print(len(rows));return
    require(cmd=='apply' and len(a)==3 and digest(a[0])==a[2],'Supply the approved plan SHA256 and a fresh backup folder')
    rows=json.load(open(a[0]));live={r['id']:r for r in inventory(cfg,root)}
    require(rows and len(rows)==len(set(r['id'] for r in rows))==len(set(r['path'] for r in rows)),'Empty or duplicate plan')
    for r in rows:
        require(all(live.get(r['id'],{}).get(k)==r[k] for k in ('path','before','date')),'Stale plan. Refresh preview.')
        require(len(r['after'])==4 and all(v.strip() for v in r['after'][:3]),'Missing required tag')
        change(cfg,[r])
    dest=Path(a[1]).resolve()
    require(root not in dest.parents and root!=dest,'Keep backups outside Music')
    dest.mkdir(mode=0o700,parents=True,exist_ok=False)
    save(dest/'plan.json',rows)
    for r in rows:
        p=Path(r['path']);q=dest/(r['id']+p.suffix)
        require(re.fullmatch('[A-Fa-f0-9]{16}',r['id']),'Unexpected ID')
        shutil.copy2(p,q);require(digest(p)==digest(q),'Backup failed')
    size=max(1,min(10,int(cfg['batch_size'])))
    for start in range(0,len(rows),size):
        group=rows[start:start+size]
        require(music(change(cfg,group)).splitlines()==[r['id'] for r in group],'Readback incomplete')
        print('Verified',start+len(group),flush=True)
    fresh={r['id']:r for r in inventory(cfg,root)}
    save(dest/'results.json',[fresh.get(r['id']) for r in rows])
    require(all(list(map(norm,fresh[r['id']]['before']))==list(map(norm,r['after'])) for r in rows),'Final tag mismatch')
if __name__=='__main__':
    try:main(sys.argv[1:])
    except subprocess.CalledProcessError as e:sys.exit(e.stderr)
