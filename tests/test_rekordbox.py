"""Offline CLI integration test. No DJ app, real music or credentials required."""
import datetime
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

skill = Path(sys.argv[1] if len(sys.argv)>1 else 'Skills/dj-music-cleanup').resolve()
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    xml = root / 'export.xml'
    def run(cmd, *args, ok=True):
        result = subprocess.run([sys.executable, '-B', skill/'scripts/dj.py', 'rekordbox',
                                 cmd, *args, '--config', 'profile.json'], cwd=root,
                                capture_output=True, text=True)
        assert (result.returncode == 0) == ok, result.stderr
        return result.stdout

    audio = root / 'track #1.mp3'
    audio.touch()
    today = datetime.date.today()
    rows = ''.join(f'<TRACK TrackID="{i}" Genre="House" Name="&lt;test&gt;" '
                   f'DateAdded="{today if i>5 else "2001-01-01"}" '
                   f'Location="{audio.as_uri() if i==6 else i}"/>' for i in range(1,8))
    refs = ''.join(f'<TRACK Key="{i}"/>' for i in range(1,6))
    original = f"""<DJ_PLAYLISTS><COLLECTION>{rows}</COLLECTION><PLAYLISTS>
    <NODE Type="0" Name="ROOT"><NODE Type="0" Name="DJ">
    <NODE Type="1" Name="A/B">{refs}</NODE>
    <NODE Type="1" Name="Chill">{refs[:refs.index('<TRACK Key="4"')]}</NODE>
    <NODE Type="1" Name="Events"><TRACK Key="6"/></NODE></NODE></NODE>
    </PLAYLISTS></DJ_PLAYLISTS>"""
    xml.write_text(original)
    run('setup',xml,'--include','1','--exclude','4')
    assert 'months' in run('settings')
    for action in ('learn','review','audit'):
        run(action,xml,'--out',action)
    plan = root/'review/plan.json'
    p = json.loads(plan.read_text())
    assert len(p['rows']) == 2 and '&lt;test&gt;' in (root/'review/review.html').read_text()
    row = p['rows'][0]
    assert row['primary']==[['DJ','A/B']] and row['secondary']==[['DJ','Chill']]
    def apply(name, ok):
        raw=json.dumps(p).encode()
        plan.write_bytes(raw)
        run('apply',xml,'--out',name,'--plan',plan,'--approve',hashlib.sha256(raw).hexdigest(),ok=ok)
    apply('empty',False)
    row['approved']=[['DJ','Events']]
    apply('scope',False)
    row['approved']=row['primary']+row['secondary']
    xml.write_text(original+' ')
    apply('stale',False)
    xml.write_text(original)
    run('apply',xml,'--out','bad','--plan',plan,'--approve','wrong',ok=False)
    apply('ready',True)
    assert 'track #1.mp3' in (root/'ready/group-1.m3u8').read_text()
    run('verify',xml,'--plan','ready/batches.json','--out','before',ok=False)
    xml.write_text(original+' ')
    run('verify',xml,'--plan','ready/batches.json','--out','incomplete',ok=False)
    assert 'missing' in (root/'incomplete/verification.json').read_text()
    xml.write_text(original.replace('<TRACK Key="1"/>','<TRACK Key="1"/><TRACK Key="6"/>'))
    run('verify',xml,'--plan','ready/batches.json','--out','after')
    xml.write_text(original.replace('Name="A/B"', 'Name="A/B" KeyType="1"'))
    run('learn',xml,'--out','unsupported',ok=False)
    print("Rekordbox CLI passed")
