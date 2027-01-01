import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import { merge, dress, layoutOf } from '../src/shape-page.mjs';

const biz = (v = {}) => ({ name: '', rooms: null, agents: new Map(), panels: {}, others: [], wrong: [], ...v });
const work = (texts = [], total = texts.length) => ({ planned: { total, lines: texts.map((text) => ({ text })) } });
const SLAB = '<div class="panels"><div class="panels-in"><section class="sec" data-p="2">run</section><section class="sec" data-p="w-doing"><ul><li>t</li></ul></section><button type="button" class="see more" data-card="limits">Your limits</button></div></div>';
const STRIP = '<div class="done" data-p="6"><p>finished yet today</p></div><div class="done stopped" data-p="7"><p>stopped by a rule today</p></div>';
const dir = () => fs.mkdtempSync(path.join(os.tmpdir(), 'shape-'));
const run = (shape, o = {}) => dress({ slab: SLAB, strip: STRIP }, { project: dir(), shape, wrong: [], work: work(), ...o });
const put = (p, f, v) => { fs.mkdirSync(path.dirname(path.join(p, f)), { recursive: true }); fs.writeFileSync(path.join(p, f), v); };

test('no layout file: nothing changes, and a failing reader never throws', () => {
  const b = biz({ name: 'A' });
  assert.deepEqual(merge(b, null), b);
  assert.deepEqual(run(null), { slab: SLAB, strip: STRIP });
  assert.deepEqual(layoutOf(dir(), () => { throw new Error('x'); }), { shape: null, wrong: [] });
});
test('name, rooms and hidden panels win; needs stays; agents follow their room by name', () => {
  const m = merge(biz({ name: 'Old', panels: { needs: false, done: false }, rooms: [{ id: 'lead', name: 'Desk' }, { id: 'planning', name: 'Bills' }], agents: new Map([['a', 'planning'], ['b', 'lead']]) }),
    { name: 'New', rooms: ['Bills', 'Yard work'], panels: { needs: false, done: true, listed: false } });
  assert.equal(m.name, 'New');
  assert.deepEqual(m.rooms.map((r) => [r.id, r.name, r.words]), [['lead', 'Bills', []], ['planning', 'Yard work', []]]);
  assert.deepEqual([...m.agents], [['a', 'lead']]);
  assert.deepEqual(m.panels, { done: true, listed: false });
});
test('"work" hides the ticket panels; wrong sentences get their own panel', () => {
  const d = run({ panels: { work: false } }, { wrong: ['<b> is bad'] });
  assert.ok(!d.slab.includes('data-p="w-'));
  assert.match(d.slab, /Your layout file/); assert.match(d.slab, /&lt;b&gt; is bad/); assert.ok(d.slab.includes('data-p="2"'));
  assert.equal(d.strip, STRIP);
  assert.match(run(null, { wrong: ['broken'] }).slab, /Your layout file/);
});
test('groups: by name and words, the rest under Other, later ones apart, cuts are counted', () => {
  const shape = { groups: [{ name: 'Later <x>', words: ['paint'], later: true }, { name: 'Money', words: ['invoice'] }],
    jobs: [{ text: 'Call <Bo>', group: 'Money' }, { text: 'Lost one', group: 'Nope' }] };
  const s = run(shape, { work: work(['Send invoices', 'Paint door', ...Array.from({ length: 12 }, (_, i) => 'misc ' + i)], 20) }).slab;
  assert.ok(!s.includes('<Bo>') && !s.includes('<x>'));
  const money = s.indexOf('>Money<'), other = s.indexOf('>Other<'), wait = s.indexOf('can wait'), later = s.indexOf('Later &lt;x&gt;');
  assert.ok(money > 0 && money < other && other < wait && wait < later);
  assert.ok(s.indexOf('Send invoices') < other && s.indexOf('Lost one') > other && s.indexOf('Paint door') > later);
  assert.match(s, /And 11 more/); // 13 in Other, 8 shown, and 6 that the planned list itself had cut
});
test('steps replace "finished today" and count entries', () => {
  const p = dir();
  put(p, 'a.md', '# T\n- one SENT\n* two\n1. three sent\ntext\n'); put(p, 'b.txt', 'x\n\ny\n'); put(p, 'c.csv', 'h,i\n1,"a\nb"\n2,c\n'); put(p, 'd.json', '[{"s":"Sent"},2]'); put(p, 'e.md', '');
  const d = run({ steps: [{ name: 'A <i>', file: 'a.md', mark: 'sent' }, { name: 'B', file: 'b.txt' }, { name: 'C', file: 'c.csv' }, { name: 'D', file: 'd.json', mark: 'sent' }, { name: 'E', file: 'e.md' }, { name: 'F' }] }, { project: p });
  assert.deepEqual([...d.strip.matchAll(/<span class="big">([^<]*)<\/span>/g)].map((m) => m[1]), ['2', '2', '2', '1', '0']);
  assert.ok(!d.strip.includes('finished yet today')); assert.ok(d.strip.includes('stopped by a rule'));
  assert.ok(d.strip.includes('A &lt;i&gt;')); assert.match(d.strip, /1 more step/);
});
test('a step without a readable file makes up no figure', () => {
  const p = dir(), outside = dir();
  put(outside, 'o.md', '- a\n'); put(p, '.hid/h.md', '- a\n'); put(p, 'big.txt', 'a\n'.repeat(200000)); put(p, 'x.js', 'a'); put(p, 'o.json', '{"a":1}');
  fs.symlinkSync(path.join(outside, 'o.md'), path.join(p, 'link.md')); fs.symlinkSync(path.join(p, '.hid/h.md'), path.join(p, 'in.md')); fs.mkdirSync(path.join(p, 'folder.md'));
  for (const file of ['none.md', '../o.md', path.join(outside, 'o.md'), '.hid/h.md', 'big.txt', 'x.js', 'o.json', 'link.md', 'in.md', 'folder.md']) {
    const s = run({ steps: [{ name: 'S', file }] }, { project: p }).strip;
    assert.ok(!/class="big">\d/.test(s.split('data-p="7"')[0]), file);
    assert.match(s, /not there|cannot be read/, file);
  }
  assert.match(run({ steps: [{ name: 'S', fill: 'Add <a> list' }, { name: 'T' }] }).strip, /Add &lt;a&gt; list[\s\S]*file/);
});
test('odd shapes never throw', () => {
  for (const shape of [{ steps: 'x', jobs: 3, groups: [null], panels: null, rooms: [null] }, { steps: [null, { file: 7 }], jobs: [null] }]) { merge(biz(), shape); run(shape, { work: null }); }
});

test('a heading, a sentence or a table header is not an entry', () => {
  const p = dir();
  put(p, 'paid.md', '# Paid\n\nNobody yet:\n');
  put(p, 'guests.md', '# Guests\n\n| Name | Answer |\n| --- | :--: |\n| Ann | yes |\n| Bo |  |\n');
  const s = dress({ slab: SLAB, strip: STRIP }, { project: p, wrong: [], work: work(), shape: { steps: [
    { name: 'Paid', file: 'paid.md' }, { name: 'Invited', file: 'guests.md' }, { name: 'Answered', file: 'guests.md', mark: 'yes' }] } }).strip;
  const figures = [...s.matchAll(/<span class="big">([^<]*)<\/span> <span class="meta">([^<]*)</g)].map((m) => `${m[2]} ${m[1]}`);
  assert.deepEqual(figures, ['Paid –', 'Invited 2', 'Answered 1']);
});

test('the name in the layout file is the name in the header', async () => {
  const { brandOf } = await import('../src/brand.mjs');
  const p = dir(); put(p, '.office/layout.json', '{"name":"Garden app"}');
  assert.equal(brandOf(p).name, 'Garden app');
  assert.equal(brandOf(p).from, 'layout');
  // the panel is built in the browser: its sentence picks the file by who set the name
  assert.match(fs.readFileSync(new URL('../src/brand.js', import.meta.url), 'utf8'), /B\.from === 'layout' \? 'layout' : 'business'/);
});
test('what would fill a step is said as that', () => {
  assert.match(run({ steps: [{ name: 'Live', fill: 'a list of releases' }] }).strip, /To fill it: a list of releases/);
});
