"""Rulestop for Hermes Agent. It holds no check of its own: each hook asks scripts/adapt.py, which runs the same
checks as in every other tool. connect.py puts this folder into Hermes' plugins folder, writes settings.json beside it
and enables it in config.yaml. No packages."""
import json, os, signal, subprocess, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
NO_RUN = "Action stopped: the check could not run. What to do: tell the person."
LATE = "Action stopped: the check did not answer in time. What to do: try it once more, then tell the person."
# Hermes blocks a hook after 30 seconds by default, and with plugins.hook_callback_timeout at 0 never. The check
# answers by itself after 9, and this is the last word before theirs
LIMIT = 12
NOBODY = " Nobody can be asked here (Hermes would not put this to a person), so the action was not run."


class Moved(Exception):
    """The folder the action runs in was itself connected to Hermes before, under a different path: it moved or
    was renamed, and Hermes' own settings (outside the project) still name the old one."""


def project_root_of(folder):
    """The nearest folder at or above `folder` that holds a .rulestop/: self contained, a copy of lib.project()'s
    own climb, since this file imports nothing from scripts/."""
    here = os.path.realpath(folder)
    while not os.path.isdir(os.path.join(here, ".rulestop")):
        up = os.path.dirname(here)
        if up == here:
            return None
        here = up
    return here


def connected_elsewhere(cwd):
    root = project_root_of(cwd)
    return bool(root) and os.path.isfile(os.path.join(root, ".rulestop", "state", "connect-elsewhere", "hermes.json"))


def settings():
    with open(os.path.join(HERE, "settings.json"), encoding="utf-8") as f:
        return json.load(f)


def folder(args, task_id):
    """Where a command would run: its workdir, else where the shell's last cd left it, else the folder Hermes works in
    (not this process's: a one-shot run is served by a background gateway)."""
    base = None
    try:
        from tools.terminal_tool import tool_session_cwd
        base = tool_session_cwd(task_id)
    except Exception:
        pass
    if not base:
        try:
            from agent.runtime_cwd import resolve_agent_cwd
            base = str(resolve_agent_cwd())
        except Exception:
            base = os.getcwd()
    workdir = args.get("workdir") if isinstance(args, dict) else None
    return os.path.normpath(os.path.join(base, os.path.expanduser(str(workdir)))) if workdir else base


def project_of(projects, cwd):
    """The connected project the action is in; an action elsewhere is checked by the first one's rules, unless
    this very folder was itself connected before and simply is not the one Hermes would otherwise guess: then
    its own rules may not be skipped for another project's, so this is refused instead (Moved)."""
    real = os.path.realpath(cwd)
    found = next((p for p in projects if real == p or real.startswith(p + os.sep)), None)
    if found:
        return found
    if connected_elsewhere(cwd):
        raise Moved()
    return projects[0]


class Late(Exception):
    pass


def stop(process):
    """Ours and what it started: its own group, or its tree on Windows."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, timeout=5)
        else:
            os.killpg(process.pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):
        pass                                            # already gone


def ask(event, data, cwd):
    said = settings()
    process = subprocess.Popen([said["python"], "-BEsS", said["script"], "hermes", event, "--project",
                                project_of(said["projects"], cwd)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                               start_new_session=os.name != "nt")
    try:
        out, _ = process.communicate(json.dumps(data), timeout=LIMIT)
    except subprocess.TimeoutExpired:
        raise Late()
    finally:
        if process.poll() is None:
            stop(process)
            try:
                process.communicate(timeout=2)
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
    if process.returncode:
        raise RuntimeError("the check ended with %d" % process.returncode)
    return json.loads(out)


def a_person_can_answer():
    """Hermes says yes to a plugin's question by itself with approvals off or --yolo, and where an unattended mode is
    set to approve. These are its own tests for that; if they cannot be asked, nobody is taken to be there."""
    try:
        from approval.gate import _unattended_contexts, is_approval_bypass_active
        return not is_approval_bypass_active() and not _unattended_contexts()
    except Exception:
        return False


def block(why):
    return {"action": "block", "message": why}


def decide(tool_name, args, task_id, session_id):
    cwd = folder(args, task_id)
    out = ask("pre", {"sessionId": session_id or task_id, "cwd": cwd, "toolName": tool_name, "params": args}, cwd)
    if out.get("allow") is True and len(out) == 1:
        return None
    question = out.get("ask")
    if isinstance(question, str) and question:
        if a_person_can_answer():      # a new key each time, so that one "always" never answers the next question
            return {"action": "approve", "message": question, "rule_key": "rulestop:" + uuid.uuid4().hex}
        return block(question + NOBODY)
    reason = out.get("reason")
    return block(reason if out.get("block") is True and isinstance(reason, str) and reason else NO_RUN)


def pre_tool_call(tool_name="", args=None, task_id="", session_id="", **_):
    """Only a clear yes from our program lets an action through: anything else, and anything that goes wrong, stops
    it. Hermes itself lets an action run when its own handling of a hook fails, so nothing may leave here."""
    try:
        return decide(tool_name, args, task_id, session_id)
    except Moved:
        return block("Action stopped: this project seems to have moved or been renamed since it was connected "
                      "to Hermes: Hermes' own settings still name the old path. What to do: run, from its new "
                      "place: python3 path/to/rulestop/scripts/connect.py hermes")
    except Late:
        return block(LATE)
    except BaseException:
        return block(NO_RUN)


def how_it_ended(args, result, status):
    """Only what says how an action ended: never what a command printed or a file held."""
    try:
        said = json.loads(result) if isinstance(result, str) else result
        code = said.get("exit_code")
    except (ValueError, AttributeError):
        code = None
    if isinstance(args, dict) and args.get("background"):
        code = None                                     # still running: its start says 0
    return {"exit_code": code, "status": status}


def post_tool_call(tool_name="", args=None, result=None, task_id="", session_id="", status="", **_):
    """What ran is kept for the check on the reply; an error here holds nothing up."""
    if status == "blocked":
        return
    try:
        cwd = folder(args, task_id)
        ask("post", {"sessionId": session_id or task_id, "cwd": cwd, "toolName": tool_name, "params": args,
                     "result": how_it_ended(args, result, status)}, cwd)
    except Exception:
        pass                                            # one line is missing, so a report of it counts as not proven


def back(session_id, text, again):
    """Why this reply breaks a written rule, or None. An error holds no reply up."""
    try:
        cwd = folder(None, session_id)
        out = ask("stop", {"sessionId": session_id, "cwd": cwd, "stopHookActive": again,
                           "lastAssistantMessage": text}, cwd)
        return out.get("revise")
    except Exception:
        return None


def pre_verify(session_id="", final_response="", attempt=0, **_):
    """Hermes runs this only after a turn that edited files: the reply goes back to the model for one more pass."""
    why = back(session_id, final_response, attempt > 0)
    return {"action": "continue", "message": why} if why else None


def transform_llm_output(response_text="", session_id="", **_):
    """Every finished reply. Hermes offers no way to send it back from here, so the reason is put under it, where the
    person reads it; the model reads it with the conversation at its next turn."""
    why = back(session_id, response_text, False)
    if not why:
        return None
    why = why.replace(" The person has already seen the reply: send only the corrected lines.", "")
    return response_text + "\n\nRulestop, on the reply above: " + why


def register(ctx):
    for name, run in (("pre_tool_call", pre_tool_call), ("post_tool_call", post_tool_call),
                      ("pre_verify", pre_verify), ("transform_llm_output", transform_llm_output)):
        ctx.register_hook(name, run)
