// Cloud sessions in the office: how one is drawn. There is no documented way for a local program to list them, so whoever
// starts one writes it down with skill/office/cloud.mjs, and the office reads only that file (cloudfile.mjs). The browser
// loads this file through floor.mjs, so it loads nothing that reads the disk.
// drawn at the head's own origin: the small cloud beside it, and a senior's crown on it
const cloudMark = (x, y) => `<g class="cloudmark" role="img" aria-label="In the cloud" transform="translate(${x},${y}) scale(.8)"><g class="puff"><path d="M-13,5 a6,6 0 0 1 2,-11.5 a8.5,8.5 0 0 1 16,-2 a7,7 0 0 1 8,13.5 z" fill="#f4f7ff" stroke="#6f7fae" stroke-width="1.6" stroke-linejoin="round"/></g></g>`;
const CROWN = '<g class="crown" role="img" aria-label="Senior" transform="translate(0,-2.4) scale(.72)"><path d="M-8,-7.5 L-9.6,-17.5 L-4.6,-12.5 L0,-19.5 L4.6,-12.5 L9.6,-17.5 L8,-7.5 Z" fill="#ffc61a" stroke="#4f3405" stroke-width="1.3" stroke-linejoin="round"/><path d="M-7,-10 H7" stroke="#fff3bd" stroke-width="1.2"/></g>';
export const cloudHead = (senior) => `<g transform="translate(0,-38)">${senior ? CROWN : ''}${cloudMark(21, 2)}</g>`;
export const CSS = '#scene .incloud :is(.ppl,.arms){opacity:.7;filter:saturate(.55) brightness(1.12) drop-shadow(0 0 2.5px #eef3ff)}'
  + '#scene .cloudmark{pointer-events:none}#scene .cloudmark .puff{animation:drift 4.5s ease-in-out infinite alternate}@keyframes drift{from{transform:translate(-3px,0)}to{transform:translate(3px,-2px)}}'
  + '@media (prefers-reduced-motion:reduce){#scene .cloudmark .puff{animation:none}}';
