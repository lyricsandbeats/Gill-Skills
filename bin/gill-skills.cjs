#!/usr/bin/env node
'use strict';

const { spawnSync } = require('node:child_process');

const usage = 'gill-skills <check|update> [installed-skill-name] [--project | --global]';
const source = 'lyricsandbeats/Gill-Skills';

function command([action, ...args]) {
  if (!['check', 'update'].includes(action)) throw new Error(usage);
  let scope, name;
  for (const arg of args) {
    if (['--global', '-g', '--project', '-p'].includes(arg)) {
      if (scope) throw new Error('Choose exactly one installation scope.');
      scope = arg === '-p' || arg === '--project' ? '--project' : '--global';
    } else {
      if (name || !/^[a-z0-9][a-z0-9_-]*$/i.test(arg)) throw new Error(usage);
      name = arg;
    }
  }
  // Construct a new argument list. Never forward arbitrary options to skills.
  return [action, ...(name ? [name] : []), scope || '--global', '--source', source];
}

if (require.main === module) {
  const args = process.argv.slice(2);
  if (!args.length || ['-h', '--help'].includes(args[0])) {
    console.log(usage + '\nDefaults to global. Only tracked Gill-Skills installations are eligible.');
  } else {
    try {
      const filtered = command(args);
      const version = require('skills/package.json').version;
      if (version !== '1.10.1') throw new Error('Expected skills 1.10.1. Reinstall the updater.');
      const child = spawnSync(process.execPath, [require.resolve('skills/bin/cli.mjs'), ...filtered],
        { stdio: 'inherit' });
      if (child.error) throw child.error;
      process.exitCode = child.status ?? 1;
    } catch (error) {
      console.error(error.message);
      process.exitCode = 2;
    }
  }
}

module.exports = command;
