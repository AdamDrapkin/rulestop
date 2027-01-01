// The words a stranger follows: the address to open, and the phone part, say what the program does.
import './make.mjs';
import test from 'node:test'; import assert from 'node:assert'; import fs from 'node:fs';
const readme = fs.readFileSync(new URL('../README.md', import.meta.url), 'utf8');
const part = (title) => readme.split(`\n## ${title}\n`)[1]?.split('\n## ')[0] || '';
test('the README says which address to open, word for word', () => {
  const t = part('Which address to open');
  assert.match(t, /http:\/\/127\.0\.0\.1:4173\/#k=/); assert.match(t, /localhost/);
});
test('the README has the phone part, with the commands, the check, the way off and each page read', () => {
  const t = part('On your phone, only for you');
  for (const words of ['tailscale serve --bg 4173', 'node bin/set.mjs <project> phone ', 'node bin/set.mjs <project> phone off', 'tailscale serve status', '(tailnet only)', 'tailscale serve --https=443 off', 'Funnel', 'device approval', 'public list', '/Applications/Tailscale.app/Contents/MacOS/Tailscale']) assert.ok(t.toLowerCase().includes(words.toLowerCase()), words);
  for (const page of ['features/tailscale-serve', 'reference/tailscale-cli/serve', 'features/tailscale-funnel', 'device-management/device-approval', 'how-to/set-up-https-certificates', 'how-to/quickstart', 'reference/tailscale-cli)']) assert.ok(t.includes(page), page);
});
test('the phone part says what <project> is and its path on a Mac, how to rename the computer, and one safe way to the phone', () => {
  const t = part('On your phone, only for you');
  for (const words of ['`<project>` is', 'Show Path Bar', 'as Pathname', 'support.apple.com/guide/mac-help/mchlp1774/mac', 'Edit machine name', 'tailscale.com/docs/concepts/machine-names', 'Universal Clipboard', 'support.apple.com/en-us/102430', 'same Apple Account']) assert.ok(t.includes(words), words);
  assert.ok(t.indexOf('`<project>` is') < t.indexOf('set.mjs <project>'), 'said before it is first used');
  assert.ok(!t.includes('a way only you can read'));
});
test('the README asks how safe, gives numbered steps for iPhone and Android, names the other ways, and says how to remove it', () => {
  for (const words of ['this computer only', 'tailscale', 'other ways']) assert.ok(part('How safe do you want it?').toLowerCase().includes(words), words);
  const t = part('On your phone, only for you');
  for (const [who, page] of [['iPhone', 'install/ios'], ['Android', 'install/android']]) {
    const list = t.split(`**On an ${who}`)[1]?.split('\n\n**')[0] || '';
    assert.ok(t.includes(page) && /\n1\. [\s\S]*\n4\. /.test(list), who);
  }
  for (const words of ['non-commercial', '$8 per user a month', 'awake', 'Another VPN', '180 days']) assert.ok(t.includes(words), words);
  assert.ok(t.indexOf('command not found') < t.indexOf('tailscale serve status'), 'before it is needed');
  const other = part('Other ways, not accepted yet');
  for (const words of ['plain http', 'SSH tunnel', 'USB cable', 'Cloudflare Tunnel', 'dev tunnels', 'close the office', '--allow-anonymous', 'not offered']) assert.ok(other.includes(words), words);
  for (const words of ['nodejs.org/en/download', 'open-or-quit-terminal', 'Type `cd`']) assert.ok(part('Before you start').includes(words), words);
  for (const words of ['Close the office first', '`.office` folder', 'phone off', '--https=443 off']) assert.ok(part('Removing it').includes(words), words);
});
test('a step is named with its list, and what is not protected is said plainly', () => {
  const t = part('On your phone, only for you');
  assert.ok(!/from step \d with/.test(t.replace(/step \d under "[^"]+"/g, '')), 'a step with no list');
  assert.ok(!/run step \d again/.test(t));
  const other = part('Other ways, not accepted yet');
  assert.ok(other.includes('plain http') && !other.includes('so no computer notices'));
  assert.ok(!other.includes('presents the certificate to the browser'));
});
test('the two keys and the second private network are said plainly', () => {
  assert.match(part('Which address to open'), /never copy the computer's address to a phone/);
  assert.match(part('Which address to open'), /bookmark[^\n]+whole address shown where the office was started/);
  const t = part('Through ZeroTier or WireGuard');
  for (const words of ['node bin/set.mjs <project> private ', 'private off', 'plain http', 'no computer notices', 'ordinary Wi-Fi is not offered', 'non-commercial', 'zerotier.com/pricing', 'not tried on a real ZeroTier or WireGuard network', 'cannot close it']) assert.ok(t.includes(words), words);
});
