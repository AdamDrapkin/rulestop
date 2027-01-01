// A headless terminal (xterm.js) beside record.py. It answers the tool's questions to its terminal,
// as a real terminal does, and says what is on the screen. It adds nothing to the capture.
import readline from 'node:readline';
const { default: xt } = await import(`${process.env.XTERM}/@xterm/headless/lib-headless/xterm-headless.js`);
const [cols, rows] = process.argv.slice(2).map(Number);
const term = new xt.Terminal({ cols, rows, allowProposedApi: true });
let back = '';
term.onData(d => { back += d; });
for await (const line of readline.createInterface({ input: process.stdin })) {
  await new Promise(done => term.write(Buffer.from(line, 'base64'), done));
  const b = term.buffer.active, text = [];
  for (let y = 0; y < rows; y++) text.push(b.getLine(b.viewportY + y)?.translateToString(true) ?? '');
  process.stdout.write(JSON.stringify({ screen: text.join('\n'), back }) + '\n');
  back = '';
}
