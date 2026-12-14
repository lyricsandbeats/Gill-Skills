const test = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const cli = require.resolve('../bin/gill-skills.cjs');
const command = require(cli);
const filter = ['--source', 'lyricsandbeats/Gill-Skills'];

test('only global Gill installs by default', () => {
  assert.deepEqual(command(['update']), ['update', '--global', ...filter]);
  assert.deepEqual(command(['check', '-p']), ['check', '--project', ...filter]);
});
test('names and scope are intersected with the fixed source', () => {
  assert.deepEqual(command(['update', 'dj-music-cleanup', '--project']),
    ['update','dj-music-cleanup','--project',...filter]);
  assert.deepEqual(command(['check','-g','my-alias']), ['check','my-alias','--global',...filter]);
});
test('refuse options that could widen or redirect updates', () => {
  for (const arg of ['--discover','--prune','--source','--yes','*','../a','a b','']) {
    assert.throws(() => command(['update',arg]));
  }
  for (const args of [['add'],['update','a','b'],['check','-g','-p']]) {
    assert.throws(() => command(args));
  }
});
test('real CLI skips an identically named skill from another source', t => {
  const cwd = fs.mkdtempSync(path.join(os.tmpdir(), 'gill-test-'));
  t.after(() => fs.rmSync(cwd, {recursive:true,force:true}));
  const home = path.join(cwd,'.agents');
  fs.mkdirSync(home);
  const skills = {'dj-music-cleanup':{source:'example/elsewhere',sourceType:'github',
    sourceUrl:'https://github.com/example/elsewhere.git',skillPath:'dj-music-cleanup/SKILL.md',
    skillFolderHash:'a'.repeat(40),commit:'b'.repeat(40),computedHash:'c'.repeat(64)}};
  const files = [path.join(home,'.skill-lock.json'),path.join(cwd,'skills-lock.json')];
  files.forEach((f,i)=>fs.writeFileSync(f,JSON.stringify({version:i?1:3,skills})));
  const before = files.map(f=>fs.readFileSync(f));
  for (const scope of ['-g','-p']) {
    const result=spawnSync(process.execPath,[cli,'update','dj-music-cleanup',scope],{
      cwd,encoding:'utf8',timeout:10000,
      env:{...process.env,HOME:cwd,USERPROFILE:cwd,XDG_CONFIG_HOME:cwd,DO_NOT_TRACK:'1'}
    });
    assert.equal(result.status,0,result.stderr);
    assert.match(result.stdout,/No installed skills found for the requested source/);
    assert.deepEqual(files.map(f=>fs.readFileSync(f)),before);
  }
});
