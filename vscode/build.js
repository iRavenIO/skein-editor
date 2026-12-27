// Puts extension.js and what it needs into dist/extension.js, and writes the licences of
// what went in. `node build.js`, after `npm ci --ignore-scripts`.
'use strict';

const fs = require('fs');
const path = require('path');
const esbuild = require('esbuild');

process.chdir(__dirname);

function licences(inputs) {
  const folders = new Set();
  for (const input of inputs) {
    const found = input.match(/^(.*node_modules\/(?:@[^/]+\/)?[^/]+)\//);
    if (found) folders.add(found[1]);
  }
  const texts = [...folders].sort().map((folder) => {
    const about = JSON.parse(fs.readFileSync(path.join(folder, 'package.json'), 'utf8'));
    const file = fs.readdirSync(folder).find((name) => /^licen[cs]e/i.test(name));
    if (!file) throw new Error(`no licence file in ${folder}`);
    const text = fs.readFileSync(path.join(folder, file), 'utf8').replace(/\r\n/g, '\n').trim();
    return `${about.name} ${about.version} (${about.license})\n\n${text}\n`;
  });
  const head = 'dist/extension.js holds code of these packages, under their licences.\n';
  return [head, ...texts].join(`\n${'-'.repeat(72)}\n\n`);
}

esbuild
  .build({
    entryPoints: ['extension.js'],
    bundle: true,
    platform: 'node',
    format: 'cjs',
    target: 'node18',
    external: ['vscode'],
    outfile: 'dist/extension.js',
    metafile: true,
    logLevel: 'warning',
  })
  .then((result) => {
    const inputs = Object.keys(result.metafile.inputs);
    fs.writeFileSync('THIRD_PARTY_LICENSES.txt', licences(inputs));
  })
  .catch((error) => {
    console.error(error);
    process.exit(1);
  });
