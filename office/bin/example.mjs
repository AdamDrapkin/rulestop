#!/usr/bin/env node
// node bin/example.mjs <project> <example> [--replace]   copies one of examples/ into <project>/.office/business.json
import fs from 'node:fs'; import path from 'node:path';
import { officeDir, write } from '../src/store.mjs';
const here = new URL('../examples/', import.meta.url);
const [project, name, flag] = process.argv.slice(2);
const all = fs.readdirSync(here).filter((f) => f.endsWith('.json')).map((f) => f.replace(/\.json$/, '')).sort();
const stop = (why) => { console.error('Not copied: ' + why); process.exit(1); };
if (!project || !all.includes(name)) stop(`use: node bin/example.mjs <project folder> ${all.join(' | ')} [--replace]`);
const root = path.resolve(project);
if (!fs.statSync(root, { throwIfNoEntry: false })?.isDirectory()) stop(`There is no folder at ${root}.`);
const to = path.join(officeDir(root), 'business.json'), text = fs.readFileSync(new URL(name + '.json', here), 'utf8');
if (flag === '--replace') write(to, text);
else try { fs.writeFileSync(to, text, { flag: 'wx' }); } catch (e) { stop(e.code === 'EEXIST' ? `${to} is already there. Add --replace to write over it.` : e.message); }
console.log(`Copied the ${name} example to ${to}.`);
