// The walk: nobody goes through a wall or a desk or over the sky, nobody appears or vanishes mid-way. Every way from a
// desk is tried on the drawn floor's map, then a real walk is watched frame by frame and filmed into OUT.
import fs from 'node:fs'; import path from 'node:path';
import { browser, open, wrong, OUT } from './company.mjs';

fs.mkdirSync(OUT, { recursive: true });
const chrome = await browser();
const o = await open(chrome, { more: { recordVideo: { dir: OUT, size: { width: 1440, height: 900 } } } });
const { page, errors, made } = o, video = page.video();
const picture = async (name) => { const file = path.join(OUT, `walk-${name}.png`); await page.screenshot({ path: file }); return file; };

try {
  // in the page: is a point of the ground or of a raised office inside something solid, or off every floor
  await page.evaluate(() => {
    const inside = (r, x, y, by) => x > r[0] - by && x < r[2] + by && y > r[1] - by && y < r[3] + by;
    globalThis.fault = (map, lv, x, y) => {
      const part = lv ? map.u[lv - 1] : map.g;
      if (part.b.some((r) => inside(r, x, y, -0.02))) return 'through a wall or a desk';
      if (!part.f.some((r) => inside(r, x, y, 0.13)) && !(part.h && Math.hypot(x, y) <= part.h + 0.13)) return 'off the floor';
      return '';
    };
  });
  const ways = await page.evaluate(() => {
    const map = JSON.parse(document.querySelector('#walkers').getAttribute('data-map')), bad = [], seats = Object.entries(map.s);
    let tried = 0;
    for (const [who, a] of seats) for (const [to, b] of [['the main desk', map.s[':main']], ['the front desk', map.front]]) {
      if (who === ':main' && to === 'the main desk') continue;
      tried++;
      const p = OfficeWalk.route(map, a, b);
      if (!p || p.length < 2) { bad.push(`${who} has no way to ${to}`); continue; }
      for (let i = 1; i < p.length; i++) {
        const [u, v] = [p[i - 1], p[i]];
        if (u[3] !== v[3] || u[3] < 0) continue; // a stair is its own line
        for (let n = Math.ceil(Math.hypot(v[0] - u[0], v[1] - u[1]) / 0.05), k = 0; k <= n; k++) {
          const x = u[0] + (v[0] - u[0]) * k / n, y = u[1] + (v[1] - u[1]) * k / n, f = fault(map, u[3], x, y);
          if (f) { bad.push(`the way of ${who} to ${to} goes ${f} at ${x.toFixed(2)},${y.toFixed(2)}`); i = p.length; break; }
        }
      }
    }
    return { tried, bad };
  });
  if (ways.bad.length) wrong(`${ways.bad.length} of ${ways.tried} ways are wrong: ${ways.bad.slice(0, 3).join('; ')}`, await picture('ways'));

  // a watcher that looks at every walker in every frame
  await page.evaluate(() => {
    const log = globalThis.walks = [], live = new Map();
    // so that what is drawn under a foot is found, also where it takes no pointer
    const all = document.createElement('style'); all.textContent = '#scene #world *{pointer-events:visiblePainted!important}'; document.head.append(all);
    let frame = 0, before = performance.now();
    const look = (now) => {
      const dt = (now - before) / 1000; before = now; frame++;
      const map = JSON.parse(document.querySelector('#walkers')?.getAttribute('data-map') || 'null');
      for (const el of document.querySelectorAll('#scene .walker')) {
        const at = el.getAttribute('transform')?.match(/-?[\d.]+/g)?.map(Number); if (!at || !map) continue;
        let w = live.get(el);
        if (!w) { live.set(el, w = { id: log.length, start: null, last: null, far: 0, frames: 0, away: 0, bad: {} }); log.push(w); }
        const plate = el.closest('.plate')?.getAttribute('data-plate'), room = plate && map.r.find((r) => r[0] === plate);
        const xy = [(at[0] / 30 + at[1] / 15) / 2, (at[1] / 15 - at[0] / 30) / 2], lv = room ? room[4] : 0;
        let f = fault(map, lv, ...xy);
        // on a stair the drawing is higher than the ground: look for the flight under the feet
        if (f && !room && map.u.some((u) => u.st.some((s) => s.line.some((p) => Math.hypot(at[0] - (p[0] - p[1]) * 30, at[1] - ((p[0] + p[1]) * 15 - p[2])) < 30)))) f = '';
        const foot = new DOMPoint(0, 0).matrixTransform(el.getScreenCTM());
        const onScreen = foot.x > 0 && foot.y > 0 && foot.x < innerWidth && foot.y < innerHeight;
        const under = onScreen ? document.elementsFromPoint(foot.x, foot.y) : null;
        // nothing of the office under the feet (the panels over the picture do not count)
        // a foot on the very edge of a walkway is not in the sky: nothing may be drawn a few pixels around it either
        const drawn = (dx, dy) => document.elementsFromPoint(foot.x + dx, foot.y + dy).some((e) => e.closest('#world') && !e.closest('.walker'));
        if (under && under[0]?.closest('#floor') && ![[0, 0], [-4, 0], [4, 0], [0, -4], [0, 4]].some(([dx, dy]) => drawn(dx, dy))) f ||= 'over the sky';
        if (f) w.bad[f] ||= { x: +xy[0].toFixed(2), y: +xy[1].toFixed(2), room: plate || '', frame };
        if (w.last) {
          const step = Math.hypot(at[0] - w.last[0], at[1] - w.last[1]);
          // 1.5 tiles a second is at most 64 drawing units a second
          if (step > 100 * Math.max(dt, 1 / 60) + 12) w.bad['a jump'] ||= { units: Math.round(step), ms: Math.round(dt * 1000), frame };
          w.far = Math.max(w.far, Math.hypot(at[0] - w.start[0], at[1] - w.start[1]));
        } else w.start = at;
        w.last = at; w.frames++;
      }
      // a redraw takes a walker out for a moment; more than two frames without it is gone
      for (const [el, w] of live) if (el.isConnected) w.away = 0; else if (++w.away > 2) { w.done = true; w.home = Math.round(Math.hypot(w.last[0] - w.start[0], w.last[1] - w.start[1])); live.delete(el); }
      requestAnimationFrame(look);
    };
    requestAnimationFrame(look);
  });

  // four of those at work finish and walk to the main desk, and the main session has a question and walks to the front desk
  const working = made.company.jobs.filter((j) => j.end === 'working' && /^(builder|lead)-/.test(j.agent));
  const add = (job, message) => fs.appendFileSync(made.jobFile(job) + '.jsonl', JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), message }) + '\n');
  for (const job of working.slice(0, 4)) add(job, { role: 'assistant', stop_reason: 'end_turn', content: [] });
  fs.appendFileSync(path.join(made.records, 'simulated-today.jsonl'), JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), message: { role: 'assistant', stop_reason: 'tool_use', content: [{ type: 'tool_use', name: 'AskUserQuestion', input: { question: 'Simulated?' } }] } }) + '\n');
  const began = Date.now(), seen = () => page.evaluate(() => walks);
  await page.waitForSelector('#scene .walker', { state: 'attached', timeout: 10000 }).catch(() => {});
  if (!(await seen()).length) wrong('work was finished and nobody walked', await picture('nobody'));
  const shot = new Set();
  let all = [];
  // to the end of the walks, or as long as the film may run
  for (let n = 0; Date.now() - began < 60000; n++) {
    await page.waitForTimeout(500);
    all = await seen();
    for (const w of all) for (const k of Object.keys(w.bad)) if (!shot.has(k)) { shot.add(k); wrong(`a walker goes ${k === 'a jump' ? 'in a jump' : k}: ${JSON.stringify(w.bad[k])}`, await picture(k.replace(/\W+/g, '-'))); }
    if (n === 6) await picture('on-the-way');
    if (all.length && all.every((w) => w.done) && Date.now() - began > 8000) break;
  }
  for (const w of all) {
    if (w.done && w.home > 30) wrong(`a walker vanished ${w.home} drawing units from the desk it started at`, await picture('vanished'));
    if (w.done && w.far < 30) wrong('a walker went nowhere');
  }
  const unseen = await page.evaluate(() => [...document.querySelectorAll('#scene .agent[data-agent-id] .ppl')].filter((p) => p.style.display === 'none').length);
  const still = await page.locator('#scene .walker').count();
  if (!still && unseen) wrong(`nobody walks, yet ${unseen} are still missing from their desks`, await picture('missing'));
  console.log(`${ways.tried} ways tried; ${all.length} walks watched, ${all.filter((w) => w.done).length} ended, ${all.reduce((n, w) => n + w.frames, 0)} frames`);
  if (errors.length) wrong(`page error: ${errors.join('; ')}`, await picture('error'));
} finally {
  await o.close();
  if (video) { const film = path.join(OUT, 'walk.webm'); await video.saveAs(film); console.log(`film: ${film}`); await video.delete(); }
  await chrome.close();
}
