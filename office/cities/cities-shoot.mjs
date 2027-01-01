#!/usr/bin/env node
// Pictures of five made-up companies, each in a real American city, run through the office's own example data.
//   node cities/cities-shoot.mjs [--real] [--only <company id>]
// Writes docs/office-cities/*.png and index.md. The weather is a stand-in, and every caption says so; --real asks the
// weather service instead, for the present hour. Needs Playwright: OFFICE_PLAYWRIGHT names it, or plain "playwright".
// Another program can open one company with openOffice(browser, COMPANIES[i], { width }).
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { make, wake } from '../examples/company.mjs';
import { CITIES, conditionsFor, caption, writeSky } from './cities-weather.mjs';
import { serve, computerKey } from '../src/server.mjs';
import { reset } from '../src/towers.mjs';

export const DOCS = fileURLToPath(new URL('../../docs/office-cities/', import.meta.url));

// when: the hour in that city, written with its winter distance from UTC, so it is the same hour on every computer.
// floor: a company of this size is given one great floor, where its crews and their leads sit (from 97 it is a skyscraper).
// names are short, so that the city is not cut off in the page's own top bar
export const COMPANIES = [
  { id: 'plumber', size: 4, kind: 'plumber', seed: 1, city: 'chicago', name: 'Simulated: Pipeworks, Chicago', weather: 'snow', when: '2026-12-24T19:00:00-06:00' },
  { id: 'shop', size: 12, kind: 'software', seed: 202, city: 'san-francisco', name: 'Simulated: Shop, San Francisco', weather: 'fog', when: '2026-12-24T09:30:00-08:00' },
  { id: 'agency', size: 30, kind: 'software', seed: 53, city: 'seattle', name: 'Simulated: Kite Co, Seattle', weather: 'rain', when: '2026-12-24T13:00:00-08:00' },
  { id: 'builder', size: 60, kind: 'plumber', seed: 4, city: 'miami', name: 'Simulated: Finch Build, Miami', weather: 'sun', when: '2026-12-24T10:00:00-05:00', floor: 'Site crews' },
  { id: 'company', size: 120, kind: 'shipping', seed: 5, city: 'new-york', name: 'Simulated: Tide Co, New York', weather: 'sunset', when: '2026-12-24T16:30:00-05:00', floor: 'Operations' },
];
const cityOf = (c) => CITIES.find((x) => x.id === c.city);
export const pictures = () => COMPANIES.flatMap((company) => [1440, ...([4, 120].includes(company.size) ? [390] : [])].map((width) => ({ company, width, file: `${company.id}-${company.size}-${company.city}-${width}.png` })));

// The company's files in a new folder, under its own name, with everyone seated and its sessions awake.
export function build(company, { out = fs.mkdtempSync(path.join(os.tmpdir(), 'city-office-')), pid = process.pid } = {}) {
  const made = make({ agents: company.size, kind: company.kind, seed: company.seed, out });
  const file = path.join(made.project, '.office/business.json'), biz = JSON.parse(fs.readFileSync(file, 'utf8'));
  biz.name = company.name;
  if (company.floor) {
    for (const a of Object.keys(biz.agents)) if (/^(builder|lead)-/.test(a)) biz.agents[a] = company.floor;
    const used = new Set(Object.values(biz.agents));
    biz.rooms = [{ name: company.floor }, ...biz.rooms.filter((r) => used.has(r.name))];
  }
  fs.writeFileSync(file, JSON.stringify(biz, null, 1) + '\n');
  fs.writeFileSync(path.join(made.project, '.office/settings.json'), JSON.stringify({ seatAll: true }));
  wake(made, { pid });
  return made;
}

const noAsk = async () => { throw new Error('the weather service was not asked for these pictures'); };
const conditions = (company, real) => conditionsFor(cityOf(company), { cacheDir: fs.mkdtempSync(path.join(os.tmpdir(), 'city-weather-')), ...(real ? {} : { now: company.when, get: noAsk, standIn: company.weather }) });
const sentence = (company, result) => `${company.name}: ${company.size} agents. ${caption(result, company.weather)}`;
export const captionFor = async (company, { real = false } = {}) => sentence(company, await conditions(company, real));

// Starts the office of one company and opens it, with the browser and the office both at the hour of the weather.
// more: given to newContext (recordVideo, deviceScaleFactor, reducedMotion). Call close() when done.
export async function openOffice(browser, company, { width = 1440, height = width < 600 ? 844 : 900, real = false, more = {} } = {}) {
  const made = build(company), result = await conditions(company, real), how = await writeSky(made.project, result);
  reset();
  const srv = await serve({ project: made.project, home: made.home, port: 0, sky: { ...how.sky, now: () => how.clockMs } });
  const shut = () => { srv.close(); srv.closeAllConnections(); };
  const context = await browser.newContext({ viewport: { width, height }, hasTouch: width < 600, timezoneId: how.timeZone, ...more }).catch((e) => { shut(); throw e; });
  const close = async () => { await context.close(); shut(); };
  try {
    const page = await context.newPage(), errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.setDefaultTimeout(20000);
    // a headless browser says notices are blocked; a new visitor has not been asked yet
    await page.addInitScript(() => { if (window.Notification) Object.defineProperty(Notification, 'permission', { get: () => 'default' }); });
    await page.clock.setFixedTime(how.clockMs);
    await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${computerKey(made.project)}`);
    await page.waitForSelector(company.floor ? '#scene .tower' : '#scene .plate', { state: 'attached' });
    await page.waitForSelector('#lifesky[data-wx]:not([data-wx="plain"])', { state: 'attached' });
    await page.waitForTimeout(4000); // figures and falling weather settle
    return { page, context, errors, made, result, caption: sentence(company, result), close };
  } catch (e) { await close(); throw e; }
}

// Text lines cut through at the bottom: of the right panel on a computer, and on a phone by the bottom bar or the screen.
export const sliced = (page) => page.evaluate(() => {
  const slab = document.querySelector('#slab'), phone = innerWidth < 600, bar = document.querySelector('nav.tabs');
  const edges = phone ? [bar.getBoundingClientRect().top, bar.getBoundingClientRect().bottom, innerHeight] : [0, 6].map((up) => Math.min(slab.getBoundingClientRect().bottom, innerHeight) - up);
  const out = [], walk = document.createTreeWalker(phone ? document.body : slab, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    const e = n.parentElement;
    if (!n.data.trim() || e.closest('nav.tabs, header, svg, script, style, #tags') || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    const range = document.createRange(); range.selectNodeContents(n);
    for (const r of range.getClientRects()) if (r.width > 1 && edges.some((y) => r.top < y - 0.5 && r.bottom > y + 0.5)) out.push(n.data.trim());
  }
  return out;
});

// Bubbles about one agent that lie over a room's label or over a person.
export const covered = (page) => page.evaluate(() => {
  const boxes = (sel) => [...document.querySelectorAll(sel)].map((e) => [e, e.getBoundingClientRect()]).filter(([e, r]) => r.width && e.checkVisibility({ opacityProperty: true, visibilityProperty: true }));
  const under = [...boxes('#tags .tag.rt, #tags .tag.at'), ...boxes('#scene .agent')], own = (b, e) => !!e.dataset.card && b.textContent.startsWith(e.dataset.card.slice(2).split('#')[0] + ':');
  return boxes('#tags .tag.sg').flatMap(([b, r]) => under.filter(([e, o]) => !own(b, e) && r.left < o.right - 2 && r.right > o.left + 2 && r.top < o.bottom - 2 && r.bottom > o.top + 2).map(([e]) => `${b.textContent} over ${e.textContent.trim() || e.dataset.card || 'a person'}`));
});

// The height nearest to the usual one at which no line of text is cut through and no bubble is in the way.
async function fit(page, width) {
  const usual = width < 600 ? 844 : 900;
  // a loaded computer may not have drawn the new height when it is looked at: search again, waiting longer
  for (const wait of [150, 600]) for (let step = 0; step <= 200; step++) for (const height of step ? [usual + step, usual - step] : [usual]) {
    if (height < usual - 80) continue;
    await page.setViewportSize({ width, height });
    await page.waitForTimeout(wait);
    if (!(await sliced(page)).length && !(await covered(page)).length) return height;
  }
  throw new Error(`no height near ${usual} leaves every line whole and every label and person in sight`);
}

// The office of one picture, opened anew at the height that was found, so that its sky is drawn for that height.
export async function openPicture(browser, { company, width }, { real = false, more = {} } = {}) {
  const first = await openOffice(browser, company, { width, real });
  let height;
  try { height = await fit(first.page, width); } finally { await first.close(); }
  return openOffice(browser, company, { width, height, real, more });
}

export function indexText(captions) {
  return `# Offices in six cities

Pictures of the office with five made-up companies. Every company, person and job is simulated; only the cities are real.
Each caption says whether its weather is a stand-in.
They are drawn again with \`node office/cities/cities-shoot.mjs\`.
` + pictures().map((p) => `
## ${p.company.name}, ${p.width < 600 ? 'on a phone' : 'on a computer'}

![${p.company.name}, ${p.company.size} agents, ${p.width} wide](${p.file})

${captions[p.company.id]}
`).join('');
}

async function main(argv) {
  const real = argv.includes('--real'), only = argv.includes('--only') ? argv[argv.indexOf('--only') + 1] : '';
  const { chromium } = process.env.OFFICE_PLAYWRIGHT ? (await import(process.env.OFFICE_PLAYWRIGHT)).default : createRequire(import.meta.url)('playwright');
  const browser = await chromium.launch();
  fs.mkdirSync(DOCS, { recursive: true });
  const captions = {};
  try {
    for (const c of COMPANIES) captions[c.id] = await captionFor(c, { real });
    for (const p of pictures()) {
      if (only && p.company.id !== only) continue;
      // twice as sharp where the file stays small
      for (const deviceScaleFactor of [2, 1]) {
        const office = await openPicture(browser, p, { real, more: { deviceScaleFactor } });
        try {
          const png = await office.page.screenshot();
          if (png.length > 1e6 && deviceScaleFactor > 1) continue;
          const faults = [...await sliced(office.page), ...await covered(office.page)];
          if (faults.length) console.log(`${p.file} FAULTS: ${faults.join('; ')}`);
          fs.writeFileSync(path.join(DOCS, p.file), png);
          captions[p.company.id] = office.caption;
          console.log(`${p.file} ${Math.round(png.length / 1024)} kB, x${deviceScaleFactor}, ${office.page.viewportSize().height} high${office.errors.length ? ' page errors: ' + office.errors.join('; ') : ''}`);
          break;
        } finally { await office.close(); }
      }
    }
    fs.writeFileSync(path.join(DOCS, 'index.md'), indexText(captions));
  } finally { await browser.close(); }
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) await main(process.argv.slice(2));
