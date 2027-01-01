---
name: page-walk-review
description: Review a built page as a person scrolling it, to find what mechanical checks miss. Use when a build is finished and before anyone is told the page is ready. Not after a small edit.
---

A tool that passes is not "looked at": checkers read code and still pictures, and do not use the page.

## 1. Film and pictures
First run, from the project's folder: `node "${CLAUDE_PLUGIN_ROOT}/skills/page-walk-review/scripts/look.mjs" <folder of built pages | http://localhost...> [--shots <folder>]`
It prints what a browser can measure, one line a fault, and with `--shots` saves the loading screens, scroll frames
and widths. Where `${CLAUDE_PLUGIN_ROOT}` is not filled in (Codex), it is the folder two levels above this file.
It does not see how the page looks, motion, a real phone, the keyboard, or what opens on a press; those
are yours, below. It follows links, so give it no running app where opening a link changes something.

Serve the built page and open it in a headless browser. Start the recorder first, then scroll: all the way down and
back up, at a desktop and a phone width. Look at frames next to each other (at least one for every fifth of a screen);
a still never shows a jump. Also take pictures of:
- the first screen while it loads, each pop-up and menu opened, and the last frame of each moving picture at rest
- a control pressed on arrival, and the same after you press it; let a scroll settle before comparing two pictures
- the page pulled past the top and past the foot
- one width at several window heights (a phone's address bar folding), and a control you moved, after the change
- widths 320, 360, 390, 430, 768, 820 and 1024

Open every outside link and read the business name on what opens. Note pictures that did not load and failed
requests first: those are faults already. After any edit, however small, take the pictures again.

By hand: keyboard only, where the focus is, 200% zoom, and reduced motion. A passing accessibility tool does not do
this, and never write "compliant".

Look for these as well:
- the business's real logo unchanged, and words readable on what is behind them
- scrolling up works as scrolling down does, and a press brings its result into view
- found by search and AI answers: search engines let in, the name, place and service in words. Promise nothing
- everything asked for is on the page: list the requests and tick each one before the page is shown

## 2. The look
One fresh helper, given the frames and the copy and nothing on what to expect or why it was built so. Ask it openly
"what looks wrong?". For each section: what it sees (frame
numbers), what is wrong and why, what it would change, what must not be touched. It looks for:
- anything that moves against the scroll, or jumps where it should glide
- a box or label that is up too briefly to read (under three frames on desktop, two on a phone)
- scrolling where nothing on the screen changes; flashes and shifts while loading
- a picture that does not show what the words beside it say, or is repeated
- a box that covers the thing it names, or text that runs out of its card or is cut off
- a section far plainer than the rest; buttons of more than one shape
- on a phone: a cramped first screen, a heading already read that crowds out the step, the main promise late or small
- a tab icon that is not the page's mark; an incomplete footer; no not-found page; a gap or stray band at the bottom

## 3. The read
A second fresh helper, told only who it is and what just happened to it, given the frames and nothing else. Would it
act? Where would it have left? What made it believe? Tell it how far apart the frames are.

## 4. One list
Set both side by side: both agree, one only, or they differ and which you take. Check each change against the
project's rules before it goes on the list. Report what was found, changed, left, and asked for but not on the page.

## It cannot see
Headless frames are not a phone: smoothness, shaking, the phone browser's own bars and a long press need a real
device or a simulator. Say **Not checked** for those. A fault the person found on their own device is "changed, not proven" until
it has been made to show and then seen gone.
