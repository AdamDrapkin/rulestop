// The owner's own figure, drawn like everyone else. Runs in the browser too, so it may import nothing but people.mjs.
import { standing } from './people.mjs';

// nothing chosen: one grey figure with no hair, so that it is clearly nobody in particular
const PLAIN = { skin: '#d3ccc0', style: 'bald', hair: '#9b968d', cloth: 'shirt', shirt: '#8f8b84' };
const colour = (v) => typeof v === 'string' && /^#[0-9a-f]{6}$/.test(v), word = (v) => typeof v === 'string' && /^[a-z]+$/.test(v);
const draw = (L) => `<g class="owner">${standing(0, 0, L, { clasp: true })
  // not one of the office's people: nothing that counts or moves them takes hold of it
  .replace(/^<g class="ppl"[^>]*? transform=/, '<g class="owner-body" transform=')}</g>`;

export function ownerFigure(look) {
  if (look && ['skin', 'hair', 'shirt'].every((k) => colour(look[k])) && word(look.style) && word(look.cloth)) {
    // a hairstyle that the drawing does not have cannot be drawn
    try { return draw({ skin: look.skin, style: look.style, hair: look.hair, cloth: look.cloth, shirt: look.shirt }); } catch {}
  }
  return draw(PLAIN);
}
