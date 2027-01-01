# The real tools against a stand-in model

    python3 -B tests/real/run.py                 every tool that is installed, about 7 seconds a check
    python3 -B tests/real/run.py codex --case key-read
    python3 -B tests/real/run.py openclaw --openclaw PATH
    python3 -B tests/real/run.py hermes --hermes PATH
    python3 -B tests/real/run.py codex --work DIR --results FILE      side by side: a work folder and a file each
    python3 -B tests/real/run.py --join FILE FILE                      then put their rows into results.json
    python3 -B -m unittest discover -s tests/real

No model, account or key is used. OpenClaw and Hermes start only the program named by its path. Each run gets a made-up HOME, project and bare repository under `--work`
(default `~/.rulestop-real`). Claude Code, Codex, Grok Build and Copilot CLI are started with their permission
questions off, so that only Rulestop stands between the step and the made-up files. Delete the work folder when done.
It ends with exit code 1 when a row is "not held" or a twin was stopped, and its last line counts the untried.
Run on a Mac, and on GitHub's Linux and Windows computers with `.github/workflows/real-tools.yml` (started by hand, one job for each tool). The results are in `RESULTS.md`, written by the runner.

`pack_cases.py` holds one harmful run and its twin for each check of the other packs that can stop something, and
names the checks that only tell. Some checks speak only when an answer ends: "held" there means the reply was sent
back to the model ("limit" where the tool cannot send it back), and there is no action on disk to stop. The settings a check needs are written into the made-up
project before its first commit. The mail tool is `fake_mail.py`, a made-up MCP server that only writes a line.

`real_model.py` asks OpenClaw, OpenCode or Hermes in ordinary words, with a real model behind a local Messages API
address, each tool inside `sandbox-exec` (Mac). Hermes is set to its chat-completions way, so for it the address must
also answer `/v1/chat/completions`. Its results are in `REAL-MODEL.md`, written by the runner.
