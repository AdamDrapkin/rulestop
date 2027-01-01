# Contributing

You do not need to have done this before. There are three ways to help. Nothing gets in without the maintainer's yes.

Security problems are the one exception to all of it: see [SECURITY.md](SECURITY.md), and do not open a public issue.

## Report a miss

A miss is something that should have been stopped and was not, or ordinary work that was stopped.

1. Write down the exact command or action, your tool, its version and your system.
2. Run `python3 scripts/doctor.py` from the Rulestop folder, in your project, and copy what it prints.
3. Remove keys, addresses, names and private paths.
4. Open an issue at <https://github.com/AdamDrapkin/rulestop/issues> (a free GitHub account) and paste it in, with what you expected.

## Try it in a tool we could not try

Nothing about a tool counts as seen until someone has run it live.

1. Follow [docs/try-other-tools.md](docs/try-other-tools.md): a throwaway folder and two sentences.
2. Run `python3 path/to/rulestop/scripts/try_result.py TOOL --project <that folder>`. It says what was really refused and allowed. The script is [scripts/try_result.py](scripts/try_result.py); it takes codex, cursor, antigravity, grok or copilot.
3. For OpenClaw, OpenCode or Hermes Agent, run `connect.py` with its name in the throwaway folder, do the same two sentences, then run `scripts/doctor.py` there. These three also write in that tool's own settings; `connect.py NAME --remove` takes it out.
4. Open an issue with the output, the tool's version and your system. A try where nothing worked is as useful as one where it did.

## Send a change

1. On GitHub press **Fork**. That makes your own copy.
2. Get your copy and make a branch for one change:

   ```sh
   git clone https://github.com/YOUR-NAME/rulestop
   cd rulestop
   git checkout -b what-it-fixes
   ```

3. Write a test that fails. Test both ways: what must be stopped, and ordinary work that must pass.
4. Make the change until the test passes. Python 3 standard library only. Test commands are data handed to the check, never run.
5. Run the tests: `cd tests && python3 -m unittest discover`, and the same in each folder of `packs/` that has tests.
   For the office tests (Node), from the top folder: `node scripts/office_tests.mjs`.
6. Commit, then push your branch: `git push -u origin what-it-fixes`.
7. On GitHub open a pull request. Say what was wrong, and that the test failed before your change and passes now.

The maintainer reads it, and may ask for changes or say no. Your contribution is under the [MIT license](LICENSE).

## For the check's own hook line

It is changed in `hooks/hooks.json` only; then run `python3 scripts/skill_hook.py`, which writes the copy in `hooks/skill.json`.

A pack can switch the others off. Put in only packs whose code you have read or whose maker you trust.

End your pack's `checks.py` with the line `# rulestop: whole`. A pack of your own without it still runs, and says at each check that the line is missing; with it, a copy cut short is noticed.
