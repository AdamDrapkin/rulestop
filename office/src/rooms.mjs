// Which room an agent sits in, and where each room stands on the floor.
// A room is suggested from what the agent file says it does, never from its name.
export const ROOMS = {
  lead: { name: 'Lead', color: '#c8683f', home: [-1, -1] },
  planning: { name: 'Planning', color: '#d19a2f', home: [0, -1] },
  building: { name: 'Building', color: '#6f9a6b', home: [1, -1] },
  checking: { name: 'Checking', color: '#4f8fa3', home: [1, 0] },
  writing: { name: 'Writing', color: '#c28a3a', home: [1, 1] },
  helping: { name: 'Research', color: '#8a7bb0', home: [0, 1] },
  design: { name: 'Design', color: '#b6577a', home: [-1, 1] },
  money: { name: 'Money', color: '#4f7fb0', home: [-1, 0] },
  audit: { name: 'Auditing', color: '#5b3f8c', home: [-2, -2] },
};
const WORDS = [
  ['building', /\bwrit(?:es?|ing) (?:\w+ )?(?:code|software|programs?)\b/],
  ['audit', /\b(?:audit|secur|complian|legal|privacy|polic)/],
  ['money', /\b(?:financ|invoic|budget|money|cost|spend|billing|bills|accounting|bookkeep|pric)/],
  ['checking', /\b(?:review|check|test|qa\b|verif|inspect|debug|validat)/],
  ['design', /\b(?:design|brand|visual|ui\b|ux\b|art\b|illustrat)/],
  ['writing', /\b(?:writ|cop(?:y|ies)\b|docs?\b|document|content|edit|blog|emails?\b|messages?\b)/],
  ['planning', /\b(?:plan|architect|roadmap|strateg)/],
  ['lead', /\b(?:coordinat|orchestrat|delegat|manag(?:es?|ing) (?:the )?(?:agents|team|work)|leads? the\b)/],
  ['helping', /\b(?:research|search|look|find|explor|analy|data|stud)/],
  ['building', /\b(?:build|code|develop|implement|fix|deploy|engineer|refactor|program|migrat)/],
];
// whom nothing places is seated with those who take in and plan the work: a front desk fits there in a shop or a trade
export const UNPLACED = 'planning';
// the earliest word in the description decides; a tie goes to the line higher up
export function suggestRoom(description, none = UNPLACED) {
  const d = String(description || '').toLowerCase();
  let best = none, at = Infinity;
  for (const [id, re] of WORDS) { const i = d.search(re); if (i >= 0 && i < at) { best = id; at = i; } }
  return best;
}
// a word of the description begins with these words
const begins = (w) => new RegExp('(?<![\\p{L}\\p{N}])' + w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'u');
// whether anything in the description says a room, among the standard ones or a business's own words
export function saysRoom(description, own) {
  const d = String(description || '').toLowerCase();
  if (!own) return WORDS.some(([, re]) => re.test(d));
  return own.some((r) => r.words.some((w) => begins(w).test(d)));
}
// with a business's own rooms: the earliest of their words decides, a tie goes to the room listed first, no word means the last room
export function ownRoom(description, rooms) {
  // a list from the person's layout has no words: the usual room, found by its name or, when renamed, by its place
  if (rooms[0].usual) {
    // a place counts only when the file says a room: whom nothing places is not seated by position
    const s = suggestRoom(description), at = rooms.find((r) => r.name.toLowerCase() === ROOMS[s].name.toLowerCase())
      || (suggestRoom(description, null) ? rooms.find((r) => r.id === s) : null);
    return (at || rooms.at(-1)).id;
  }
  const d = String(description || '').toLowerCase();
  let best = rooms.at(-1).id, at = Infinity;
  for (const r of rooms) for (const w of r.words) {
    const i = d.search(begins(w));
    if (i >= 0 && i < at) { best = r.id; at = i; }
  }
  return best;
}
import { layout } from './layout.mjs';
// the four places beside the front desk fill first, so a small office stays joined up
const ORDER = [[-1, 0], [0, -1], [1, 0], [0, 1], [-1, -1], [1, -1], [-1, 1], [1, 1]];
const FLOOR_APART = 18; // places between the middles of two floors drawn side by side
// Any other set of rooms, one for each kind of agent: rooms: [{ id, name, color, people, raised }] in the order they came.
// The nine standard ones keep their own places. Further floors stand beside the first, joined desk to desk.
export function plan(rooms) {
  const made = layout(rooms.map((r) => ({ ...r, home: r.home || ROOMS[r.id]?.home })));
  const right = (f) => ([x, y]) => [x + f * FLOOR_APART, y];
  const paths = made.floors.flatMap((f, i) => f.paths.map((p) => p.map(right(i))));
  for (let i = 1; i < made.floors.length; i++) paths.push([right(i - 1)([0, 0]), right(i)([0, 0])]);
  return { rooms: made.offices.map((o) => ({ ...o, gx: o.gx + o.floor * FLOOR_APART })), paths };
}
export function place(ids) {
  const list = Object.keys(ROOMS).filter((id) => ids.includes(id));
  // the raised room and its stairs need the lead room at the top, which needs five other rooms
  const raised = list.includes('audit') && list.length >= 6 && list.includes('lead');
  const ground = list.filter((id) => !(raised && id === 'audit'));
  const free = ORDER.slice(0, ground.length).map(String), out = new Map();
  for (const id of ground) { const i = free.indexOf(String(ROOMS[id].home)); if (i >= 0) out.set(id, free.splice(i, 1)[0]); }
  for (const id of ground) if (!out.has(id)) out.set(id, free.shift());
  return list.map((id) => { const [gx, gy] = raised && id === 'audit' ? ROOMS.audit.home : out.get(id).split(',').map(Number); return { id, name: ROOMS[id].name, color: ROOMS[id].color, gx, gy, raised: raised && id === 'audit' }; });
}
