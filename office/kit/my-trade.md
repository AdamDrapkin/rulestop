# My trade

## What it is and where it goes
A business file that names the office and its rooms in the words of your trade, for one that has no example. It goes in `<project>/.office/business.json`. The page follows within a few seconds.

## Read first
"Fit it to your business" in the README, `examples/plumbing.json`, and the header of each of your agent files.

## The prompt to paste
> Write a business file for my office. Read kit/my-trade.md first.
> 1. Take the words from my own files and from me, never from what you suppose my trade does. Ask me up to three questions.
> 2. Show me the rooms and who sits where. Stop. Wait for my yes.
> 3. Write `.office/business.json`. If there is one, show me the difference and ask. No customer's name, no key.
> 4. Run `node bin/kit-check.mjs <my project> trade` and show me what it says.

## The materials
`name`; `rooms`, up to nine, each with a `name` of at most 24 letters and a list of `words` (the last room takes whoever matches none); `agents`, one name to one room; `panels`, true or false; `seats`, 1 to 200. Every part may be left out. A filled example, for a flower shop:

```json
{
  "name": "Flower shop",
  "rooms": [
    { "name": "Front desk" },
    { "name": "Orders", "words": ["order", "delivery"] },
    { "name": "Money", "words": ["invoice", "book"] },
    { "name": "Back room" }
  ],
  "panels": { "done": true },
  "seats": 12
}
```

## The check
`node bin/kit-check.mjs <project> trade` says "pass", or each thing wrong: a value the office cannot use, an agent or room that does not exist, or something that looks like a key.
