# Web pages pack

<img src="../../docs/gifs/web-pages.gif" width="480" alt="Claude is asked to add a review to the home page and writes a made-up quote into index.html. The change is stopped: web-pages/fact, the quote is not in your facts file.">

<sub>Real output, replayed. The business is made up. The request, the page and the review are written for the picture. Waits are cut.</sub>

For anyone who has a coding agent build a site.

Switch on, from your project folder: `python3 "$R/scripts/setup.py" --pack web-pages` ([`$R` is set as shown here](../../docs/turn-off.md#run-a-command-yourself)).
It starts on `warn`: you see a note, the write or the deploy goes on. To stop it instead: `--pack web-pages --mode stop`.
Switch off, yourself: `python3 "$R/scripts/setup.py" --pack-off web-pages`.

## Tell it what is true
Name a facts file and your preview folders in `.rulestop/packs.json`, in your own editor:

```json
"web-pages": {"on": true, "mode": "warn", "facts": "facts.txt", "preview_folders": ["previews"]}
```

The facts file holds one fact per line, such as `rating 4.8 from 212 reviews`, `in business since 1998` or `web page price $70`.
Before you write it: licence numbers often sit in a badge or certificate picture, so open each one. A term (who hosts,
what is included, what it costs) is a fact once the owner has said it. "Not checked" names the public register that was
tried, or says there is none.

## A fact sheet before any design
Make it from every message, attachment, picture in an e-mail signature and form, before the first design. One line a
fact: `the fact | who said it | when | confirmed or open`, such as `licence # HX-00000 | the owner, call | 2026-03-02 | open`.
Only the first part backs a claim. Off until you list it: `"also": ["open"]` says once a session when a page file is
written that uses a line still open.

## Which skills and guides apply
Off until you list them: `"guides": ["brand-guide", "page-copy"]`. Before a page file changes, the agent writes one line
each in `guides.md`: `brand-guide: used` or `brand-guide: left out, there is no brand yet`. Without it you are told once a
session; on `stop` the write is refused. It cannot tell whether a guide was read, and a page a shell command writes is not
held for this.

## Four more checks, each off until you list it
`"also": ["badge", "privacy", "notfound", "share"]` (with `"open"` from the fact sheet). Take a name out to switch that
one off alone. `badge`: the same badge or logo picture twice on one page (a logo at the top and again in the foot is let
through). At a deploy: `privacy`, no privacy page linked in the foot; `notfound`, no page of your own for a wrong
address; `share`, a page whose head has no title, description or share picture. A foot or a head built in code that is
not read here is not judged.

## Three more, listed the same way
`"also": ["terms", "logo", "crawlers"]`. A note from them carries the name of the check it belongs with: `privacy`,
`badge` or `noindex`.

- `terms`: at a deploy, no terms page linked in the foot. Judged as `privacy` is.
- `logo`: a picture with `logo` in its name that is already there is about to get other bytes, by a write or by a command
  (`cp`, `mv`, `>`, `sed -i`, ImageMagick, `sips`, `curl -o` and the like). A new name, a copy of the same file, and
  copies in `dist`, `build` or `out` pass. A logo under another name, or changed by a script, is not seen. When you handed
  over a new logo yourself, the note is expected.
- `crawlers`: at a deploy, a `robots.txt` that keeps Googlebot, Bingbot or a crawler for AI answers (OAI-SearchBot,
  ChatGPT-User, Claude-SearchBot, Claude-User, PerplexityBot, Perplexity-User) from the whole site. Keeping out the ones
  that only gather training text is your choice and is let through. A `robots.txt` made by code, and a block set at the
  host, are not read. Letting them in is no promise that a search or an answer will name you.
  This list of names may be out of date: those of OpenAI, Google, Microsoft and Perplexity were not checked against
  those companies' own pages.

## A site folder that is checked by itself
Off until you name a folder:

```json
"web-pages": {"on": true, "mode": "warn", "site_folders": ["site"], "build": "npm run build"}
```

- **At each edit** of a page in it: placeholders and pictures as above, and each link inside the site must lead to a file
  that is there. A dead link is only said at that moment, also on `stop`, since the page it leads to may be written next.
- **When the answer ends**, the pages this session changed are read once more as they now are. What is still wrong is
  told to you, or on `stop` sent back to the agent. Only what was not there before the first change is said, and once
  until something changes.
- **The build** runs then too, and only if a file in the folder was changed. No `"build"` means this part is off. It has 9
  seconds at most: a longer one is stopped, you are told that it is not known whether the site builds, and it is not
  started again in that session. A build stopped halfway can leave half its output.

The build command runs only after your yes on this computer, also when you typed it yourself, because a cloned or pulled
project can bring one: `python3 "$R/scripts/setup.py" --approve-command`. The yes is for that exact text. What
`npm run build` starts is written in the project, and a pull can change that without a new question.

## Stamp a page that was looked at
Off until you name a proof file, in a folder of its own:

```json
"web-pages": {"on": true, "mode": "warn", "proof": "proof/ready.json"}
```

The agent puts the evidence beside it (a report, pictures, a film of the page being scrolled) and lists it there:
`{"evidence": ["walk.txt", "phone.png", "scroll.webm"]}`. Then it runs, from your project folder:

```
python3 "$R/packs/web-pages/proof.py" stamp
```

It refuses while a listed file is missing, empty or older than the last change of the page, and when all of them are
byte for byte those of an earlier page. The stamp holds a fingerprint of the page's source and of each file. At a
deploy, a missing stamp, or one that a later change made void, is named (on `stop`, the deploy is refused).

The source is the whole project, without the proof file's folder, `.git`, `.rulestop`, `.claude`, `node_modules`,
build output (`dist`, `build`, `out`, `_site`, `.next` and the like) and `.md` files in the top folder. To name it
yourself: `"source": ["src", "public", "index.html"]`. More than 2000 files, 100 MB of source, 300 MB of evidence or
4 seconds, or a link to a folder, ends in "not read", never in a pass.

## Walk a built page as a phone would
Optional, and nothing runs it for you. It needs Node and Playwright, neither of which this pack installs. From your project folder:

```bash
node "$R/packs/web-pages/phonewalk.mjs" dist
```

Give it the folder your build writes, or a local address such as `http://localhost:3000`. At 390 and 360 wide, in Chromium and, when
it is there, WebKit (the engine of iPhone browsers), it scrolls each page, taps links, buttons and menus, turns the phone and
enlarges the text by half. Where WebKit is missing and nothing is found, it ends NOT CHECKED. It names, each with a picture and the place in the page:

- anything wider than the screen, words under 16 px in a paragraph or list, and text that is cut off
- a tap target under 44 px (a link inside a sentence is let through)
- a tap that does nothing, and a layer that opens and cannot be closed
- something fixed that covers content, or most of the screen
- a jump while loading (Chromium only), an error in the console, a picture that did not load

It ends 0 when it found nothing, 1 when it found something, and 2 as **NOT CHECKED**: no Playwright, no browser, or a page that
did not load. Then it prints the install command, and whether to run it is your choice. Pictures and `report.json` go to a new
temporary folder, or to `--out`. It asks nothing outside the site, sends only GET and HEAD, and does not tap links or buttons
that look like log out, delete or unsubscribe. A button with another name that changes data through a plain GET would be tapped.

**It cannot see:** how the page looks, a real phone, the keyboard, what happens behind a sign-in, a tap whose only effect is
sound, the clipboard or a canvas, or a control that another thing covers so fully that a finger cannot reach it (it is skipped).

`phonewalk_count.py` is for developers of the walk: it runs it on the made-up pages in `phonewalk_pages/` and counts what
it found, missed and wrongly reported.

## It names
When a page file is written, and again for the whole site when a deploy is asked for:

- An unfilled placeholder where a visitor reads it: `{{name}}`, lorem ipsum, TODO, "your text here", or `[Your Name]` and other words in square brackets that start with
  your, insert, client, customer, business or company.
- A review, rating, star count, customer number, year in business, licence number or price that your facts file does not hold, also a `ratingValue` or a review count told to search
  engines in structured data. With no facts file it says once that it cannot tell.
- A page in a preview folder with no "do not index" mark, and, at a deploy, that mark still on any other page.
- A picture with no description. `alt=""` marks a decoration and is let through.
- At a deploy, with a proof file named: no stamp for the page as it is now.

A write is named only for what it adds.

## It cannot see
- A page a shell command wrote is read right after it, and only said: nothing is undone. It is seen in the folders the command names. A page written further down, under a name built from a variable, by a script or `git` into another folder, or over 400 KB is read only at a deploy; so is build output (`dist`, `build`, `out`, what git ignores).
- Text that comes from a database, a content service, a translation file or a plain `.js` or `.ts` file. Nothing is rendered.
- Folders named `templates`, `tests`, `examples` and the like, and Markdown outside `markdown_folders`.
- A placeholder in a `.vue`, `.jsx`, `.astro` or template page written as one lowercase word in double braces: it looks like code.
- Claims in other words ("top rated", "trusted by many", a price written out, a phone number or an award), claims inside a picture, and other languages.
- A figure counts as backed when a line about the same thing holds it, even if the line means something else. A quote is checked only on a page that speaks of reviews or testimonials.
- Whether the facts file is right. The agent is refused when it writes to the file you named, and told to ask you; a program it runs that changes it is put back when the command names the file, and otherwise only said.
- A deploy run by a script, `make`, a push that a host picks up, or a website's button. More than 600 pages, or files over 400 KB.
- A "do not index" header set in a host's own settings.

And for a named site folder:

- Links are read in plain `.html` and `.htm` pages only. Links in Markdown, `.jsx`, `.vue`, `.astro` and the like, in a page
  with template marks or front matter, or in one with a `<base>` address, are not judged.
- Links to other sites are not tried. Neither are the addresses of pictures, style sheets and scripts.
- Where a host's rules file or a server in the project may answer an address, the link passes. So does one that only a
  script on the page speaks of, and one whose letters differ in case on a disk that does not tell them apart.
- A page left behind when another page, or a place on it, was taken away: only pages this session changed are read.
- A file a shell command or a script changed does not start the look at the end or the build. The page itself is read
  after the command, as said above.
- A helper agent's end. Its edits are looked at when the main answer ends, if the tool gives both the same session.

And for the stamp:

- Whether a report is true, whether a picture is of this page, or whether anyone looked. A made-up report, or an old one
  with one letter changed, is stamped.
- What must be in the evidence. The agent writes the proof file, so it can list one thin file and leave the rest out.
- Old evidence with only some files remade: the command says which are unchanged, and stamps.
- Old evidence never stamped before, with its date set forward.
- A change in what is left out: a hand edit of the build output, or a page put into the proof file's folder.
- A file taken away after the evidence and before the stamp: it leaves no date behind. After the stamp it voids it.
- A command that changes the page and deploys in one line: the page is read before it runs. A deploy it does not
- Pages that git leaves out of the project are not looked at in every case.
  recognise is not asked about.
- A program the agent runs that rewrites `.rulestop/` without naming it. The record of stamps is there; a copy on
  another computer has none, so it is stamped again there.

Settings: `.rulestop/packs.json`.
