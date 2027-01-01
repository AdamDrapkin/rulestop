// A file address is not a path: on Windows its .pathname is /D:/..., and a space or a non-English letter stays as %20 and the like.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('..', import.meta.url));

test('no file under office/ turns a file address into a path by .pathname', () => {
  const bad = [];
  for (const e of fs.readdirSync(ROOT, { recursive: true, withFileTypes: true })) {
    const file = path.join(e.parentPath, e.name);
    if (!e.isFile() || !/\.[cm]?js$/.test(e.name) || file.includes('node_modules')) continue;
    const text = fs.readFileSync(file, 'utf8');
    // taken at once, or through a name the address was given
    const names = [...text.matchAll(/(\w+)\s*=\s*new URL\([^;\n]*?import\.meta\.url\)/g)].map((m) => m[1]);
    if (/import\.meta\.url\)\)?\.pathname/.test(text) || names.some((n) => new RegExp(`\\b${n}\\.pathname\\b|new URL\\([^;\\n]*,\\s*${n}\\)\\.pathname`).test(text))) bad.push(path.relative(ROOT, file));
  }
  assert.deepEqual(bad.sort(), []);
});
