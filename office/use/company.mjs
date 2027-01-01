// The made-up company the owner's walk uses: 26 people, one building, somebody stuck and something waiting for the owner.
// One company, opened anew by every part of the walk, so the parts can run side by side.
import { openOffice } from '../cities/cities-shoot.mjs';
export const COMPANY = { id: 'owner', size: 26, kind: 'software', seed: 7, city: 'chicago', name: 'Simulated: Owner Co, Chicago', weather: 'sun', when: '2026-12-24T13:00:00-06:00' };
export const lib = process.env.OFFICE_PLAYWRIGHT || 'playwright';
export async function browser() { const pw = await import(lib); return (pw.default || pw).chromium.launch(); }
// over: what of COMPANY this opening changes (weather, when). more: for the browser's context (recordVideo).
export const open = (chrome, { width = 1440, more = {}, ...over } = {}) => openOffice(chrome, { ...COMPANY, ...over }, { width, more });
export const OUT = process.env.OWNER_OUT || '/tmp/owner-walk';
// a part says each thing it found wrong once; the program fails if anything was said
const said = new Set();
export function wrong(what, picture = '') { if (said.has(what)) return; said.add(what); console.log(`WRONG: ${what}${picture ? ` [${picture}]` : ''}`); process.exitCode = 1; }
