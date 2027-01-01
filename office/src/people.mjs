// One figure for everyone: flat two-tone shapes, no outline, two dots for a face.
export const PS = 1.5; // design size x PS: at 52 units a face did not read at 1440 
const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const toHex = (a) => '#' + a.map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('');
export const mix = (h, o, t) => { const a = hex(h), b = hex(o); return toHex(a.map((v, i) => v * (1 - t) + b[i] * t)); };
const dk = (h, t = 0.16) => mix(h, '#2a2118', t);

export const CLIPS = `<clipPath id="rt"><rect x="2.6" y="-40" width="40" height="90"/></clipPath><clipPath id="lf"><rect x="-40" y="-40" width="40" height="90"/></clipPath>`;
const WASH = 'rgba(255,200,110,.30)';
const two = (shape, col) => shape(col) + `<g clip-path="url(#rt)">${shape(dk(col))}</g>`;
const P = (d) => (f) => `<path d="${d}" fill="${f}"/>`;
const TORSO = 'M-8,5 Q-8,0 -3,0 H3 Q8,0 8,5 L6.5,19 H-6.5 Z';

/* hair: one flat shape, head centred 0,0, rx 7.5 ry 8 */
const HAIR = {
  crop: { front: 'M-7.8,-1 Q-9,-10 0,-9.4 Q9,-10 7.8,-1 L6.5,-3.5 Q4,-5.6 0,-5.4 Q-5,-5.4 -6.6,-3 Z' },
  swept: { front: 'M-8,0 Q-11,-11 0,-10.5 Q12,-11 8.4,1 L6.8,-4 Q2,-3 -6,-7 Q-6,-4 -8,0 Z' },
  long: { front: 'M-9,6 Q-11,-10 0,-9.8 Q11,-10 9,6 L5.8,6 Q7,-2 5,-5 Q0,-3.4 -6,-4.6 Q-7,-1 -5.8,6 Z' },
  bun: { front: 'M-8,0 Q-9.5,-9.4 0,-9.4 Q9.5,-9.4 8,0 L6,-4 Q0,-6.6 -6,-4 Z', extra: [[0, -11.5, 4.2]] },
  curly: { front: 'M-8,1 Q-9,-9 0,-9.2 Q9,-9 8,1 L5,-4.5 Q0,-6 -5,-4.5 Z', extra: [[-7.6, -4, 3.2], [-4.6, -8, 3.4], [0, -9.4, 3.6], [4.6, -8, 3.4], [7.6, -4, 3.2], [8.2, 1.4, 2.8], [-8.2, 1.4, 2.8]] },
  ponytail: { front: 'M-8,0 Q-9.5,-9.6 0,-9.6 Q9.5,-9.6 8,0 L6,-4.4 Q0,-3.6 -5,-6 Z', back: 'M5,-8 Q14,-8 12.5,3 Q12,9 8.5,11 Q10,3 6,-1 Z' },
  fringe: { front: 'M-9,4 Q-10.5,-10 0,-9.8 Q10.5,-10 9,4 L6.4,4 L6.6,-2.6 L-6.6,-2.6 L-6.4,4 Z' },
  spiky: { front: 'M-8,-1 L-10,-7 L-6,-6.5 L-6,-12 L-2,-8.5 L1,-13 L3.5,-8.5 L8,-11 L6.5,-6 L10,-5 L8,-1 L5,-4.5 L-5,-4.5 Z' },
  bald: { front: 'M-7.6,-1 Q-8.6,-4 -6.4,-5.4 L-6.2,0 Z M7.6,-1 Q8.6,-4 6.4,-5.4 L6.2,0 Z' },
};
// the swept front on the main lead, who wears the roll-neck (L.main, set by model.mjs);
// everyone else's swept hair stays, whatever they wear
const WEBSITE = 'M-8,0 Q-11,-11 0,-10.5 Q12,-11 8.4,1 L6.7,.6 Q6.9,-2.6 6,-4.2 Q2,-3 -3.2,-6.4 Q-6,-4.4 -6.6,.6 Z';
// whoever else sits in the lead's room wears this, so that the lead's hair and clothes are the lead's alone
export const BESIDE = { skin: '#c98a5e', hair: '#8d8985', style: 'crop', shirt: '#c8683f', cloth: 'lanyard' };
/* one character per kind of room; everyone in the room shares it unless the person changed that one */
export const HEADS = {
  lead: { skin: '#f0c4a0', hair: '#1d1b22', style: 'swept', shirt: '#4a5a96', cloth: 'roll' },
  planning: { skin: '#f6c6a4', hair: '#7b4a2c', style: 'ponytail', shirt: '#d19a2f', cloth: 'cardigan', grin: true },
  building: { skin: '#f4c09a', hair: '#8a4f2b', style: 'bald', shirt: '#6f9a6b', cloth: 'dungarees', beard: true, pencil: true },
  checking: { skin: '#f6c9a8', hair: '#1f1d24', style: 'fringe', shirt: '#4f8fa3', cloth: 'coat' },
  writing: { skin: '#b97a50', hair: '#4a2c20', style: 'curly', shirt: '#d89a3c', cloth: 'wrap', earrings: true },
  helping: { skin: '#f6c6a4', hair: '#c69a62', style: 'spiky', shirt: '#9d8cc8', cloth: 'hoodie', grin: true, shoes: '#6a4fa8' },
  design: { skin: '#f6c6a4', hair: '#9a4f2a', style: 'curly', shirt: '#b6577a', cloth: 'scarf', big: true },
  money: { skin: '#f5cfae', hair: '#3a3436', style: 'long', shirt: '#4f7fb0', cloth: 'waistcoat', glasses: true, flat: true },
  audit: { skin: '#d9a273', hair: '#26222a', style: 'bun', shirt: '#7a52a8', cloth: 'blazer' },
  front: { skin: '#f0c4a0', hair: '#c9ccd3', style: 'swept', shirt: '#f4f1ea', cloth: 'butler', tache: true },
};

/* the badge: every person of a team is the same character, told apart by a number on the chest. Digits are strokes, so the scene holds no text. */
const DIGIT = ['M0,0H4V7H0Z', 'M.6,1.6L2.6,0V7', 'M0,0H4V3.5H0V7H4', 'M0,0H4V7H0M0,3.5H4', 'M0,0V3.5H4M4,0V7', 'M4,0H0V3.5H4V7H0', 'M4,0H0V7H4V3.5H0', 'M0,0H4L1.4,7', 'M0,0H4V7H0ZM0,3.5H4', 'M4,3.5H0V0H4V7H0'];
export function badge(n, x, y) {
  const d = String(n).split(''), w = d.length * 5.2 + 4.4;
  return `<g class="badge" data-badge="${n}" transform="translate(${x},${y})"><rect width="${w}" height="11" rx="2.4" fill="#FFFDF8" stroke="#2B2118" stroke-width=".7"/>${d.map((c, i) => `<path d="${DIGIT[c]}" transform="translate(${2.8 + i * 5.2},2)" fill="none" stroke="#14100c" stroke-width="1.5" stroke-linecap="square"/>`).join('')}</g>`;
}

function clothes(L) {
  const c = L.shirt, cream = '#f4ecd8';
  switch (L.cloth) {
    case 'lanyard': return `<path d="M-4,0 L0,9 L4,0" fill="none" stroke="${cream}" stroke-width="1.4"/><rect x="-2.6" y="8" width="5.2" height="6" rx="1" fill="${cream}"/>`;
    case 'roll': return `<rect x="-4.6" y="-2.4" width="9.2" height="5" rx="2" fill="${mix(c, '#ffffff', .14)}"/><path d="M-4,4V18M0,4V18M4,4V18" stroke="${dk(c, .22)}" stroke-width=".9"/>`;
    case 'cardigan': return `<path d="M-4,0 H4 L2,19 H-2 Z" fill="${cream}"/>`;
    case 'dungarees': return `<path d="M-6.6,0.6 L6.6,0.6 L8,5 L6.5,19 H-6.5 L-8,5 Z" fill="${cream}"/><path d="M-5.6,9 H5.6 L6.5,19 H-6.5 Z M-5.6,.6 h2.4 L-2.8,10 h-2.4 Z M3.2,.6 h2.4 L5.2,10 h-2.4 Z" fill="${c}"/>`;
    case 'coat': return `<path d="M-4,0 H4 L1.4,11 H-1.4 Z" fill="${cream}"/><path d="M0,11 V19" stroke="${dk(c, .3)}" stroke-width=".9"/>`;
    case 'wrap': return `<path d="M-4,0 L0,7 L4,0 Z" fill="${L.skin}"/><path d="M4,0 L-6.5,13" stroke="${dk(c, .28)}" stroke-width="1.6" fill="none"/>`;
    case 'hoodie': return `<path d="M-7,1 Q0,8 7,1 L5,-1.6 Q0,3 -5,-1.6 Z" fill="${dk(c, .18)}"/><path d="M-2.2,4 V12 M2.2,4 V12" stroke="#ffffff" stroke-width="1.1" stroke-linecap="round"/>`;
    case 'scarf': return `<path d="M-6,-1 Q0,5 6,-1 L6.6,2.6 Q0,9 -6.6,2.6 Z M1.6,4 L5.4,3 L6,14 L2.4,14.6 Z" fill="#a62f3d"/>`;
    case 'waistcoat': return `<path d="M-7.6,3 L-3.6,.4 L0,10 L3.6,.4 L7.6,3 L6.5,19 H-6.5 Z" fill="#2c3447"/><path d="M0,0 l-1.3,2 L0,9 l1.3,-7 Z" fill="${dk(c, .35)}"/>`;
    case 'blazer': return `<path d="M-4.4,0 H4.4 L0,12 Z" fill="#26222a"/><rect x="-3.8" y="-2.4" width="7.6" height="4" rx="1.6" fill="#26222a"/>`;
    case 'butler': return `<path d="M-7.6,2.4 L-4,.4 L0,11 L4,.4 L7.6,2.4 L6.5,19 H-6.5 Z" fill="#2b2f3a"/><path d="M-4.2,-.4 L0,1.4 L4.2,-.4 L4.2,3.6 L0,1.8 L-4.2,3.6 Z" fill="#8e2f3c"/><circle cx="0" cy="14" r=".9" fill="#c9a25a"/>`;
    default: return `<path d="M-3,0 L0,3.4 L3,0" fill="none" stroke="${dk(c, .25)}" stroke-width="1.1"/>`;
  }
}

function head(L, turn, lit) {
  const h = L.main && L.style === 'swept' && L.cloth === 'roll' ? { front: WEBSITE } : HAIR[L.style], k = L.big ? 1.18 : 1;
  const hairSet = (f) => `<g transform="scale(${k})"><path d="${h.front}" fill="${f}"/>${(h.extra || []).map(([x, y, r]) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${f}"/>`).join('')}</g>`;
  const skull = (f) => `<ellipse cx="0" cy="0" rx="7.5" ry="8" fill="${f}"/>`;
  let o = '';
  if (h.back) o += two(P(h.back), L.hair);
  if (L.style === 'curly' && L.big) o += two((f) => `<ellipse cx="0" cy="1" rx="11.5" ry="11" fill="${f}"/>`, L.hair);
  o += `<ellipse class="head" cx="0" cy="0" rx="7.5" ry="8" fill="${L.skin}"/><g clip-path="url(#rt)">${skull(dk(L.skin))}</g>`;
  if (lit) o += `<g clip-path="url(#lf)">${skull(WASH)}</g>`;
  const x = turn * -1.5;
  o += `<circle cx="${x - 2.7}" cy=".6" r="1.25" fill="#2B2118"/><circle cx="${x + 2.7}" cy=".6" r="1.25" fill="#2B2118"/>`;
  if (L.grin && !L.mouth) o += `<path d="M${x - 1.8},3.8 q1.8,2.2 3.6,0" fill="none" stroke="#7a3a30" stroke-width=".9" stroke-linecap="round"/>`;
  if (L.flat && !L.mouth) o += `<path d="M${x - 1.5},4.6 h3" stroke="#7a3a30" stroke-width=".8" stroke-linecap="round"/>`;
  if (L.beard) o += two(P(`M-7.4,1 Q-7,12 0,11.5 Q7,12 7.4,1 Q4,5 ${x + 2.5},3.4 Q${x},2.4 ${x - 2.5},3.4 Q-4,5 -7.4,1 Z`), '#8a4f2b');
  if (L.tache) o += `<path d="M${x},3.2 q-2,-1.2 -4,1.4 q2.6,.8 4,-.2 q1.4,1 4,.2 q-2,-2.6 -4,-1.4 Z" fill="#9a9ea8"/>`;
  if (L.mouth) o += `<g class="mouth" fill="none" stroke="#2B2118" stroke-width="1.2" stroke-linecap="round"><path class="m-calm" d="M${x - 2.4},4.6 h4.8"/></g>`; // still and straight, whatever happens
  if (L.glasses) o += `<g fill="none" stroke="#2c2530" stroke-width=".8"><circle cx="${x - 2.9}" cy=".6" r="2.7"/><circle cx="${x + 2.9}" cy=".6" r="2.7"/><path d="M${x - .2},.4 h.4"/></g>`;
  o += two(hairSet, L.hair);
  if (L.earrings) o += `<circle cx="-7.4" cy="4.2" r="1.3" fill="#e9b23c"/><circle cx="7.4" cy="4.2" r="1.3" fill="#e9b23c"/>`;
  if (L.pencil) o += `<path d="M4.6,-2.6 L11,1.4" stroke="#e9b23c" stroke-width="1.8" stroke-linecap="round"/>`;
  return o;
}
const arm = (pts, L, side) => {
  const sh = side > 0 ? dk(L.shirt) : L.shirt, [a, b, c] = pts, st = (p, q, col) => `<line x1="${p[0]}" y1="${p[1]}" x2="${q[0]}" y2="${q[1]}" stroke="${col}" stroke-width="4.5" stroke-linecap="round"/>`;
  return st(a, b, sh) + st(b, c, L.cloth === 'lanyard' ? L.skin : sh) + `<circle class="hand" cx="${c[0]}" cy="${c[1]}" r="2.3" fill="${L.skin}"/>`;
};
const torso = (L, lit) => two(P(TORSO), L.shirt) + clothes(L) + (lit && !(L.main && L.cloth === 'roll') ?   /* the lamp turns the lead's sweater grey, like a vest */
   `<g clip-path="url(#lf)">${P(TORSO)(WASH)}</g>` : '');
/** A walker's torso and head, for someone who has no drawn desk to take them from. */
export const walkLook = (L) => ({ torso: torso(L, false), head: head(L, 1, false), shirt: L.shirt, skin: L.skin });
const wrap = (X, Y, L, body, extra = '') => `<g class="ppl" data-fig="2" data-hair="${L.style}${L.hair}" data-skin="${L.skin}" data-cloth="${L.cloth}${L.shirt}"${extra} transform="translate(${X},${Y}) scale(${PS})">${body}</g>`;

/* seated behind a desk, facing us. Drawn in two layers: the body behind the desk, the arms on top of it.
   hands: two world screen points */
export function seated(X, Y, L, { working, hands, mug, n }) {
  const loc = (p) => [Math.round((p[0] - X) / PS * 10) / 10, Math.round((p[1] - Y) / PS * 10) / 10];
  const lean = working ? '' : ' transform="rotate(6 0 -11)"';
  const lap = working ? '' : arm([[6.5, -26], [9, -17], [3, -11]], L, 1); // behind the desk
  const body = wrap(X, Y, L, `<g class="lean"${lean}><g class="torso" transform="translate(0,-30)">${torso(L, working)}</g>${lap}<g class="hd" transform="translate(0,-38)">${head(L, 1, working)}</g></g>`);
  let arms;
  if (working) {
    const [h1, h2] = hands.map(loc);
    arms = arm([[-6.5, -26], [-11, -14], h1], L, -1) + arm([[7, -27], [13.5, -17], h2], L, 1);
  } else {
    const h1 = loc(hands[0]);
    arms = arm([[-6.5, -26], [-12, -16], h1], L, -1) + (mug ? `<rect x="${h1[0] - 2.6}" y="${h1[1] - 6}" width="5.4" height="6" rx="1" fill="#f4efe6"/><circle class="hand" cx="${h1[0]}" cy="${h1[1] - 2}" r="2.3" fill="${L.skin}"/>` : '');
  }
  return { body: body.replace('data-fig="2"', `data-fig="2" data-n="${n}"`), arms: `<g class="arms" transform="translate(${X},${Y}) scale(${PS})">${arms}${badge(n, 0.6, -25)}</g>` };
}
const shadow = `<ellipse class="cast" cx="0" cy="0" rx="11" ry="4" style="--r:11"/>`;
const legs = (L, step) => `<path d="M-3.4,-17 L${-3.4 - step},-2.5 M3.4,-17 L${3.4 + step},${step ? -4 : -2.5}" stroke="#2F3350" stroke-width="5" stroke-linecap="round"/><path d="M${-4.6 - step},-1.6 h3.4 M${2.6 + step},${step ? -3 : -1.6} h3.4" stroke="${L.shoes || '#26222a'}" stroke-width="3" stroke-linecap="round"/>`;
/* standing: only Alfred */
export function standing(X, Y, L, { walk = false, sheet = false, clasp = false, lit = false, extra = '', n = 0 } = {}) {
  let o = shadow + legs(L, walk ? 3.5 : 0) + `<g transform="translate(0,-36)">${torso(L, lit)}</g><g transform="translate(0,-44)">${head(L, walk ? 1 : 0, lit)}</g>`;
  const paper = (x, y) => `<rect x="${x}" y="${y}" width="9" height="12" rx=".8" fill="#FFFDF8" stroke="#6b5f4a" stroke-width=".6"/><path d="M${x + 2},${y + 3}h5M${x + 2},${y + 6}h5M${x + 2},${y + 9}h3" stroke="#9a917f" stroke-width=".7"/>`;
  if (walk) o += paper(-11, -29) + arm([[-6.5, -32], [-11, -24], [-10, -20]], L, -1) + arm([[6.5, -32], [10, -21], [-2, -19]], L, 1);
  else if (sheet) o += arm([[-6.5, -32], [-13, -27], [-14, -33]], L, -1) + paper(-20, -44) + `<circle cx="-14" cy="-33" r="2.3" fill="${L.skin}"/>` + arm([[6.5, -32], [10, -25], [9, -19]], L, 1);
  else if (clasp) o += arm([[-6.5, -32], [-9, -23], [-1.5, -19]], L, -1) + arm([[6.5, -32], [9, -23], [1.5, -19]], L, 1);
  if (n) o += badge(n, 0.6, -33);
  return wrap(X, Y, L, o, n ? `${extra} data-n="${n}"` : extra);
}
