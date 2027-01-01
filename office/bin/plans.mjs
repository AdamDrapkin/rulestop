#!/usr/bin/env node
// The floor plans, one office at a time: a page on this computer with a control for how many offices, how many are
// raised and how many work in one of them. Every office here is made up. Nothing is read or written.
//   node office/bin/plans.mjs [port]
import fs from 'node:fs'; import http from 'node:http';
import { fileURLToPath } from 'node:url';

const PAGE = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Floor plans (made-up offices)</title>
<style>*{box-sizing:border-box}body{margin:0;font:14px/1.4 system-ui,sans-serif;background:#2b2e52;color:#fff;height:100vh;display:flex;flex-direction:column}
header{padding:8px 12px;display:flex;flex-wrap:wrap;gap:6px 16px;align-items:center}label{display:flex;gap:6px;align-items:center;min-height:32px}
input[type=range]{width:min(360px,56vw)}output{min-width:3ch;font-variant-numeric:tabular-nums;font-weight:700}
select,button{font:inherit;min-height:32px;border-radius:8px;border:0;padding:4px 10px}button{background:#454a7c;color:#fff;cursor:pointer}button[aria-pressed=true]{background:#F6BD4B;color:#1E1B16}
nav{display:flex;gap:6px;overflow-x:auto;padding:0 12px 6px;flex:none}nav:empty{display:none}nav button{flex:none}
#said{margin:0;padding:0 12px 6px;font-size:12px;opacity:.85;font-variant-numeric:tabular-nums}
main{position:relative;flex:1;min-height:0;overflow:hidden}main svg{width:100%;height:100%;display:block}
.name{position:absolute;transform:translate(-50%,-50%);white-space:nowrap;text-align:center;font-size:11px;font-weight:600;line-height:13px;padding:1px 4px;border-radius:6px;background:rgba(20,22,48,.82);pointer-events:none}
.name small{font-size:11px;font-weight:400;opacity:.8}</style><style id="floorcss"></style></head><body>
<header><label>Offices <input id="n" type="range" min="1" max="500" value="9"><output id="shown">9</output></label>
<button id="less" type="button">One fewer</button><button id="more" type="button">One more</button>
<label>Raised <select id="raised"><option>0</option><option selected>1</option><option>2</option><option>4</option></select></label>
<label>In one office <select id="people"><option selected>1</option><option>12</option><option>40</option><option value="1000">No limit</option></select></label></header>
<nav id="floors" aria-label="Floors"></nav><nav id="parts" aria-label="Part of the floor"></nav>
<p id="said"></p><main id="stage"></main>
<script type="module">
import { layout } from '/src/layout.mjs';
import { ROOMS } from '/src/rooms.mjs';
import { drawFloor } from '/src/towers.mjs';
const $ = (id) => document.getElementById(id), IDS = Object.keys(ROOMS), OTHER = IDS.filter((k) => k !== 'lead' && k !== 'audit');
// real kinds of work for the made-up offices past the standard ones; only past the last of them does a number appear
const MORE = ['Sales', 'Support', 'Marketing', 'Hiring', 'Training', 'Purchasing', 'Shipping', 'Stock', 'Scheduling', 'Dispatch',
  'Estimating', 'Invoicing', 'Payroll', 'Taxes', 'Contracts', 'Legal', 'Privacy', 'Security', 'Quality', 'Safety',
  'Permits', 'Insurance', 'Claims', 'Returns', 'Warranty', 'Repairs', 'Maintenance', 'Installation', 'Field work', 'Fleet',
  'Facilities', 'Front desk', 'Phones', 'Bookings', 'Reminders', 'Follow-ups', 'Reviews', 'Social media', 'Newsletter', 'Advertising',
  'Events', 'Partners', 'Press', 'Photography', 'Video', 'Translation', 'Proofreading', 'Records', 'Filing', 'Data entry',
  'Reporting', 'Analytics', 'Forecasting', 'Pricing', 'Collections', 'Grants', 'Onboarding', 'Benefits', 'Recruiting', 'Accessibility',
  'Releases', 'Testing', 'Help articles', 'Web site', 'Backups', 'Networks'];
const RAISED = [8, 6, 4, 2]; // which of the made-up kinds are upstairs; fixed, so adding an office moves none
const named = (k) => MORE[k % MORE.length] + (k < MORE.length ? '' : ' ' + (Math.floor(k / MORE.length) + 1));
function kinds(n, raised, people) {
  const up = RAISED.slice(0, raised);
  return Array.from({ length: n }, (_, i) => {
    const id = IDS[i] || 'r' + (i + 1), kind = up.includes(i) ? 'audit' : ROOMS[id] && id !== 'audit' ? id : OTHER[i % OTHER.length];
    return { id, kind, name: ROOMS[id] ? ROOMS[id].name : named(i - IDS.length), color: ROOMS[kind].color, people: i === 1 ? people : 1, raised: up.includes(i), home: ROOMS[id]?.home };
  });
}
let floor = 0, part = null;
function draw() {
  const n = +$('n').value, raised = +$('raised').value, people = +$('people').value;
  $('shown').textContent = n;
  const t0 = performance.now(), plan = layout(kinds(n, raised, people)), t1 = performance.now();
  floor = Math.min(floor, plan.floors.length - 1);
  const here = plan.floors[floor];
  const rooms = here.offices.map((o) => ({ ...o, members: Array.from({ length: o.people }, (_, j) => ({ key: o.id + '-' + j, who: o.name + ' ' + (j + 1), says: 'Working', state: j % 3 ? 'idle' : 'working', tag: '' })) }));
  const made = drawFloor({ rooms, paths: here.paths });
  $('floorcss').textContent = made.css;
  $('stage').innerHTML = made.svg;
  const svg = $('stage').firstElementChild;
  const parts = [...new Set(here.offices.map((o) => o.section))];
  // a phone opens a floor of more than 16 offices on its centre: the desk and the offices right round it
  const narrow = innerWidth < 600, big = here.offices.length > 16;
  if (part === null || (part !== 'all' && !parts.includes(part))) part = narrow && big ? 'centre' : 'all';
  const close = narrow && big && part === 'centre';
  const inPart = (o) => part === 'all' || (close ? Math.abs(o.gx) <= 1 && Math.abs(o.gy) <= 1 || o.raised && o.gx === o.gy && o.gx < 0 : o.section === part);
  const button = (label, on, act) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = label; b.setAttribute('aria-pressed', on); b.onclick = () => { act(); draw(); }; return b; };
  $('floors').replaceChildren(...(plan.floors.length > 1 ? plan.floors.map((f, i) => button('Floor ' + (i + 1) + ': ' + f.offices.length + ' offices', i === floor, () => { floor = i; })) : []));
  $('parts').replaceChildren(...(parts.length > 1 || (narrow && big) ? (narrow ? [...parts, 'all'] : ['all', ...parts]).map((p) => button(p === 'all' ? 'Whole floor' : p[0].toUpperCase() + p.slice(1), p === part, () => { part = p; })) : []));
  if (part !== 'all') {
    const seen = here.offices.filter(inPart).map((o) => { const e = svg.querySelector('[data-plate="' + o.id + '"], [data-tower="' + o.id + '"]'), b = e.getBBox(), dy = +(/translate\\(0,(-?[\\d.]+)\\)/.exec(e.getAttribute('transform')) || [0, 0])[1]; return [b.x, b.y + dy, b.x + b.width, b.y + b.height + dy]; });
    const x = Math.min(...seen.map((b) => b[0])), y = Math.min(...seen.map((b) => b[1]));
    svg.setAttribute('viewBox', [x - 30, y - 30, Math.max(...seen.map((b) => b[2])) - x + 60, Math.max(...seen.map((b) => b[3])) - y + 60].join(' '));
  }
  // the names, at one size in screen points; one that would lie over another is left to the list and the part views
  const holder = document.createElement('div'); holder.innerHTML = made.tags;
  const to = svg.getScreenCTM(), box = $('stage').getBoundingClientRect(), placed = [];
  let shown = 0, asked = 0;
  for (const tag of holder.querySelectorAll('.rt')) {
    const o = here.offices.find((r) => r.id === tag.dataset.room);
    if (!close && !inPart(o)) continue;
    if (close) {
      // on the close view every office that is wholly on the screen is named, and none that is cut
      const r = svg.querySelector('[data-plate="' + o.id + '"] .selring, [data-tower="' + o.id + '"]').getBoundingClientRect();
      if (r.left < box.left - 1 || r.right > box.right + 1 || r.top < box.top - 1 || r.bottom > box.bottom + 1) continue;
    }
    asked++;
    const at = new DOMPoint(+tag.dataset.x, +tag.dataset.y + 30).matrixTransform(to), el = document.createElement('span');
    el.className = 'name'; el.append(o.name); if (o.people > 1) { const s = document.createElement('small'); s.textContent = ' ' + o.people; el.append(s); }
    el.style.left = (at.x - box.left) + 'px'; el.style.top = (at.y - box.top) + 'px';
    $('stage').append(el);
    const r = el.getBoundingClientRect();
    if (r.left < box.left - 1 || r.right > box.right + 1 || placed.some((p) => r.left < p.right && r.right > p.left && r.top < p.bottom && r.bottom > p.top)) el.remove(); else { placed.push(r); shown++; }
  }
  void svg.getBoundingClientRect();
  requestAnimationFrame(() => requestAnimationFrame(() => {
    const t2 = performance.now();
    document.body.dataset.done = JSON.stringify({ n, raised, people, plan: plan.plan, floors: plan.floors.length, asked, shown, layoutMs: +(t1 - t0).toFixed(1), drawMs: Math.round(t2 - t1) });
    $('said').textContent = 'Made-up offices. ' + n + ' offices, plan: ' + plan.plan + '. Laid out in ' + (t1 - t0).toFixed(1) + ' ms, drawn in ' + Math.round(t2 - t1) + ' ms.' + (shown < asked ? ' ' + (asked - shown) + ' names are hidden here; open a part of the floor to read them.' : '');
  }));
}
const set = (n) => { $('n').value = n; draw(); };
for (const id of ['n', 'raised', 'people']) $(id).addEventListener('input', () => { delete document.body.dataset.done; draw(); });
$('less').onclick = () => set(+$('n').value - 1); $('more').onclick = () => set(+$('n').value + 1);
addEventListener('resize', draw);
const q = new URLSearchParams(location.search);
for (const id of ['n', 'raised', 'people']) if (q.has(id)) $(id).value = q.get(id);
if (q.has('floor')) floor = +q.get('floor'); if (q.has('part')) part = q.get('part');
draw();
</script></body></html>`;

// only the page and the office's own drawing files are given out
const FILES = /^\/src\/[a-z-]+\.mjs$/;
export function serve(port = 0) {
  const server = http.createServer((req, res) => {
    const url = req.url.split('?')[0];
    if (url === '/') { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); return res.end(PAGE); }
    let body = null;
    if (FILES.test(url)) try { body = fs.readFileSync(new URL('..' + url, import.meta.url)); } catch {}
    res.writeHead(body ? 200 : 404, { 'content-type': 'text/javascript; charset=utf-8' }); res.end(body || '');
  });
  return new Promise((done) => server.listen(port, '127.0.0.1', () => done(server)));
}
if (process.argv[1] && fs.realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const server = await serve(Number(process.argv[2]) || 0);
  console.log(`Floor plans, made-up offices: http://127.0.0.1:${server.address().port}/  (Ctrl+C ends it)`);
}
