// What a person says they work on, turned into cards to suggest. Names and kinds only: a card starts empty.
const TRADES = {
  trade: { name: 'A trade', words: /plumb|pipe|boiler|heat|electric|roof|build|construct|install|repair|paint|landscap|garden|clean|carpent|contractor|hvac/i, cards: [['Jobs', 'states'], ['Coming up', 'dates'], ['Quotes to send', 'states'], ['Money owed to me', 'figure'], ['Parts to order', 'list']] },
  shop: { name: 'A shop', words: /shop|store|sell|retail|e-?commerce|etsy|candle|parcel/i, cards: [['Orders to send', 'states'], ['Deliveries due', 'dates'], ['Running low', 'list'], ['Orders this week', 'figure'], ['Customers to answer', 'states']] },
  software: { name: 'Software', words: /software|\bapps?\b|code|develop|website|\bweb\b|saas|program/i, cards: [['Tasks', 'states'], ['Bugs', 'states'], ['Releases', 'dates'], ['Waiting on review', 'list'], ['Users', 'figure']] },
  law: { name: 'A law office', words: /\blaw|legal|attorney|solicitor|paralegal/i, cards: [['Matters', 'states'], ['Deadlines', 'dates'], ['Waiting on a client', 'list'], ['Unpaid bills', 'figure'], ['Calls to return', 'states']] },
  other: { name: 'Something else', words: /$^/, cards: [['To do', 'states'], ['Coming up', 'dates'], ['Notes', 'list'], ['A number I watch', 'figure']] },
};
// "we build an app" is software, not building: the narrower words are tried first
const FIRST = ['software', 'law', 'trade', 'shop'];
export const trades = () => Object.entries(TRADES).map(([id, t]) => [id, t.name]);
export function suggest({ work, kind } = {}) {
  const words = typeof work === 'string' ? work : '';
  const id = typeof kind === 'string' && Object.hasOwn(TRADES, kind) ? kind : FIRST.find((k) => TRADES[k].words.test(words)) || 'other';
  return { kind: id, cards: TRADES[id].cards.map(([name, k], i) => ({ name, kind: k, on: i < 3 })) };
}
