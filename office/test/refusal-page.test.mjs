// A refusal a person meets in the browser is a page: why, and a link that works. A script's refusal stays a plain line.
import test from 'node:test'; import assert from 'node:assert/strict'; import http from 'node:http';
import { serve, keyOf } from '../src/server.mjs';
import { change } from '../src/store.mjs';
import { sayYes } from '../src/yes.mjs';
import { makeProject, mainLog, session } from './make.mjs';

const ask = (port, url, headers = {}) => new Promise((ok, no) => {
  const r = http.request({ host: '127.0.0.1', port, path: url, headers, agent: false }, (res) => { let text = ''; res.on('data', (d) => { text += d; }); res.on('end', () => ok({ code: res.statusCode, text, headers: res.headers })); });
  r.on('error', no); r.end();
});
const browser = { accept: 'text/html,application/xhtml+xml,*/*;q=0.8' };
async function office(t, welcome) {
  const p = makeProject(1); session(p); mainLog(p);
  const srv = await serve({ project: p.project, home: p.home, port: 0, welcome }), port = srv.address().port;
  t.after(() => { srv.close(); srv.closeAllConnections(); });
  return { p, port, key: keyOf(p.project) };
}
test('each refusal of a page is a page that says why, with a link, and keeps its code', async (t) => {
  const o = await office(t, true);
  const cases = [['/?k=wrong', {}, 403, /key is not the one/, '/'], ['/town', {}, 403, /address shown where it was started/, '/'],
    ['/talk/wait', { 'sec-fetch-site': 'none' }, 403, /Not from here/, '/'], ['/', { host: 'evil.example' }, 403, /this computer only/, `http://127.0.0.1:${o.port}/`]];
  for (const [url, extra, code, why, link] of cases) {
    const r = await ask(o.port, url, { ...browser, ...extra });
    assert.equal(r.code, code, url); assert.match(r.headers['content-type'], /^text\/html/, url);
    assert.match(r.text, why, url); assert.ok(r.text.includes(`<a href="${link}">`), url);
    assert.ok(!r.text.includes(o.key) && !r.text.includes('evil'), 'nothing secret and nothing of the request');
    const plain = await ask(o.port, url, extra);
    assert.equal(plain.code, code); assert.match(plain.headers['content-type'], /^text\/plain/);
  }
});
const lib = process.env.OFFICE_PLAYWRIGHT;
test('in a browser: the link on a refusal opens the office again', { skip: !lib, timeout: 60e3 }, async (t) => {
  const pw = (await import(lib)).default, chrome = await pw.chromium.launch(), o = await office(t, false);
  t.after(() => chrome.close());
  const page = await chrome.newPage(); page.setDefaultTimeout(8000);
  const own = `http://127.0.0.1:${o.port}`;
  await page.goto(`${own}/#k=${o.key}`);
  await page.goto(`${own}/?k=wrong`);
  const [state] = await Promise.all([page.waitForResponse((r) => r.url() === `${own}/state.json`), page.click('a')]);
  assert.equal(state.status(), 200);
});
// What Tailscale adds to a request from another device (see phone.test.mjs); made up here.
const NAME = 'my-computer.tail1234.ts.net';
const through = (name = NAME, proto = 'https') => ({ host: name, 'x-forwarded-host': name, 'x-forwarded-proto': proto, 'x-forwarded-for': '100.64.0.2' });
test('a refusal on another device never links to the computer\'s own address or back to itself', async (t) => {
  const o = await office(t, true), funnel = { 'tailscale-funnel-request': '?1' };
  const noLink = async (headers, why) => {
    const r = await ask(o.port, '/', { ...browser, ...headers });
    assert.equal(r.code, 403); assert.match(r.text, why);
    assert.ok(!/<a |href=|127\.0\.0\.1|localhost|The link/.test(r.text), r.text);
    assert.match(r.text, /computer that runs the office/);
  };
  await noLink(through(), /not turned on/);
  await noLink({ ...through(), ...funnel }, /public internet/);
  change(o.p.project, { phone: NAME }); sayYes(o.p.project);
  await noLink({ ...through(), ...funnel }, /public internet/);
  await noLink(through(NAME, 'http'), /https/);
  // under the saved name over https, the link is there and opens the office
  const r = await ask(o.port, '/?k=wrong', { ...browser, ...through() });
  assert.ok(r.text.includes('<a href="/">'));
  assert.equal((await ask(o.port, '/', { ...browser, ...through() })).code < 400, true);
});
test('a phone name that is not the saved one is said so, without the saved one, with where to look on the computer', async (t) => {
  const o = await office(t, false);
  change(o.p.project, { phone: NAME });
  for (const headers of [through('other.tail1234.ts.net'), { ...through('other.tail1234.ts.net'), accept: browser.accept }]) {
    const r = await ask(o.port, '/', headers);
    assert.equal(r.code, 403);
    assert.match(r.text, /not the one saved/); assert.match(r.text, /computer that runs the office/);
    assert.match(r.text, /tailscale serve status/); assert.match(r.text, /\.office\/settings\.json/);
    assert.ok(!r.text.includes(NAME) && !r.text.includes('my-computer') && !r.text.includes(o.p.project) && !r.text.includes('<a '), r.text);
  }
});
