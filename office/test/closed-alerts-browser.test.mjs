// The two presses, in a real browser: on at the computer, allowed on the phone, taken off with one press. The browser's own
// push service is a stand-in: nothing leaves this computer.
import test from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { serve, keyOf, computerKey } from '../src/server.mjs';

const lib = process.env.OFFICE_PLAYWRIGHT, skip = { skip: !lib, timeout: 90e3 };
const PHONE_KEY = 'BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4';
const UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';
// what a phone's browser gives: permission, a worker and an address
const STAND_IN = `(() => { let sub = null; const reg = { active: {}, pushManager: { getSubscription: async () => sub, subscribe: async () => (sub = { endpoint: 'https://web.push.apple.com/made-up', unsubscribe: async () => { sub = null; }, toJSON: () => ({ endpoint: 'https://web.push.apple.com/made-up', keys: { p256dh: '${PHONE_KEY}', auth: 'BTBZMqHH6r4Tts7J_aSIgg' } }) }) } };
  Object.defineProperty(navigator, 'serviceWorker', { value: { register: async () => reg, getRegistration: async () => reg, ready: Promise.resolve(reg), addEventListener() {} } });
  window.PushManager = class {}; window.Notification = class { static permission = 'default'; static async requestPermission() { return 'granted'; } }; })()`;

test('alerts while the page is closed: on at the computer, allowed on the phone, one press takes it off', skip, async (t) => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'closed-b-')), project = path.join(root, 'small-business'), home = path.join(root, 'home'), shots = process.env.SHOTS || '';
  fs.mkdirSync(project); fs.mkdirSync(home);
  const was = process.env.HOME; process.env.HOME = home;
  const srv = await serve({ project, home, port: 0, push: { every: 0 } });
  // closed first whatever comes after: a browser that does not start must not leave the office listening, or this file never ends
  t.after(() => { srv.close(); srv.closeAllConnections(); process.env.HOME = was; fs.rmSync(root, { recursive: true, force: true }); });
  const browser = await (await import(lib)).default.chromium.launch();
  t.after(() => browser.close());
  const open = async (key, options, name) => {
    const page = await (await browser.newContext(options)).newPage(), errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    if (name === 'phone') await page.addInitScript(STAND_IN);
    await page.goto(`http://127.0.0.1:${srv.address().port}/#k=${key}`);
    await page.locator('#bell:visible, #bell2:visible').first().click();
    const part = page.locator('#closed');
    await part.waitFor();
    const shot = async (what) => { if (shots) { await part.scrollIntoViewIfNeeded(); await page.screenshot({ path: path.join(shots, `closed-${name}-${what}.png`) }); } };
    return { page, part, errors, shot };
  };
  const phone = await open(keyOf(project), { viewport: { width: 390, height: 844 }, userAgent: UA, deviceScaleFactor: 1 }, 'phone');
  assert.match(await phone.part.innerText(), /push service of Apple, Google or Mozilla, encrypted for that phone/);
  assert.match(await phone.part.innerText(), /Turn it on at your computer first/);
  assert.equal(await phone.part.getByRole('button').count(), 0);
  const computer = await open(computerKey(project), { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 }, 'computer');
  await computer.shot('off');
  await computer.part.getByRole('button', { name: 'Turn on' }).click();
  await computer.part.getByText('No phone yet').waitFor();
  const again = async (o) => { const bell = o.page.locator('#bell:visible, #bell2:visible').first(); await o.page.locator('#alerts .al-x').first().click(); await bell.click(); };
  await again(phone);
  await phone.part.getByRole('button', { name: 'Allow on this phone' }).waitFor();
  await phone.shot('ask');
  await phone.part.getByRole('button', { name: 'Allow on this phone' }).click();
  await phone.part.getByText('This phone is set up.').waitFor();
  await phone.shot('on');
  // the list filled by five others: the sixth is told that, and how to take one off
  const post = (key, body) => fetch(`http://127.0.0.1:${srv.address().port}/closed-alerts`, { method: 'POST', headers: { 'x-office-key': key, origin: `http://127.0.0.1:${srv.address().port}`, 'content-type': 'application/json' }, body: JSON.stringify(body) }).then((r) => r.json());
  const id = (await post(keyOf(project), { more: undefined, take: '' })).phones[0].id;
  await post(keyOf(project), { take: id });
  for (const n of [1, 2, 3, 4, 5]) await post(keyOf(project), { subscription: { endpoint: `https://fcm.googleapis.com/${n}`, keys: { p256dh: PHONE_KEY, auth: 'BTBZMqHH6r4Tts7J_aSIgg' } } });
  await again(phone);
  await phone.part.getByText('Five phones are the most. To add this one, press Take off next to one of them.').waitFor();
  await phone.shot('full');
  assert.equal(await phone.part.getByRole('button', { name: 'Allow on this phone' }).count(), 0);
  await phone.part.getByRole('button', { name: 'Take off' }).first().click();
  await phone.part.getByRole('button', { name: 'Allow on this phone' }).click();
  await phone.part.getByText('This phone is set up.').waitFor();
  for (const p of (await post(keyOf(project), { take: '' })).phones) if (p.name !== 'Phone through Apple') await post(keyOf(project), { take: p.id });
  await again(computer);
  await computer.part.getByText('Phone through Apple').waitFor();
  await computer.shot('on');
  await computer.part.getByRole('button', { name: 'Take off' }).click();
  await computer.part.getByText('No phone yet').waitFor();
  const settings = path.join(project, '.office', 'settings.json'), whole = fs.readFileSync(settings, 'utf8');
  fs.writeFileSync(settings, '');
  await again(computer);
  await computer.part.getByText('Can’t tell right now.').waitFor();
  await computer.shot('unsure');
  fs.writeFileSync(settings, whole);
  assert.deepEqual([...phone.errors, ...computer.errors], []);
});
