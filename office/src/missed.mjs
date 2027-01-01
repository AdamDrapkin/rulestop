// What could not be read. A look counts before and after: nothing that was not read is ever said as "nothing", "none" or "0".
// A file or a folder that is simply not there is nothing to read, and is not counted
let n = 0;
export const miss = (e) => { if (e?.code !== 'ENOENT' && e?.code !== 'ENOTDIR') n++; };
export const missed = () => n;
// The one rule for anything remembered between two looks: nothing is kept of a read that failed, so it is read again,
// and counted again, until it can be read. -> [what was got, whether all of it was read]
export function whole(read) { const b = n, got = read(); return [got, n === b]; }
export const CANT = 'Can\u2019t tell: not everything could be read just now.';
