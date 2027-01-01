# My voices

## What it is and where it goes
A short line spoken when a job finishes, or when your main session needs you. It goes in `<project>/.office/voices/`: `lines.json`, and any recordings beside it. No voice comes with the office. Reload the page after the first time, then press "Sound off" to turn it on. A browser may hold sound back after a reload until you click the page.

## Read first
This page, the header of each agent file in `.claude/agents` (for the names), and `.office/business.json` if there is one.

## The prompt to paste
> Give my office its voices. Read kit/my-voices.md first.
> 1. Ask me which I want: my computer's own voice, which is free, or my ElevenLabs account.
> 2. Write `.office/voices/lines.json` with a new line for the agents I name, from my own words for the work. No customer's name, no key.
> 3. Run `node bin/kit-check.mjs <my project> voices`. For the computer's own voice you are done.
> 4. For ElevenLabs, help me connect (see "ElevenLabs" below). Never write a key in a file or show it.
> 5. For each speaker, describe a voice. Let me pick one from my account.
> 6. Count the letters in all the lines and show me the price in credits. Stop. Wait for my yes. Make nothing before it.
> 7. Make one line and let me listen. Then make the rest into `.office/voices/`, name each in `lines.json`, and run the check again.

## The materials
One object. Each key is an agent's name, or `main` for your main session. An agent has `"finished"`; only `main` has `"needsYou"`, because only your main session asks you things. A value is the words, or `{ "say": "...", "sound": "file.mp3" }`. Words: at most 120 letters. Recordings: mp3, wav or ogg, at most 2 MB, in the same folder, named without a path. A line is spoken once; two are never spoken at once. Jobs that had finished before you turned sound on are not spoken.

A filled example:

```json
{
  "main": { "needsYou": "I have a question for you." },
  "bookkeeper": { "finished": "The books are done." }
}
```

The free way speaks with the voices already on your computer.

### ElevenLabs (your own account, optional)
Looked up on 2026-12-22; prices and terms change, so open the link before you pay.

- Connect Claude Code: `claude mcp add --transport http elevenlabs https://api.elevenlabs.io/v1/mcp`, then `/mcp` and sign in. No key is copied ([source](https://elevenlabs.io/docs/eleven-agents/operate/architect/external-assistants)). For Codex, the same page adds their plugin: `codex plugin marketplace add elevenlabs/plugin`, `codex plugin add elevenlabs@elevenlabs`, `codex mcp login elevenlabs`.
- If you use an API key instead, it can be limited to the endpoints you choose and given a credit limit; keep it secret ([source](https://elevenlabs.io/docs/api-reference/authentication)). Allow speech only and set a limit.
- The free plan has no commercial licence; a business needs a paid plan ([source](https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform)).
- Voice Library voices do not work through the API on the free plan ([source](https://elevenlabs.io/docs/overview/capabilities/voices)).
- Text to speech: 1 credit a character. Free: 10,000 credits a month. Starter: $6 a month (first month $1), 30,000 credits, commercial licence ([source](https://elevenlabs.io/pricing)).

### Voices the maker used
Listed by ElevenLabs' own name and id, so you can look them up. Their recordings are not included. Whether each is still offered, or open to your plan, was not checked.

| ElevenLabs name | id | suits |
|---|---|---|
| Jack (documentary) | xPJ01HVyAnwIcYIyG50D | a calm, steady speaker |
| Alex (deep, relaxed) | 8Rau9Y3kCmIgWXDiZhEL | a low, unhurried one |
| Veda | NyWgWmqfYUKW3o1odamM | a bright, cheerful one |
| Ricky | x9G2ivoqdzPgvaOC8XUa | a gruff one |
| Lyra (youthful) | JITGcNVUYCbXs11jyXKa | a young, sweet one |
| Emily (soft storyteller) | shxiT2u2pmW8clQB3bvD | a soft one |
| Emma (wry) | dmWfLQZJq7wNPv9WmtiM | a brisk, dry one |
| Lyra | 4AgcviCJZTjIebe5INcE | a warm one |
| Zeko | NbwUXrHWHf4AU3TvmqfP | an eager, breathless one |
| Trinity | EtBr43MW0sMHh44Pdij6 | a crisp, exact one |
| Grandfather Joe | 0lp4RIz96WD1RUtvEu3Q | an old, formal one |

## The check
`node bin/kit-check.mjs <project> voices` says "pass", or each thing wrong: a line too long, a name no agent has, a line that can never be spoken, a missing file, or something that looks like a key. It cannot hear the recordings or tell whether a line names a customer.
