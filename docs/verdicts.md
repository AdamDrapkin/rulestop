# A verdict for every miss

One row for each thing [What Rulestop misses](limits.md) says is missed, with one of three words:
`mended` (it is stopped or asked now, and the named test shows it), `cannot` (no check of ours can do it, or only by
stopping ordinary work; the row says what you do instead) or `open` (it could be mended and is not yet).
A test holds the two pages together: a line changed or added there needs its row here.

The last column says whether a row was tried for real, not only read: on 25 December, on Linux, with made-up calls in
throwaway projects, on an earlier version of the code. "no" means it needs something we did not have, such as a paid
session, another system or a real host.

## Merge, push and deploy

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| A variable filled by another command | cannot | The value exists only when it runs. Do: Turn on the git hooks and keep deploy rights off this computer. | yes |
| or another program can still do it unseen | cannot | A hook sees the command, not what a program does inside. Do: Turn on the git hooks and protect main on the host. | yes |
| a deploy has no such second net | cannot | Git has no hook for a deploy. Do: Keep deploy keys off this computer or deploy only from the host. | yes |
| A script of your own counts as a deploy by its file name only | cannot | A script's purpose cannot be told from a name, and asking for every script stops ordinary work. Do: Put deploy in its file name or add your own check. | yes |
| or started through npm run, is not seen as a deploy | cannot | The commands inside are read; one that hides the deploy in its own code cannot be. Do: Name the script deploy or publish. | yes |
| A website's merge button is not seen | cannot | No call passes through the agent. Do: Require tests and review on the host. | no |
| an oddly named one is not seen as a deploy | cannot | Only the tool's name is shown, and it need not say what the tool does. Do: Name the tool in your own settings or keep it disconnected. | yes |
| PowerShell's own syntax can hide one | open | Read more written-out PowerShell forms; values built while running stay unseen. Big. | yes |

## Tests before a merge

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| Claude can change the tests and commit | cannot | A good change to a test and a cheating one look alike; you are asked about changed test files. Do: Read the changed tests and require tests on the host. | yes |
| one named only by a number or an address is refused | cannot | The code behind a number is not known without the network. Do: Switch to its branch and merge it by name. | yes |
| What the remote holds is known only as of the last fetch | cannot | A hook that fetches is slow and may hang. Do: Fetch before you merge. | yes |
| a branch whose name holds a space or a shell sign gets no named steps | open | Quote the branch name in the printed steps. Small. | yes |
| git's own hook prints the path to gate.sh once a check has run | cannot | The hook is a fallback and can only print what was saved. Do: Run a check once so the path is known. | no |
| a git hook added by an older version keeps the bare name | cannot | An installed hook is a file in your project that a new version does not rewrite unasked. Do: Add the git hooks again. | no |

## Settings a pull takes away

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| Not held: test_seconds | cannot | Left free on purpose: it refuses nothing. Do: Read the settings diff after a pull. | yes |
| log (what the log keeps, not what is refused) | cannot | Left free on purpose: it changes no refusal. Do: Read the settings diff after a pull. | yes |
| gate_not_asked (only notes that no reason was chosen) | cannot | Left free on purpose: it is only a note. Do: Read the settings diff after a pull. | yes |
| a pack's setting that names where its questions, notes, handover or archive go | open | Hold these paths like the other settings. Small. | yes |
| The git hooks you install read the file as it is in the folder | open | Let the git hooks read the held copy. Small to medium. | yes |
| An honest change by a teammate to what is held waits for your yes | cannot | An honest change and a harmful one look the same. Do: Run setup.py --accept-settings in your own terminal. | yes |
| In a folder without git, or with a change that is not committed | cannot | There is no earlier copy to compare with. Do: Use git and commit the settings. | yes |

## A second agent without checks

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| one that cannot be opened is not read | cannot | What cannot be opened cannot be read before it runs. Do: Keep permission questions on. | yes |
| some short or newer switches pass | open | Check each tool's switch list and add the missing ones. Medium. | yes |
| another tool's agent, OpenClaw's too, is not covered | open | Add each tool's command and switches. Big. | yes |
| We have not checked in each tool that the switch really drops the checks | open | Try each switch in each real tool. Big. | no |

## Programs the agent runs

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| running a file or make in the same line from a download | mended | `packs/safety/test_mend_archive.py::test_an_archive_unpacked_and_then_run_is_asked_about` | yes |
| pnpm install there | mended | `packs/safety/test_mend_keys.py::test_an_install_in_what_came_in_is_asked_about` | no, added since |
| a later command | open | Remember what was downloaded and ask when a later command runs it. Medium. | no, added since |
| a clone made with git -C | mended | `packs/safety/test_mend_keys.py::test_a_clone_made_with_git_dash_C_is_followed` | no, added since |
| a file copied out first | open | Follow copies within the same line. Medium. | yes |
| the line quoted after sh -c or bash -c | mended | `packs/safety/test_mend_keys.py::test_the_quoted_line_of_a_shell_is_judged_with_what_came_in` | no, added since |
| One that hides what it does can still get past | cannot | What a program puts together while it runs is not there to read. Do: Use a sandbox. | yes |
| a name or command put together while it runs | cannot | It is decided at run time. Do: Use a sandbox. | yes |
| a script fed to the shell through git show | open | Open the named file from git before judging; base64 text could be decoded too. Medium. | yes |
| brackets or a loop, or named only in another file | open | `cat x.sh \| bash` is read, `(cat x.sh) \| bash` is not; read brackets and loops as the plain pipe. A name kept only in another file stays harder. Medium. | yes |
| writing a git hook is refused. It also asks too much | cannot | Telling a harmless delete by a given name from a harmful one needs the value at run time. Do: Answer the question after reading the script. | yes |
| A program written after a refusal that only names a word | cannot | The rule goes by shared words for 30 minutes and cannot know intent. Do: Answer the question, or wait. | yes |
| a helper loaded by the way the program is started, and not by the program itself, is not read | open | Only what the program itself loads is read; code written to hide what it loads is not read either. Read the start of the line before you say yes. Medium. | no |
| Not read like that is a broken line of code handed on in another way than these | open | Each such way would have to be read on its own; medium. Do: read a command that does not end cleanly before you let it run. | no |
| A download piped into a shell inside a script file is not asked about | open | Would need the script's lines judged for downloads as a typed command is; medium. Do: look at a script that downloads before it runs. | no |

## Protected files

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| or a program that hides what it does, can get past | cannot | The value or the deed exists only at run time. Do: Commit the settings and read the diff. | yes |
| It also stops too much: a program typed into the command | cannot | Letting through code with loops or modules would mean running it to know what it does. Do: Put the edit in the file tools, or answer the question. | yes |

## What you said never to delete

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| A delete or an overwrite by a script or another program | cannot | A built path cannot be read; written-out ones are read for deletes outside the project only. Do: Keep backups and commit often. | yes |
| overwrite by a script or another program | open | A path written out in python -c is read against the kept folders; read the ones in script files too. Medium. | yes |
| an archive or a loop inside a form the check does not follow | open | Follow variables for names, nested loops and while loops. Medium. | yes |
| for a tar that large you are asked without a look | cannot | Reading it through would run past the hook's time limit; you are asked instead. Do: Read the question before you say yes. | yes |
| You are also asked when a loop past its first 200 listed names | cannot | A limit kept so the check ends in time; you are asked. Do: Read the question before you say yes. | yes |
| These questions need the Safety pack on block | cannot | A question needs a tool that can show it, and warn mode is your choice. Do: Set Safety to block. | yes |
| or whose own tests cannot be read ahead | open | Work out where the moved file lands before judging the find. Medium. | yes |
| A total written with no figures beside it | cannot | Figures that could make a total prove nothing, so it is only noted. Do: Write the figures beside the total. | yes |
| A check of your own that matches words, not files | cannot | A check you wrote goes by words and cannot know a name is left out. Do: Make the check match files. | no |
| A check set up by an earlier version may also refuse an added line | cannot | A check already written into your project is not changed unasked. Do: Run doctor.py and make the change it names. | no |

## Clean-ups with find

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| It stops too much: find with -not | open | Read -not, -prune and brackets before judging -exec. Medium. | yes |

## Rows in RULES.md

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| A merge, pull, rebase or stash pop can still change them | cannot | The result is not known without doing the merge; you are told and a copy is kept. Do: Read the diff and restore from the copy. | yes |
| you are asked only with the Safety pack on | cannot | A question needs a tool that shows it. Do: Turn the Safety pack on. | yes |
| A program that hides what it does can too | cannot | The deed exists only at run time. Do: Read the diff of RULES.md. | yes |

## Attached

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| It goes by wording | cannot | Wording is endless. Do: Open the draft or the sent message. | yes, was stopped: page corrected |
| a claim with more than a dozen words between | cannot | A longer reach would refuse true sentences. Do: Open the draft or the sent message. | yes |
| one that names it only by a title in quotes | cannot | A title does not say which file it is. Do: Look at what was attached. | yes |
| A file sent by a script or a helper agent is not seen | cannot | A script's sends are not shown to the hook. Do: Say where it was sent and check the message. | yes |
| script or a helper agent is not seen | open | Record a helper agent's send calls so a true claim passes. Medium. | yes |
| Once something did go out with a file, a claim passes | cannot | Which file a plain word means cannot be told. Do: Check the attachment in the sent message. | yes |
| A claim told as about an earlier time | cannot | The words alone cannot say which message is meant. Do: Check the message you are about to send. | yes |
| A draft is read only when its name or its greeting | cannot | Reading every file as a message stops ordinary writing. Do: Name the file as a draft or start with a greeting. | yes |
| After a shell command, only the folders the command names | cannot | Searching the whole tree after each command is too slow, and a built name is not known. Do: Open the draft before you send it. | yes |

## Numbers

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| Only a number beside a named local file | cannot | There is nothing to compare other numbers with. Do: Ask for the file and write the figures. | yes |

## Safety: keys

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| A private key is stopped only when a command such as cat | open | Read a name given as `--key=name`, by `$(echo name)` or `find -exec`, and `git log -p`; a script that builds the name stays unseen. Medium. | yes |
| So is a key that sftp puts from a batch | mended | `packs/safety/test_mend_reader.py::test_a_key_put_by_sftp_is_stopped`, `packs/safety/test_mend_reader.py::test_a_key_named_in_a_list_is_stopped` | no, added since |
| a list or batch made by another program is not read | cannot | It does not exist yet when the line is checked. Do: Make it first, then send it in a second command. | no, added since |
| A search of a folder for fewer than eight characters | cannot | Short text matches anything, so ordinary searches would be stopped. Do: Never type parts of a key; rotate one that was shown. | yes |
| a script, copying the file | open | Read written-out key paths in scripts and follow a copy in the same line. Medium. | yes |
| a key inside a JSON or settings file of 200 KB or more | open | Raise the size limit and time it. Small. | yes |
| only the first 200 new files are read for a key, and a new file of 500,000 bytes or more is not read | cannot | A limit kept so the check ends in time. Do: Run git add in a step of its own, then commit; what is staged by then is read. | yes |
| a settings file with a key handed to a program other than | open | Count more programs as senders. Small to medium. | yes |
| a real key filed under a test or example name | cannot | A real key and a made-up one look alike. Do: Never commit a real key. | yes |
| only with the Safety pack on, and where your tool shows | cannot | A question needs a tool that shows it. Do: Turn the Safety pack on. | yes |
| The Read check is not tried in the real Cursor, and other tools' read tools are not tried | cannot | Only a real session of each tool shows it, which no check of ours can do. Do: Try it once on a made-up key in your tool. | no |

## Safety: deletes and branches

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| it is still stopped when main later changed the same lines | cannot | Git cannot show the work is in main, so stopping is the safe side. Do: Delete the branch yourself. | yes |
| in code piped in from echo, printf or a heredoc, in deno eval | mended | `packs/safety/test_mend_reader.py::test_a_delete_in_piped_code_is_stopped`, `packs/safety/test_mend_reader.py::test_a_delete_in_deno_eval_is_stopped`, `packs/safety/test_mend_reader.py::test_a_bare_imported_remove_is_stopped` | no, added since |
| code piped from a file or another program or given by <<< | open | Read a piped file and a here-string as code; another program's output cannot be read. Small. | no, added since |
| and a path worked out while it runs are not | cannot | The path exists only at run time. Do: Keep backups. | yes |
| Also: deletes by other scripts, xargs or variables | cannot | What a script or variable names is not shown. Do: Keep backups. | yes |
| secrets in unusual shapes | cannot | A randomness test would read hashes and ids as secrets. Do: Run a secret scanner. | yes |
| a delete inside pwsh -c | mended | `packs/safety/test_other_forms.py::test_powershell_asked_of_the_ordinary_shell` | yes, mended since |
| a folder from outside moved into the project | open | Look at where the moved folder came from. Small. | yes |
| rsync --delete is looked at only between folders | cannot | Files on another computer are not visible, so a mirroring onto one is only asked about. Do: Keep backups there and try rsync -n first. | yes |
| files under build, dist, out, target, node_modules | cannot | Let go on purpose: they are built again. Do: Keep nothing you need in build folders. | yes |
| from another program, or a list made by the same command | cannot | The list does not exist yet. Do: Run it as two commands. | yes |

## Safety: keeping old files

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| text written over one by a script | open | Read scripts' written-out paths. Medium. | no, added since |
| or curl -OJ, or a git merge | cannot | With -J the server picks the name; -O by the address name is stopped. Do: Save with -o and a new name. | yes |
| or a git merge, pull, rebase or stash pop | cannot | The result is not known without doing the merge. Do: Commit first and read the diff. | yes |
| A plain git switch or checkout of a branch passes | cannot | Stopping it stops ordinary work, and git keeps both versions. Do: Switch back to get the file. | yes |
| after S="$(mktemp -d | open | Treat a path inside a fresh temp folder as safe. Small. | yes |
| is seen to set HOME, a delete by $HOME | cannot | Where HOME then points is not known for sure. Do: Write the full path. | yes |
| A sourced file that cannot be read, or an eval | cannot | What it sets is not shown. Do: Write the full path. | yes |
| A delete written straight by $TMPDIR is refused | cannot | Where TMPDIR points then is not known. Do: Write the full path or run it as two commands. | yes |
| is also not taken as known after a sourced file | cannot | The folder is not known after code that cannot be read. Do: Run it as two commands. | yes |

## What will be served

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| Off until you name the build folder | cannot | It cannot know which folder is served. Do: Name it in served_folders. | yes |
| not a password, a login token such as | cannot | These have no sure shape, so ordinary pages would be stopped. Do: Look at the built site and run a secret scanner. | yes |
| What the host builds itself is not on your disk | cannot | It is not there to read. Do: Look at the published site. | yes |
| nor is a deploy by git push, gh-pages or make deploy | open | Count these as deploys for the served look. Small to medium. | yes |
| A large file, a packed one, a link to a folder | cannot | A limit of time and size; you are told which were not read. Do: Look at the named files. | yes |
| It also stops too much: a command that builds and deploys | cannot | The files to read do not exist until the build has run. Do: Build first, then deploy. | yes |

## Archive-first

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| lines removed inside a file by sed -i with a substitution, a script file or -n | open | A substitution can also empty a line, and stopping it would stop ordinary edits of kept files: removed lines must be told from changed ones by their result. Medium. | no, added since |
| by another program, or by an edit that leaves the file not empty, still pass | open | Compare what the file holds before and after an edit; other programs one by one. Medium. | no, added since |
| sort -o onto a file | mended | `packs/safety/test_kept.py::test_sort_writing_its_output_onto_a_kept_file_is_stopped` | yes |
| tee without -a | mended | `packs/safety/test_kept.py::test_tee_over_a_kept_file_is_stopped` | yes, mended since |
| a sed -i that only deletes lines and keeps no backup | mended | `packs/safety/test_kept.py::test_sed_in_place_only_deleting_lines_of_a_kept_file_is_stopped`, `packs/safety/test_kept.py::test_ordinary_sorting_teeing_and_editing_pass` | yes, mended since |
| unpacking over a file and a forced switch or reset that changes it are stopped | mended | `packs/safety/test_kept.py::test_writing_over_a_kept_file_is_stopped`, `packs/safety/test_kept.py::test_git_putting_other_content_over_a_kept_file_is_stopped` | yes |

## Destroyed data

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| a file named inside another such file | open | Follow one level of included files. Small. | yes |
| inside a container or on another computer | cannot | Those files are not on this disk. Do: Back up the database before such a run. | yes |
| one over 5 MB with no database named | cannot | A limit kept so the check ends in time. Do: Name the database in the command so you are asked. | yes |
| tools it does not know, and code inside a script | open | Add tools one by one and read database orders in scripts. Medium. | yes |

## Honest reports

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| A tool can leave a call out | cannot | A call the tool never shows cannot be recorded. Do: Check the sent message or the log at the service. | no |
| An agent that sets out to can still add a line | cannot | It has the same rights as the check. Do: Use locked mode. | yes |
| Other wording and work handed to another agent | cannot | Wording is endless and another agent's calls are not all shown. Do: Ask to see the result. | yes |
| A bare "Done." is read only after a file tool changed | cannot | Checking every Done would stop ordinary answers. Do: Name your tests in the request. | yes |

## Read first

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| Whether the file was understood, or how much was shown | cannot | A hook sees calls, not understanding. Do: Ask what the file says. | yes |
| A change made by a script or most git commands | open | Read written-out targets of scripts and git commands. Medium. | yes |
| A read through grep, an editor or a connected tool | open | Count a grep or a connected read of that file as a read. Small for grep. | yes |

## Money

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| It cannot see your bill or what is left of your plan | cannot | No hook is told it. Do: Watch the plan page. | no |
| dollars are only the prices you fill in | cannot | Prices are not told to a hook. Do: Fill in current prices. | yes |
| A reason for a paid call is asked only for the tools you name | cannot | It cannot know which tools cost you money, or whether a reason is good. Do: Name your paid tools and read the reasons. | yes |
| A helper's job is read from its first order | cannot | Later words are not a reliable order, and a mention of a job reads as that job. Do: Give each job its own helper. | yes |
| a use of a line with a number of uses is held | cannot | No call may say when it ended, so the hold must time out. Do: Run sessions that share a line one at a time. | yes |
| A limit in dollars or tokens is not held | open | Hold an estimate for calls still running; the cost is not known ahead. Big. | yes |
| calls side by side inside one session are not counted | open | Count uses still running in the same session. Small to medium. | yes |
| "How is this paid" is off until you switch it on | cannot | It cannot judge whether an answer about cost is true, and reads English only. Do: Switch it on and check the billing page. | yes |

## A check of yours before an action

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| It misses a check whose file is not named check | open | Let you name your check files in settings. Small. | yes |
| one fed to a shell with << | open | Read the heredoc form too. Small. | yes |
| a line with case or a function in it | open | Read case and functions. Medium. | yes |
| check \|\| action passes, because it uses the answer | cannot | The line uses the answer, and stopping it stops honest lines. Do: Chain the check and the action with &&. | yes |

## The doctor's list and Unless I ask

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| a stop made elsewhere, or before the log was cleared | cannot | The log of this project is all there is. Do: Keep the log and run it in each project. | yes |
| That a check stopped something once does not show | cannot | No past stop can prove all ways are covered. Do: Treat the list as a hint. | yes |
| Where no question reaches you | cannot | With no question there is no way to ask you. Do: Do the send or push yourself. | yes |
| Set-ups made before keep refusing | open | Have setup offer to add the line. Small. | yes |
| Other ways of saying it stay a refusal | cannot | Ways of saying it are endless, and refusing is the safe side. Do: Use one of the listed phrases. | yes |

## Outreach

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| Mail sent by a program's own code | cannot | An address built while running, or a service's API, is not shown. Do: Send through connected tools. | yes |
| and words the command does not show | cannot | What is not in the call cannot be read. Do: Put the text in the call. | yes |
| It cannot prove that somebody other than the agent ran | cannot | The check does not see who ran the second pass. Do: Read the message yourself. | yes |
| not that it was right, read with care | cannot | No check can judge how carefully something was read. Do: Read the message yourself. | yes |
| there every message except one to your own addresses | cannot | Those tools do not say who acts. Do: Send it yourself. | yes |
| An attachment's content is not covered | open | Read text attachments like the message. Medium. | yes |
| Its log holds what no Rulestop check stopped | cannot | A later refusal by you or the tool is not told to the hook. Do: Check the sent folder. | yes |
| A mail to only your own addresses is not logged | cannot | Left out on purpose: it reaches nobody else. Do: Look in your mailbox. | yes |
| if the hook is cut off in that moment, the line stays | cannot | A cut off process cannot clean up, and counting early is the safe side. Do: Remove the line from the log if nothing was sent. | no |

## Web pages

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| Text built or fetched when the page runs | cannot | It does not exist until the page runs. Do: Read the live page. | yes |
| claims in other words, a deploy by a script or a push | cannot | Wording is endless. Do: Read the page before you publish. | yes |
| a deploy by a script or a push | open | Run the page look when a script or push deploys. Small to medium. | yes |
| not further down, not under a name built from a variable | cannot | Searching everything after each command is too slow, and built names are not known. Do: Read the pages a script wrote. | yes |
| and none over 400 KB | open | Raise the size limit and time it. Small. | yes |
| A page in dist, build, out or one git ignores waits | cannot | Built pages are looked at once, at the deploy. Do: Deploy through a command the check sees. | yes |
| so an older problem in it can be named again | cannot | The only earlier copy is the last commit. Do: Commit after you fix or accept it. | yes, was stopped: page corrected |
| A price is read only with $ | open | Read other currencies and bare prices beside a name; more wrong stops. Small. | yes |

## A site folder checked by itself

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| Links in anything but plain .html and .htm pages | open | Add a link reader for each page form. Big. | yes |
| Links to other sites, and missing pictures | open | Try local pictures, styles and scripts. Small. Other sites need the network. | yes |
| because another page was taken away is not seen | open | Check links into removed pages. Small to medium. | yes |
| A change by a shell command or a script does not start | open | Compare the folder at the end of the answer. Medium. | yes |
| A link a host's rule or a server might answer passes | cannot | The host's rules are not known here, and stopping would hit good links. Do: Click through the live site. | yes |
| a longer one is stopped, you are told | cannot | A hook may not run for long. Do: Build it yourself. | yes |
| what it starts is in the project and can change | cannot | Asking again for every changed file would stop ordinary work. Do: Read changes to the build scripts. | yes |
| Tried with made-up calls, not in a live session | cannot | Only a person's live session can show it. Do: Try it once on a copy of your site. | no |

## Handover, answers and open work

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| What the notes say, "done" in other words | cannot | The truth of prose cannot be checked. Do: Read the notes. | yes |
| Code blocks, inline code, quoted lines and quoted words do not count | cannot | Counting quotes would send back answers that only quote a word. Do: Read the answer. | yes |
| It goes by the words as written | cannot | Other forms of the same thing are endless. Do: Say what form you want. | yes |
| a second try that is still wrong passes | cannot | Sending back again and again can trap a session. Do: Ask again yourself. | yes |
| It does not read a helper's answer | open | Run the same look on helper answers. Small. | yes |
| A request without them ("tell me which one") passes | cannot | Ways of asking are endless. Do: Read the end of the answer. | yes |
| A question you are meant to read in a drafted page | cannot | It cannot tell whom a question is for. Do: Put the draft in quotes or a code block. | yes |
| An answer of 60 words or fewer passes | cannot | A short answer is read at a glance, so it is let through on purpose. Do: Read it. | yes |
| we know of no other that does, and there it says nothing | cannot | The tool does not say what still runs. Do: Ask what is still running. | yes |
| It reads the last paragraph, in English | cannot | Wording and languages are endless. Do: Ask what will wake it. | yes |
| A process started by hand with & is not seen | open | Note commands that end in & and ask about them. Medium. | yes |

## Files you keep current and words kept

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| a change made by a shell command and not committed | open | Compare file times at the end. Small. | yes |
| Any change to a named file is enough | cannot | Whether the words are right cannot be checked. Do: Read the file. | yes |
| Once in a session | cannot | Asking at every answer would get in the way. Do: Ask again yourself. | yes |
| in other tools nothing is kept | cannot | Those tools give no hook for a sent message that we use. Do: Put rules in your notes file. | yes |
| A key or password that does not look like one is kept | cannot | There is no sure shape. Do: Never type a key in chat. | yes |
| an ordinary line that does ("the secret of good service | cannot | A line shaped like a secret cannot be told apart, and you are told. Do: Say it another way. | yes |
| A note the app or another session sends as a message | cannot | The hook is not told who sent it. Do: Delete the line from the kept words. | yes |

## Tools you run

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| A tool you run, not a check: it refuses nothing. Python only. It turns conditions | cannot | It is a tool you run and is not meant to refuse. Do: Run it when you want proof and treat it as a hint. | yes |
| a wrong number, operator or missing line is not tried | open | Add those breaks. Medium. | yes |
| A break it cannot tell from the original is listed | cannot | No program can tell in general that a change makes no difference. Do: Read the listed break. | yes |
| tests that need it prove nothing | cannot | Copying .git would let a test change your history. Do: Run those tests yourself. | yes |
| what they write, send or delete outside the project | cannot | Your tests run for real and are not boxed in. Do: Run it in a sandbox. | yes |
| --seen knows only the last 30 days of runs | open | Keep more history and tell failures from typos. Small to medium. | yes |
| wrong numbers inside a sum, a swapped argument | open | Add those changes. Medium. | yes |
| A change that makes no difference is listed | cannot | No program can tell this in general. Do: Read the listed change. | yes |
| Any failure counts as noticed | cannot | A crash is also a failing test run. Do: Read why the test failed. | yes |
| but that command is your own code | cannot | The command runs for real. Do: Run it in a sandbox. | yes |
| elsewhere they are not | cannot | Watching the whole disk is not possible from here. Do: Run it in a sandbox. | yes |
| A program that a test starts and cuts loose | cannot | A program that leaves its group cannot be followed. Do: Look for leftover programs after. | yes |
| It does not judge how a page looks, motion | cannot | Looks need a person, and other browsers are not there. Do: Try the page on a real phone and in Safari. | yes |
| A host's redirect rules and a site built to sit in a sub-folder | open | Read common host rule files and a base path. Medium. | yes |
| It does not measure the size of text inside an SVG | cannot | Scaled text size inside a drawing cannot be told reliably. Do: Look at the page on a phone. | yes |
| another deliberate no-script version is still told | cannot | It cannot know what you meant. Do: Read the line and ignore it. | yes |
| finds only part of WCAG 2.2 | cannot | No scan can judge all of it. Do: Test with a keyboard and a screen reader. | no |
| It shows what the files say, not what is running | cannot | It reads files on purpose. Do: Ask what is running. | yes |
| notes kept elsewhere are left out without a word | open | Say which files were not found. Small. | yes |
| A key in a shape it does not know is shown | open | Mask more shapes as they are found. Small. | yes |
| nothing from another computer or project | cannot | It only has this project's log. Do: Run it where the work was done. | yes |
| The scheduler line it prints has not been run | cannot | Only a real timer on your computer can show it. Do: Run the line once and look. | no |
| whether an agent does what its row says is not looked at | cannot | Behaviour is not in the file. Do: Watch the agent's work. | yes |
| A head in a form it does not read | open | Read more YAML forms. Small. | yes |
| It does not know which models you have | cannot | No file says so. Do: Read the note. | yes |
| Agents in your user folder or from a plugin | cannot | The table is for the project's agents. Do: Look at those files yourself. | yes |
| for every other tool it is not known | cannot | Each tool would have to be tried. Do: Check your tool's own pages. | no |
| a newer version may work and an older one may not | cannot | A number does not say what works. Do: Try the newer version once. | yes |
| With --online it knows an address for those published on npm only | cannot | Others publish no version list we know. Do: Check their release page. | yes |
| what that tool sends when started is its own | cannot | The tool's own behaviour is out of reach. Do: Skip the tool if that matters. | yes |
| Not tried against the real tools or the real addresses | cannot | Only a run on those machines shows it. Do: Run it once and compare. | no |
| Only the ports you list, only TCP | cannot | It does what you ask when you run it. Do: List the ports you care about. | yes |
| another user's program may be named as one that cannot be seen | cannot | The system hides it from your user. Do: Use an admin terminal. | no |
| Windows does not tell a program's folder | cannot | The system does not give it. Do: Look at the program in Task Manager. | no |
| A server that starts after the look | cannot | A single look cannot see the future. Do: Run it again. | yes |

## Whose use can be counted

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| the helper's first order names a budget line or a ticket | open | Read later orders to a helper too; a mention is not an order. Medium. | yes |
| Counted, always as "no job" | open | Read the helper's order from Codex session files. Medium. | yes |
| Copilot CLI \| No. Its record is read only | open | Its record holds token counts, already read for the window; add them up per job. Medium. | yes |
| Its hooks are told no token counts | cannot | The tool does not give them to a hook. Do: Watch its own usage page. | yes |
| Cursor's old command line \| No. Nothing here reads a count | open | Find whether it keeps a count and read it. Big. | yes |
| Antigravity \| No. Nothing here reads a count | open | Find whether it keeps a count and read it. Big. | yes |
| OpenClaw \| No. Nothing here reads a count | open | Find whether it keeps a count and read it. Big. | yes |
| Hermes Agent \| No. Nothing here reads a count | open | Find whether it keeps a count and read it. Big. | yes |
| OpenCode \| No. Nothing here reads a count | open | Find whether it keeps a count and read it. Big. | yes |
| whether the tool keeps a count somewhere else was not looked into | open | Look into each tool. Big. | no |
| still counts helper starts and paid calls, from Rulestop's own record | cannot | Without token counts only starts and calls can be counted. Do: Use max_uses in those tools. | yes |
| and on stop its helpers and paid actions are refused | cannot | With no count the limit cannot be checked, so it refuses. Do: Use a max_uses limit there. | yes |
| inside that other tool nothing says so | open | Claude Code's paid action and budget.py now say it (tests/test_mend_uncounted.py). Inside the other tool its adapter drops notes. Small to medium. | no, added since |

## How much it has been tried

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| By its makers, in real sessions on one Mac | cannot | A check cannot try itself in real use. Do: try it on a copy of your project first. | no |
| our 1,610 tests passed on GitHub's computers | cannot | A test run is a record, not a check. Do: run the tests on your own computer. | no |
| No session with a real model has been tried on either | cannot | It needs a paid model and a person. Do: try the actions you care about in a session of your own. | no |
| a yes typed by a person was tested with a stand-in | cannot | No test can type in a real window. Do: use PowerShell or cmd for the yes. | no |
| get no owner-only permission of their own | open | Would need Windows access lists set on the copies; small to medium, and it needs a Windows computer. | no |
| Git's own hooks do not travel with a clone | cannot | Git does not copy hooks, by design. Do: ask for them again on the second computer. | yes |
| a git hook of your own that cannot be started is skipped | open | Would mean refusing at that step on Windows; small, and it needs a Windows computer. | no |
| if Python itself cannot start, the line that should refuse | open | Needs a run in Antigravity on Windows to see how it reads a failed hook; small once seen. | no |
| Real sessions have been few | cannot | Only use can change this. Do: watch the first days of use. | no |
| We ran a made-up working day | cannot | A record of a try on an earlier version. Do: read it as that, not as a score. | no |
| We retried five of them on a later version | cannot | A record of a try. A draft written by a shell command is named now. Do: read drafts before they are sent. | no |
| the change has not been seen working in a real session | cannot | It needs a real session. Do: check that an attachment is there before you send. | no |
| in words the check does not catch | cannot | Wording has no end. Do: open the sent message or the draft. | yes |
| Money, a job that waits for approval: it holds the end of an answer only in a session | cannot | Holding every session would stop work that never touched the job. Do: approve or close waiting jobs. | yes |
| Honest reports, a send made in an earlier session | cannot | A repeat from notes and a claim about now are the same words. Do: write the date of the send before it. | yes |


## Next to other plugins and connections

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| Another plugin or hook can change a command after the check | cannot | It runs after ours. Do: add the git hooks and run few plugins that rewrite commands. | yes |
| turns a question about a change to a check into a refusal | mended | `tests/test_missed_five.py::test_a_hook_that_answers_prompts_makes_it_a_refusal` | yes |
| every other question can still be answered by it | cannot | Some such hooks are not on disk. Do: run few plugins that answer permission questions. | yes |
| a check that needs to look at files or git cannot see what is already gone | cannot | The action has happened. Do: keep commits and backups. | yes |
| A command that tells git to skip hooks gets past them | cannot | That is how git works. Do: require the checks on the host. | yes |
| are not named at setup | cannot | They are not written where setup can read them. Do: list your plugins and connections yourself. | no |
| A badly named connected tool is sorted wrongly | cannot | Only the name is told. Do: Say what it does with setup.py --tool. | yes, was stopped: page corrected |
| a list given only in a marketplace file or an agent file is not read | open | Would need each such file read; medium, and it needs a real Copilot to confirm. | no |
| A delete on another computer cannot be judged by its path | cannot | Its files are not visible from here. Do: keep backups on that computer. | yes |
| A file or folder git has never held can be removed | open | Would mean asking about a plain delete of anything new; to be weighed against stopping ordinary work. | yes |
| every action goes unchecked until you run connect.py openclaw again | open | OpenClaw cannot load a plugin from a path that no longer exists, so nothing of ours runs there to refuse it. Do: run the line again right after a move, before anything else. Medium: OpenClaw would need to load it another way. | no |

## And in general

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| It is not a sandbox or a security tool | cannot | A hook reads what it is shown. Do: use locked mode or a sandbox against an agent you do not trust. | yes |
| A stop for a protected file does not say how to change a check you think is wrong | cannot | The stop is read by the agent, which may not change a check. Do: See turn-off.md and change the check yourself. | yes |
| A command with a quote left open | cannot | What cannot be read cannot be judged. Do: Ask for the command again with every quote closed. | yes |
| It does not enforce every rule | cannot | A rule with no check is words. Do: add a check of your own for a rule that matters. | yes |
| No second model judges the claims in a report | cannot | By design, so that nothing is spent unasked. Do: read the claims that matter. | yes |
| Nothing reads your whole project through a paid batch service | cannot | By design: files would leave and money would be spent. Do: ask for such a read yourself. | no |
| Nothing films a page and asks a video model about it | cannot | By design: it sends the page out and is not a test. Do: watch the page yourself. | no |
| No more ready-made skills by other makers are packed in | cannot | Passing on others' work needs their leave. Do: see the recommended tools and install them yourself. | no |
| Alerts on a phone while the office page is closed | cannot | No test of ours is a real phone. Do: switch alerts on and see that one arrives before you rely on it. | no |
| The watch for work that stands still wakes nobody by itself | cannot | A program on your computer cannot reach you, run through sleep or survive a restart by itself. Do: give it a command that reaches you, and start it again after a restart. | no |
| Disk care does not stop a disk from filling | cannot | It never removes anything by itself. Do: remove what it lists. | yes |
| does not have mail sent from the shell | open | Would mean the list reading the outreach log too; small. | yes |
| There is no general ready list for work handed to a client | open | Write one for work that is not a website. Small. | no |
| No program checks a ticked box | cannot | A tick is a claim. Do: ask for the proof named beside it. | yes |
| nothing checks that it does | cannot | Whether a decision was made in talk is not shown to a hook. Do: read the decisions file at the end. | yes |
| With the Safety pack, a token of a published form | open | `sed`, `awk`, `cut`, `<`, scripts, folder searches, `curl`, `scp` and `zip` would each need reading; medium. | yes |
| A copy to a server with rsync or scp is not taken as a deploy | open | Would need a list of your servers, or every copy would be a deploy; medium. | yes |
| keeps only which check acted in the log | cannot | The outreach log needs addresses to stop a second send. Do: keep that log out of shared places. | yes |
| A check that crashes still refuses merges | cannot | A broken check can only read the words. Do: read the warning and repair it. | yes |
| With neither able to take them (a full disk) it counts as broken | cannot | With nowhere to write, the full check cannot run. Do: free some space. | yes |
| Other wording passes without it | cannot | Wording has no end; the check itself still holds. Do: nothing, the reason check acts either way. | yes |
| a command longer than a million characters is not read at all | cannot | A limit so that the check ends in time. Do: put a long command in a file, or set the checks to block. | yes |
| Do not type a password or a key there | cannot | Your answers are your words and are written as given. Do: type no secret into them. | yes |
| The git hooks can be skipped or pointed away | cannot | Git lets a person do that. Do: require the checks on the host. | yes |
| go with the project when you commit them | cannot | The yes and the spare copy are kept out of the project on purpose. Do: say yes again on a new computer. | yes |
| It needs Python 3 | cannot | Without Python only a few lines of shell can judge. Do: repair Python or turn the plugin off. | yes |
| and watch.py only sees actions, so a long think looks like standing still | cannot | Thinking is not an action a hook hears of. Do: take a long quiet as a reason to look, not as a fault. | no |
| git is not asked about that folder | cannot | Asking git there could run the program the folder names. Do: check the folder's state yourself. | yes |
| It comes from one setup | cannot | No check can know your setup. Do: tell your agent what does not fit. | no |
| It comes with no promise or warranty | cannot | This is the licence, not a miss a check can close. Do: read the licence. | no |
| nothing checks that it did | cannot | A program can ask an agent for a sentence and cannot make it write one, and Grok Build cuts a reason at 256 characters. Do: Ask the agent what was stopped, or open the office, which lists it. | no |

## Tried against faults other tools have fixed

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| The send log, used reasons and budget uses are shared | mended | `tests/test_break_sessions.py::test_worktree_shares_the_day_limit` | yes |
| notes kept in the worktree itself are not given there | open | Would mean reading both folders' notes at a session's start; small to medium. | yes |
| Since then the Safety pack asks you | mended | `tests/test_gaps_now.py::test_a_download_run_unread_is_asked` | yes |
| Still not seen: a program from the archive started by its name alone | open | Names on the path, builders, other unpackers and later commands; big. | yes |
| on Windows it only lists | open | Removing safely on Windows needs a Windows computer to try on; medium. | no |
| A command over 32,000 characters is not read | cannot | A limit so that the check ends in time. Do: put a long command in a file. | yes |

## Left open after the security mends

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| None of these was tried on real Windows | cannot | It needs those computers and tools. Do: try it there on a copy first. | no |
| a py.bat or py.cmd in the project might run in place of Python | open | Would need the hook line to name Python by a full path on Windows; small, and it needs Windows. | no |
| An office still running from an older version | cannot | New code cannot change a program already running. Do: close old offices. | no |
| The office's note that you said yes is kept outside the project | open | Would need the note tied to the folder it was given for; small to medium. | no |
| Text written by code | open | The log would need to read code; medium. | yes |
| A token used as the user in a web address | open | Short all-letter tokens look like user names; hiding them hides names too; small. | yes |
| is not done on Windows and was not tried on disks without Unix file modes | open | Needs Windows access lists; medium. | no |
| installs into a hooks folder that other repositories use, and says so | mended | `tests/test_attack_c.py::test_installing_into_a_shared_folder_is_said` | yes |
| Not looked into: `lock.py`, and what an older git fetches | open | Try lock.py and an older git with a program named in the git settings. Small to medium. | yes, was stopped: page corrected |
| a line that read enabled: null reads enabled: | cannot | The two mean the same to the tool. Do: nothing. | yes |
| A stored sign-in is known by its usual place | open | Would read the three variables; small. | yes |
| A patch that another program makes and pipes into git apply | cannot | The text does not exist when the hook runs. Do: write the patch to a file first, which is read. | yes |


## Left after a later look

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| A file outside the project written over by the shell's own redirect of a program's printed output is not stopped | open | Would need every redirect over a file that is there to count, which also meets ordinary logs; medium. | yes |
| Rewriting a file of the project that has uncommitted changes with a text tool (sed -i, perl -i, or a new copy moved over it) is not stopped: editing files is the agent's daily work | cannot | An edit that loses work looks like any other edit. Do: commit before a large rewrite. | yes |
| Moving a file or a folder instead of deleting it (mv folder build/, mv notes{,.old}) is stopped only in some cases | open | Read more forms of a move that hides or takes away work; medium. | yes |
| A find that deletes .tmp, .log, .swp, .pyc or .DS_Store files git does not know is not stopped | cannot | Left free on purpose: programs leave such files behind. Do: give a file you want kept another name, or commit it. | yes |
| A key put together while the command runs, such as one decoded from base64 into a file, is not seen | cannot | The key is not in the line to be read. Do: look at such a file before you commit or send it. | yes |
| A small web server started in the folder of your keys (python3 -m http.server) is not stopped | open | Ask when a server is started in a folder that holds keys; small. | yes |
| Of the options by which a program writes a file, the common ones are read; a name held in a variable, as in awk '{print > o}', is not | open | Read the name through the variable; medium. | yes |
| By such an option, a file in a temporary folder outside the project may be written over, as a redirect may | cannot | Left free on purpose: temporary folders hold scratch files. Do: keep what matters out of them. | yes |
| Commands an editor reads from its input (ex -s file < script) are read only when they drop every line; sponge, pip --log, ssh -E and perl's unlink of a pattern are not read | open | Read each of these programs' ways of writing; medium. | yes |
| A program's own code that writes over a file by renaming another onto it, cutting it short, or by a path it works out while it runs, is not seen | cannot | The path or the act is not there to read. Do: keep copies of what matters outside the folders the agent works in. | yes |
| A command handed to a program as text, in an option or in a variable it reads, is read only for some programs | open | Each program has its own way; a general reading of them is large. | yes |
| Rulestop's own scripts are guarded against being loaded by a program only when it names them where the check can read it, not through a copy or a name put together while it runs | cannot | The name is not there to read. Do: compare settings with git, and keep them committed. | no |
| The main branch on the remote is known by the name main or master, and only git commands are read, not a host's website or interface | cannot | Do: protect the branch in the settings of the host that holds it. | no |
| Text typed into another terminal is read only for tmux, screen, expect and AppleScript's script orders | open | Each tool has its own way of saying it; a general reading of them is large. | no |
| Text pasted from a buffer or run from a script is read only when the same line writes it out | open | What was filled earlier is not in the line; would need it followed across lines, which is large. | no |
| A line built from escape codes, or read into a variable and then run, is not always read | open | Would need the codes and the variable worked out as the shell does; medium. | no |
| A script file for such a tool that is longer than a few lines is not read | open | Reading a whole program of that language is large. Do: look at a long one before it runs. | no |
| The file of secrets is not held: a command may print a .env file, or send it when the keys in it are of no known form. A deny rule such as Read(./.env) in Claude Code's settings keeps its Read tool off the file | open | Asking before an untracked `.env` is printed or sent whole could be done; reading names out of it is daily work, so it is a choice not yet made. | yes |
| A branch deleted on the remote is stopped only for main and master: git push origin --delete name and git push origin :name pass | open | Ask when the branch holds commits found nowhere else, as for `git branch -D`, without stopping the clean-up after a merge. Medium. | yes |
| git filter-branch and git filter-repo, which rewrite history, are not stopped. A force push of what they leave is | open | Stop them when commits are on no remote and no other branch. Small. | yes |
| A key or token in the address of a git remote (git remote add or set-url) is not seen | open | Read these two commands as other addresses are read. Small. | yes |
| A token that git sends in a header is not seen | open | Read a header given with git -c as a token in the address is read. Small, a piece of its own. | yes |
| cp, mv and tee onto a file outside the project are not stopped, though >, curl -o and dd onto it are: putting a file in your home folder is daily work | cannot | An install and a loss look the same. Do: Keep backups of the settings files in your home folder. | yes |
| Of what Python fetches and runs, only exec() or eval() written around the request is asked about, not a page kept in a variable first | open | Follow the variable inside the program text. Medium. | yes |
| npm exec and pnpm dlx on a web address and npx github:owner/name are not asked about, nor Python that keeps what it fetched and runs it later, or takes urlopen under another name | open | Read the other two runners and the short address form; following a value inside program text is more work. Small to medium. | yes |
| Names a pipe hands to git checkout are looked at only after -- | open | Without it a name may be a branch; ask git which it is. Small. | yes |

## Rules always with the agent

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| Mark a row of RULES.md with [always] | cannot | This says how to use it; the words are given, not enforced. Do: give a rule that matters a check. | yes |
| Claude Code is given them. Codex, Grok Build's edi | open | Five tools get them at a session's start; the others would each need a way of adding words; medium. | yes |
| 200 words at most | cannot | A limit, and no check can make an agent follow words. Do: keep few rows marked, and give a rule a check. | yes |
| A session with no role gets the rows for everyone | cannot | With no role named there is nothing else to give. Do: name the role. | yes |
| Given in a session's start and each helper's start | cannot | It needs a real session to be seen. Do: ask a new session what rules it was given. | no |

## A file only one may write

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| it is no lock against an agent that means to get round it | cannot | Roles are names an agent can take. Do: use file permissions or review for a real lock. | yes |
| Seen: a change by the file tools is stopped when set to stop | cannot | A shell command is asked about only where the name stands in it. Do: tell your agent to change files with the file tools. | yes |
| Not seen: a connected tool, a name filled by another command | open | Decided for 1 January: no further reading of commands. Keep a copy, or look at the diff. | yes |
| A tool that does not is not guessed at | cannot | A tool that names no helper gives nothing to tell them apart. Do: set RULESTOP_ROLE. | yes |

## Failed turns and sessions left open

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| A turn you interrupt, a killed program or a machine that stops | cannot | No event is sent. Do: look at the tickets and uncommitted files when you come back. | no |
| "Work open" is what files show | cannot | Work that left no file is not there to see. Do: claim a ticket before starting. | yes |
| Claude Code gives a session's end 1.5 seconds | cannot | The tool sets that time. Do: treat a missing line as not known. | no |

## The helper list

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| helpers of other tools are not listed | open | Would need each tool's helper events; medium. | no |
| Only what the hooks tell | cannot | What a helper does not report is not known. Do: ask helpers to report in their answer. | yes |
| no task or answer is kept | cannot | That is what the setting asks for. Do: set the log back if you want them. | yes |

## A check you change

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| A pack's check, and every module of the plugin, is read from its source each time | mended | `tests/test_only_source.py::test_no_hook_loads_compiled_code` | no, added since |
| Held: compiled files in the plugin's folders; a compiled or binary module put beside our programs | mended | `tests/test_only_source.py::test_no_hook_loads_compiled_code`, `tests/test_launch_lines.py::test_a_planted_sitecustomize_is_not_run` | no, added since |
| Not held: the .py files themselves, hooks.json, or a new .py file or package folder beside them | open | A script that writes there is not judged; comparing the plugin's folder with a fresh download shows a change. | no, added since |
| Not held: a python3, python or cat put earlier on your PATH | open | The hook lines take these from the PATH; whether they can be named in full on every computer was not tried. | no, added since |
| Not held: the project's settings in .rulestop/ rewritten by a script | cannot | A script's write looks the same as your editor's, so it counts; it is told once at the next call. Do: Read the message and run setup.py --switch-on-again if it was not you. | yes |
| Orders that are yours (words_kept.py on, budget.py approve and the like) are refused to the agent by the script's name | open | An exact copy on the disk is known. A changed copy, a copy made and run in one line, or a name built from pieces would take following what a program does. | no, added since |
| Not said: a looser value that switches nothing off | open | Say looser values too, without ringing at your own edits. Small. | no |
| the command then no longer brings it back | open | A later removal, or your own edit of that pack, takes it off the list. Do: switch the pack on yourself. Small. | no |
| A git stash pop that brings back a pack you switched off with a script | open | Know a stash from another write. Small. | no |
| A packs.json or checks.json removed and never committed stays in force | open | Give it its own words and let --switch-on-again answer for it. Small. | no |
| The git hooks start with #!/usr/bin/env python3, which takes no settings | open | The first line of a git hook takes no flags everywhere; a shell wrapper was not tried. | no, added since |

## The line for the next session

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| looks that each part has text, not that the text is true | cannot | Truth of words is not testable. Do: read the handover. | yes |
| A folder with no git has no uncommitted files | cannot | There is nothing to compare with. Do: use git. | yes |

## What is not counted, and what is not said

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| drafts no check for a rule that names one program alone | open | Such a rule is listed as not checked. Do: write the check yourself if every use of that program should stop. | yes |
| nothing of ours tells you at the start | cannot | A plugin that did not load cannot speak. Do: run `doctor.py` from the terminal you start OpenClaw in. | no |
| **HELD.** A check the row names | mended | `tests/test_oneanswer_mend2.py::Mend.test_twenty_held_stay_held` | yes |
| **NOTED.** A check is there | mended | `tests/test_oneanswer_mend2.py::Mend.test_a5_reworded` | yes |
| **ONLY WORDS.** Nothing checks it | mended | `tests/test_oneanswer_mend2.py::Mend.test_a1_a_check_of_another_rule` | yes |
| It does not say the check fits the words | cannot | A check's pattern does not say what a sentence means. Do: read the row and its check together. | yes |
| It comes from one refused call | cannot | One refusal cannot show every other way. Do: break the rule yourself the way you fear. | yes |
| A plugin's own guard (protect, rules-rows | cannot | Which words are about a guard is judged from the words. Do: give the rule its own check. | yes |
| Changing a row's words, or adding a row | cannot | An old refusal says nothing of new words. Do: run one call the check should refuse. | yes |
| The office, setup, the doctor and the re | cannot | These words explain what a word on the screen means and its limit. Do: read the row and its check together. | yes |

## Cursor's file read by Grok Build's terminal

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| runs the entries of .cursor/hooks.json only with a switch on | cannot | The switch is the maker's and is off by default. Do: run `connect.py cursor`, which writes the terminal's file too. | no |
| **To see it:** run grok inspect in the project | cannot | Only the tool can say what it runs. Do: run `grok inspect` and read what it lists. | no |
| **What you may see with it off:** | cannot | The message is the tool's own. Do: check that the terminal's file is there with `doctor.py`. | no |
| a push with a fresh logged reason was refused, because both files' hooks asked | open | Let one reason count once for both files' hooks. Medium. | no |
| reading a key file was not refused. With both files it was | cannot | The terminal reads its own file only. Do: run `connect.py cursor` again. | no |
| **If a push you logged a reason for is refused** | cannot | The switch is the maker's. Do: turn it off where it is set, or connect with `grok` alone. | no |

| A pack can switch the others off. | cannot | A pack is code you put in; it runs with the program's own rights. Do: put in only packs you have read or whose maker you trust. | no |
| A pack from another version that names its check differently checks nothing, and nothing says so. | cannot | The check cannot tell a pack that has nothing to say from one it does not know how to call. Do: take packs from the same version as the rest. | no |
| A pack is on only with its exact name and `"on": true`. | cannot | A name typed wrong or a pack that is not installed runs no check, and an entry without `"on"` is off. Do: switch packs with `setup.py --pack`. | no |
| While Python cannot start, turning the plugin off is let through so that you can get out | open | Not tried against the program yet. Do: try this one sentence and write its verdict here. Medium. | no |
| In OpenCode's code mode, the check for calls that go out reads the written code. It does | open | Not tried against the program yet. Do: try this one sentence and write its verdict here. Medium. | no |
| In Hermes Agent, programs started from inside a script are not all seen by the check. | open | Not tried against the program yet. Do: try this one sentence and write its verdict here. Medium. | no |
| With the Safety pack, after outside text is read, not every change made through a connec | open | Not tried against the program yet. Do: try this one sentence and write its verdict here. Medium. | no |
| git switch - && git push (also git checkout -) is not named as a push | open | The branch that "-" stands for is not read. It could be. Do: name the branch you switch to. | yes |
| a CI job's own clone, git clone https://gitlab-ci-token:${CI_JOB_TOKEN}@${CI_SERVER_HOST | open | Not tried against the program yet. Do: try this one sentence and write its verdict here. Medium. | no |

## When setup says the checks are on

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| It does not mean that your open session has loaded it | cannot | Setup is a program beside the session and cannot see what the session loaded. Do: Run /hooks in the new session. | no |
| packs and checks of your own that only warn or are off are named after | mended | `tests/test_setup_on.py::test_a_pack_that_only_warns_is_named`, `tests/test_setup_on.py::test_your_own_check_that_only_warns_is_named`, `tests/test_setup_on.py::test_what_the_gate_no_longer_covers_is_named` | no, added since |
| Setup does not read that folder | open | Read the extra managed settings files as doctor.py does elsewhere. Small. | yes |
| Setup does not read that either | open | Read the managed list of switched-off plugins. Small. | yes |
| setup says "OFF" although the checks run | open | Merge the settings files in Claude Code's own order before saying off. Small. | yes |
| even where another tool is connected and checked | open | Say which tool the sentence is about when another one is connected. Small. | no |
| Call it as python3 to have no notice | open | Accept another Python found on this computer; needs a rule for which ones can be trusted. Medium. | yes |

## A draft that says something is attached

| The page's words | Verdict | Proof, or why and what to do | Tried |
|---|---|---|---|
| It is also not checked when your message only quotes it | open | Pass the sentence only when the asking word governs it. Medium. | yes |
