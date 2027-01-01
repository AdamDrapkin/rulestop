// What the file system says of records that no longer change, asked again only when their folder changed or a minute
// later: a long history is not looked at every second. A record written in the last day is asked every time.
import fs from 'node:fs';
const AGAIN = 60e3, DAY = 24 * 3600e3; // assumed
const texts = new Map();
const stat = (f) => { try { return fs.statSync(f); } catch { return null; } };
// -> (file, changedAt?) -> its stat, or null, for the files of one folder. An agent's note is as old as its record.
// `folders` holds what was seen, and belongs to one open office: a new one looks at everything.
export function stamps(dir, now, folders = new Map()) {
  const mark = stat(dir)?.mtimeMs;
  let c = folders.get(dir);
  if (!c || c.mark !== mark || now - c.at >= AGAIN || now < c.at) folders.set(dir, (c = { mark, at: now, files: new Map() }));
  return (file, changedAt) => {
    const was = c.files.get(file);
    if (was && now - (changedAt ?? was.mtimeMs) > DAY) return was;
    const s = stat(file);
    if (s) c.files.set(file, s);
    return s;
  };
}
// a small JSON file, parsed again only when its stat says it changed. One that cannot be parsed just now, as when it is
// half-written, keeps what was last read of it.
export function jsonAt(file, s, parse) {
  const key = `${s?.size}:${s?.mtimeMs}`, was = texts.get(file);
  if (s && was?.key === key) return was.got;
  const got = parse(file);
  if (got === null && s && was) return was.got;
  if (s && got !== null) texts.set(file, { key, got });
  return got;
}
