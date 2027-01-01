# My music

## What it is and where it goes
One piece that plays quietly in a loop. It goes in `<project>/.office/music/`, with `from.txt` saying where it came from. No music comes with the office. Reload the page after adding it, then press "Music off" to turn it on.

## Read first
This page, and the terms of wherever the music comes from.

## The prompt to paste
> Give my office its music. Read kit/my-music.md first.
> 1. Ask me where it should come from: a file I own, a free one, or my ElevenLabs account.
> 2. For a free one, show me its licence and the page you read it on, and wait for my yes before you download it.
> 3. For ElevenLabs, help me connect as in kit/my-voices.md, show me the price it gives before anything is made, stop, and wait for my yes. Never write a key in a file.
> 4. Put the one file in `.office/music/` and write its line in `from.txt`.
> 5. Run `node bin/kit-check.mjs <my project> music` and show me what it says.

## The materials
One mp3, wav or ogg file, at most 20 MB. A piece that ends the way it begins loops without a bump. `from.txt` is plain text with a line that holds the file's name. A filled example, for a file called `calm.mp3`:

```text
calm.mp3: recorded by me, December 2026. I may use it as I like.
```

### ElevenLabs (your own account, optional)
Looked up on 2026-12-22. Their music is cleared for most commercial uses, depending on the plan, and the music API is for paid subscribers ([source](https://elevenlabs.io/docs/overview/capabilities/music), [terms](https://elevenlabs.io/music-terms)).

### Music the maker used
Three instrumental pieces made with ElevenLabs, in one tempo and key so that one could follow another. None is included.

- morning: a quiet start of the day
- tavern: the evening
- night: late and still

## The check
`node bin/kit-check.mjs <project> music` says "pass", or each thing wrong: no file, the wrong kind, too large, a link that leads outside, a second file, or no line in `from.txt`. It cannot hear the piece or read its licence.
