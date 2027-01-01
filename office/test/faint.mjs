// Reads every word of a drawn page against what is painted behind it. Used by the tests of the panels.
// every word outside the floor: its colour against what is painted behind it, the page itself taken as white
export const faint = (page) => page.evaluate(() => {
  const rgba = (v) => { const n = v.match(/[\d.]+/g).map(Number); return v.startsWith('color(') ? [n[0] * 255, n[1] * 255, n[2] * 255, n[3] ?? 1] : [n[0], n[1], n[2], n[3] ?? 1]; };
  const over = (top, under) => under.map((u, i) => top[i] * top[3] + u * (1 - top[3]));
  const lum = (c) => c.map((v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }).reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
  const low = []; let words = 0;
  const cut = (c) => c.map((v) => Math.max(0, Math.min(255, v)));
  // blur(), saturate(), contrast() and brightness() on one flat ground
  const filtered = (f, v) => { const of = (n) => +(f.match(new RegExp(n + '\\(([\\d.]+)\\)'))?.[1] ?? 1), y = 0.213 * v[0] + 0.715 * v[1] + 0.072 * v[2], s = of('saturate'), c = of('contrast'), b = of('brightness');
    return cut(cut(v.map((q) => y + s * (q - y))).map((q) => (c * q + 127.5 * (1 - c)) * b)); };
  for (const e of document.querySelectorAll('body *')) {
    if (e.closest('#floor,script,style') || !e.getClientRects().length || getComputedStyle(e).visibility === 'hidden' || ![...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
    const chain = []; for (let x = e; x && x !== document.body; x = x.parentElement) chain.unshift(getComputedStyle(x));
    // a glass panel is read over what its filter makes of a white and of a black ground
    const glass = chain.some((c) => c.backdropFilter && c.backdropFilter !== 'none');
    const r = Math.min(...(glass ? [[255, 255, 255], [0, 0, 0]] : [[255, 255, 255]]).map((ground) => {
      const bg = chain.reduce((c, st) => over(rgba(st.backgroundColor), st.backdropFilter && st.backdropFilter !== 'none' ? filtered(st.backdropFilter, c) : c), ground);
      const a = lum(over(rgba(getComputedStyle(e).color), bg)), b = lum(bg); return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05); }));
    words++; if (r < 4.5) low.push(`${r.toFixed(2)} ${e.className} ${e.textContent.slice(0, 30)}`);
  }
  return { low, words };
});
