// A camera code (QR, ISO/IEC 18004) of a short line of text, made here: byte mode, error level L, sizes 1 to 6 (up to 134 bytes).
// Nothing is downloaded, sent or written.
const EXP = [], LOG = [];
for (let i = 0, x = 1; i < 255; i++) { EXP[i] = x; LOG[x] = i; x = (x << 1) ^ (x & 128 ? 0x11d : 0); }
const mul = (a, b) => (a && b ? EXP[(LOG[a] + LOG[b]) % 255] : 0);
// the Reed-Solomon bytes that follow a block of data
export function correction(data, n) {
  let gen = [1];
  for (let i = 0; i < n; i++) gen = [...gen, 0].map((c, j) => c ^ (j ? mul(gen[j - 1], EXP[i]) : 0));
  const rest = Array(n).fill(0);
  for (const d of data) { const f = d ^ rest.shift(); rest.push(0); rest.forEach((_, i) => { rest[i] ^= mul(gen[i + 1], f); }); }
  return rest;
}
// the fifteen format bits: level L and the mask, with their own check bits
export function format(mask) {
  const five = (1 << 3) | mask;
  let r = five << 10;
  for (let i = 14; i >= 10; i--) if (r & (1 << i)) r ^= 0x537 << (i - 10);
  return ((five << 10) | r) ^ 0x5412;
}
// per size: data bytes, correction bytes per block, blocks
const SIZES = [[19, 7, 1], [34, 10, 1], [55, 15, 1], [80, 20, 1], [108, 26, 1], [136, 18, 2]];
const MASKS = [(x, y) => (x + y) % 2, (x, y) => y % 2, (x) => x % 3, (x, y) => (x + y) % 3, (x, y) => (Math.floor(x / 3) + Math.floor(y / 2)) % 2,
  (x, y) => (x * y) % 2 + (x * y) % 3, (x, y) => ((x * y) % 2 + (x * y) % 3) % 2, (x, y) => ((x + y) % 2 + (x * y) % 3) % 2];

function codewords(bytes) {
  const v = SIZES.findIndex(([data]) => bytes.length <= data - 2);
  if (v < 0) throw new Error('That is too long for the code.');
  const [size, ec, blocks] = SIZES[v];
  let bits = '0100' + bytes.length.toString(2).padStart(8, '0') + [...bytes].map((b) => b.toString(2).padStart(8, '0')).join('') + '0000';
  const data = bits.match(/.{8}/g).map((b) => parseInt(b, 2));
  for (let pad = 236; data.length < size; pad ^= 236 ^ 17) data.push(pad);
  const parts = Array.from({ length: blocks }, (_, b) => data.slice((b * size) / blocks, ((b + 1) * size) / blocks));
  const weave = (lists) => lists[0].flatMap((_, i) => lists.map((l) => l[i]));
  return { v: v + 1, all: [...weave(parts), ...weave(parts.map((p) => correction(p, ec)))] };
}

// how hard a picture is for a camera: the standard's four penalties
function penalty(m) {
  const n = m.length, lines = [...m, ...m.map((_, x) => m.map((r) => r[x]))];
  let score = 0, dark = 0;
  for (const line of lines) {
    const s = line.map(Number).join('');
    for (const run of s.match(/0{5,}|1{5,}/g) || []) score += run.length - 2;
    for (const look of ['10111010000', '00001011101']) for (let i = s.indexOf(look); i >= 0; i = s.indexOf(look, i + 1)) score += 40;
  }
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    dark += m[y][x];
    if (x && y && m[y][x] === m[y - 1][x] && m[y][x] === m[y][x - 1] && m[y][x] === m[y - 1][x - 1]) score += 3;
  }
  return score + Math.floor(Math.abs((dark * 100) / (n * n) - 50) / 5) * 10;
}

// the picture: rows of true (dark) and false
export function matrix(text) {
  const { v, all } = codewords(Buffer.from(text, 'utf8')), n = 17 + 4 * v;
  const m = Array.from({ length: n }, () => Array(n).fill(false)), fixed = m.map((r) => [...r]);
  const set = (x, y, dark) => { if (x >= 0 && y >= 0 && x < n && y < n) { m[y][x] = !!dark; fixed[y][x] = true; } };
  const ring = (cx, cy, r, light) => { for (let dy = -r; dy <= r; dy++) for (let dx = -r; dx <= r; dx++) set(cx + dx, cy + dy, !light.includes(Math.max(Math.abs(dx), Math.abs(dy)))); };
  for (let i = 0; i < n; i++) { set(6, i, i % 2 === 0); set(i, 6, i % 2 === 0); }
  ring(3, 3, 4, [2, 4]); ring(n - 4, 3, 4, [2, 4]); ring(3, n - 4, 4, [2, 4]);
  if (v > 1) ring(n - 7, n - 7, 2, [1]);
  const stamp = (mask) => {
    const bits = format(mask), bit = (i) => (bits >> i) & 1;
    [0, 1, 2, 3, 4, 5, 7, 8].forEach((y, i) => set(8, y, bit(i)));
    [7, 5, 4, 3, 2, 1, 0].forEach((x, i) => set(x, 8, bit(i + 8)));
    for (let i = 0; i < 8; i++) set(n - 1 - i, 8, bit(i));
    for (let i = 8; i < 15; i++) set(8, n - 15 + i, bit(i));
    set(8, n - 8, true);
  };
  stamp(0);
  let at = 0;
  for (let right = n - 1, up = true; right > 0; right -= 2, up = !up) {
    if (right === 6) right = 5;
    for (let i = 0; i < n; i++) {
      const y = up ? n - 1 - i : i;
      for (const x of [right, right - 1]) if (!fixed[y][x]) { m[y][x] = !!((all[at >> 3] >> (7 - (at & 7))) & 1); at++; }
    }
  }
  const flip = (mask) => m.forEach((row, y) => row.forEach((d, x) => { if (!fixed[y][x] && MASKS[mask](x, y) === 0) row[x] = !d; }));
  const scores = MASKS.map((_, mask) => { flip(mask); stamp(mask); const s = penalty(m); flip(mask); return s; });
  const best = scores.indexOf(Math.min(...scores));
  flip(best); stamp(best);
  return m;
}

// for a terminal: two rows in one line, black on white whatever the terminal's own colours, with the white border a camera needs
export function draw(m) {
  const n = m.length + 8, dark = (x, y) => !!m[y - 4]?.[x - 4];
  let out = '';
  for (let y = 0; y < n; y += 2) {
    out += '\x1b[30;107m';
    for (let x = 0; x < n; x++) out += dark(x, y) ? (dark(x, y + 1) ? '█' : '▀') : dark(x, y + 1) ? '▄' : ' ';
    out += '\x1b[0m\n';
  }
  return out;
}
