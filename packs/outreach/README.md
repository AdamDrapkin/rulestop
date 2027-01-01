# Outreach pack

<img src="../../docs/gifs/outreach.gif" width="480" alt="Claude is asked to tell Sam about the new prices and calls a send tool. The message is stopped: outreach/opt-out, it gives no way to stop getting messages; ask the person whether this is a known contact.">

<sub>Real output, replayed. The business is made up. The request and the send are written for the picture. Sam is made up, and nothing was sent. Waits are cut.</sub>

Switch on, from your project folder: `python3 "$R/scripts/setup.py" --pack outreach` ([`$R` is set as shown here](../../docs/turn-off.md#run-a-command-yourself)).
It starts on `warn`: you see a note, the message goes. To stop such messages: `--pack outreach --mode stop`.
Switch off, yourself: `python3 "$R/scripts/setup.py" --pack-off outreach`. The agent is refused switching it off, or changing your list of known contacts or the log.

It sends nothing itself.

## People you already deal with
**No do-not-contact list is read**, also not one that lies there from before, such as `.rulestop/do-not-contact.txt`.
Before a message goes, check yourself that the person has not asked you to stop.

`.rulestop/known-contacts.txt`, one per line: an email address, a phone number, or `@domain`. A message whose every recipient is on it is not asked for a way to opt out. One stranger among them and it is. This list is read, not searched: after ` #` nothing counts, and only the first address of a line does. The other checks still read it. You write the file; the agent is refused. Git ignores it and the pack's log, which hold people's addresses; a copy already committed stays tracked.
In a linked work copy (git worktree) both copies write one log of sends.

## It names
A message with no way to opt out (replies, `#channels`, Slack channel IDs and your known contacts are let off; every other message is treated as outreach), an unfilled placeholder,
the same message to the same person twice, and more recipients in a day than `per_day` (20 at the start). A connector
that runs other tools for the agent is looked into, and each send inside it is checked.

A way to opt out is one of `opt_out_words`, from the start of a word. One that ends in "stop" counts only when "stop" ends its sentence, or is followed by writing, emailing, messaging, contacting or "at any time". In doubt it does not count: "want me to stop by on Tuesday?" is a visit, and "tell me to stop and I will" is asked about too. "Want me to stop?" and "like me to stop" asked as a question do not count either. Write "Reply STOP to opt out."

## How a call is read
A connected tool may call its fields anything, so the pack does not wait to know the name (an address under a support, help, bounce or feedback name is nobody the message goes to):

- An email address, or a number starting with `+`, that stands alone in a field is a recipient. Fields naming a sender, a message, a thread or an account are left out.
- Every text with a space in it is read as words, and every text under `subject`, `body`, `text`, `message`, `content` or `html`.
- A mail carried whole under `raw` (base64) is opened. A part of it that is itself encoded is not.

So it sometimes asks where nothing was wrong: a support address in an unknown field counts as a stranger, and a long title can be asked for a way to opt out.

## Mail from the shell
`mail`, `mailx`, `sendmail`, `msmtp`, `mutt`, `swaks` and `curl --mail-rcpt` get the same checks, also inside a script that can be opened. `sendmail` and `msmtp` have their `To:`, `Cc:` and `Bcc:` lines read whatever their flags are. The words are read from the subject, a here-document, an input file, or an `echo`, `printf` or `cat` piped in. Put your own addresses in `"own_addresses"` and a mail to only those passes.

## A second pass
Off at the start. With `"second_pass": true` and the pack set to stop, a message goes only after a pass on exactly these recipients and these words:

```json
"outreach": {"on": true, "mode": "stop", "second_pass": true, "own_addresses": ["me@example.com"]}
```

When the pack is set to stop (on `warn`, the setting it starts on, it goes through with a note), the first try is refused and names a command:

> Message stopped: outreach/second-pass: no second pass is recorded for this recipient and these words. What to do: Have somebody else read them, then they run: python3 ".../packs/outreach/passed.py" 1a2b3c4d5e6f7a8b . Send the same words again.

The command shows the recipient and words and records a fingerprint of them. A changed word or recipient needs a new pass, and for a connected tool so does any other change to the call, a date or an id too. A send call that carries no words (a draft sent by its number) is refused. Until it is passed, the waiting message is kept in `.rulestop/state/`, which git ignores.

**It cannot prove who ran the command.** The agent that wrote the message can run the pass itself. It makes a second look a step that has to be taken, not a proof that somebody else took it. Attachments are not part of the fingerprint.

## A second reader
Off at the start. With `"second_reader": true` and the pack set to stop, a message goes only after **another helper than the one that sends it** has noted that it read exactly this message. It is the stricter form of the second pass, and stands in for it when both are on.

```json
"outreach": {"on": true, "mode": "stop", "second_reader": true}
```

When the pack is set to stop, the first try is refused and names two commands for the other helper: one shows the message (`passed.py --show 1a2b3c4d5e6f7a8b`), one notes that it was read. The second is refused to the helper that wants to send, and to one that has not had the message shown to it first. Then the same call goes through. A changed word, recipient or any other field of the call makes the note void.

Who acts is taken from the tool. Claude Code names the helper in each of a helper's calls; the main agent and each helper count as different ones, and so does another session. **The other tools do not tell the check which helper acts. There it says so and refuses**, and does not guess: you send the message yourself, or use the second pass above. Tried with made-up input, not in a real session.

A mail from the shell is taken only where its words can be read: in the command, or in one file it names. With a variable, another program's output or a script it is refused when the pack is set to stop, and noted on `warn`.

What it does not prove:
- That the second reader was right, or read with care. It shows that another helper was shown the text and then asked to run the second command, and that the command ran; the check does not see who ran it.
- That the two think differently. They may be the same model, and the sender may have written the reader's order ("just pass it").
- What an attachment holds. Its name is covered, its content is not.
- That you read it. A pass you give in your own terminal is not seen by the check and does not count.

## It cannot see
- A recipient the command does not show (`mail "$(cat who.txt)"`, `xargs mail`): with a second pass or a second reader
  on it is refused when the pack is set to stop, without them it is not checked.
- A program's own code that sends, except Python's `smtplib` in a here-document, a script file or a one-line `python3 -c`, with the address written in the code (not read: a mail service's API, `python3 -c` over several lines, a here-document that reaches `python3` through a pipe; a send to a mail server on this computer may not be read; of a one-word text only the recipient is checked), `curl` posting to such a service, a script that cannot be opened, a mail program not named above, or a connected tool without send, reply or forward in the name (`send_tools`).
- Words it cannot read from the command: an editor, a variable, another program's output. Those mails get the recipient checks only, and with a second pass on they are refused.
- Whether a send succeeded: a call that then failed is still counted. A message goes into the log when no check of
  Rulestop's stops the call. One you are asked about and say no to, or one the tool or another plugin then refuses, is
  in the log too, and the same words to the same person are named as sent twice. A mail to only your own addresses is not logged.
- Sends from before it was switched on, or from another computer. Its log is `.rulestop/outreach-log.tsv` in this project.
- People behind a list, a group or an ID instead of an address. A message that is nearly the same, not the same.
- Opt-out wording it does not know (`opt_out_words`). Whether the law where you write asks for more.
- A send it takes for a try or a template is not judged.

Settings: `.rulestop/packs.json`.
