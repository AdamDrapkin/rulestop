# Read first pack

An agent changes something before it has read the file that says how. You name the file and what it covers, and a
covered change waits until that file has been opened in the session.

## An example
With `docs/style.md` named for `src/`, an edit under `src/` before the file was opened is answered:

> Action stopped: read-first/not-read: docs/style.md has not been opened in this session. What to do: Read
> docs/style.md, then make the change again, as a call of its own.

## Switch on
From your project folder ([`$R` is set as shown here](../../docs/turn-off.md#run-a-command-yourself)):

`python3 "$R/scripts/setup.py" --pack read-first --mode stop`

Without `--mode stop` it starts on `warn`: you see a note, the change is made. Switch off, yourself:
`python3 "$R/scripts/setup.py" --pack-off read-first`.

It does nothing until you name a file. Add the list under `"read-first"` in `.rulestop/packs.json`; the agent is
refused that file.

```json
"read-first": {"on": true, "mode": "stop", "files": [
  {"read": "docs/style.md", "paths": ["src/"]},
  {"read": "docs/writing-mail.md", "tools": "^mcp__.*send"}
]}
```

- `paths`: folders, files or patterns, from the project folder (`./src/` and the full path of `src` mean `src` too). With
  neither `paths` nor `tools`, every change in the project. A path that holds nothing now, or lies outside the project,
  is said once in the session.
- `tools`: a pattern for tool names. A command that only reads is let through.

## How it knows a file was read
It counts Claude Code's Read call on that file (one that starts past the last line does not count), or a shell line that
only shows it: `cat`, `head`, `tail`, `less`, `more`, `bat`, `nl`, with `cd` if needed, joined by `;`, `&&` or a new line.

A command that shows nothing does not count. A line that does anything else no longer counts either, even where the
file would have been shown: a pipe, a redirect (other
than `2>/dev/null`), `||`, `$( )`, brackets, a comment, another command such as `ls && cat …`, a file in the line that
is not there, or `head`/`tail` with a zero count or an option that is not a count. Read the file as a call of its own.

The read is kept in `.rulestop/state/` for the session, separately for each helper agent where the tool says which
helper is calling. It counts from the next call on. If the file's content changes, by anyone, it has to be read again.

A covered change also waits when a connected tool that writes makes it and names the file as `path`, `file_path`,
`filePath` or `destination`.

## The named file itself
Writing, moving or removing a named file (or removing or moving its folder) waits for the read too.

## A file that is gone
If it is not there, or a folder is named, it is said once, it is never taken for read, and nothing waits for it.

## It cannot see
- Whether the file was understood, or how much of it was shown: one line counts.
- A summary of the conversation: what was read before still counts after it.
- A change made by a script or a program the command runs, or by `git` (apply, rm and mv are seen; checkout, restore and
  others are not), or by `find -delete`, `xargs`, `tar` or `unzip`. So these can also take a named file away unread.
- A Read call that then fails or that you turn down still counts.
- A line that only shows the file but is refused by another check still counts.
- A read through another program (`grep`, an editor, a connected tool). In a tool whose file reads are not handed to
  the check, only the shell commands above count. Tried in no tool but with made-up input.
