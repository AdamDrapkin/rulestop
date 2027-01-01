"""company.py team: the whole team with one command. It shows what it will write and writes only after a yes.

  company.py team                  asks a few questions at a terminal, each with a usual answer
  company.py team --yes [--builders N] [--lead NAME] [--checker NAME] [--model M] [--may "..."]
                                   the same in one line, for an agent that does it for you
  company.py team                  without a terminal and without --yes: only shows what it would write

Members and files that are there are kept. Nothing here starts a session, changes a permission or spends anything."""
import json, os, subprocess, sys

import company
import company_members as members

OPTIONS = ("--builders", "--lead", "--checker", "--model", "--may")
MODEL = "your tool's usual model"
MAY = "read files, edit files in this project and run its tests"
MOST = 20


def options(rest):
    yes, got = False, {}
    while rest:
        word = rest.pop(0)
        if word == "--yes":
            yes = True
        elif word in OPTIONS and rest and word not in got and members.one_line(rest[0]):
            got[word] = members.one_line(rest.pop(0))
        else:
            raise company.Wrong("Use: company.py team [--yes] [--builders N] [--lead NAME] [--checker NAME] "
                                '[--model M] [--may "..."]. Nothing is written.')
    return yes, got


def number(word):
    if not (word.isdigit() and 1 <= int(word) <= MOST):
        raise company.Wrong("The number of builders is a whole number from 1 to %d. Nothing is written." % MOST)
    return int(word)


def there():
    """The records of the members that are there, by name."""
    return {who: members.record(who)[0] or {} for who in members.names()}


def usual_lead(team):
    tops = [who for who in team if team[who].get("answers_to") == "person"]
    named = [who for who in tops if who in company.settings()["leads"]]
    return (named or tops or ["lead"])[0]


def plan(team, got, ask):
    """(lead, checker, builders): those there stay, and the missing ones get a free name."""
    old_lead = usual_lead(team)
    others = lambda lead, checker: [who for who in team if who not in (lead, checker)]
    count = number(ask("How many builders do the work", got.get("--builders")
                       or str(len(others(old_lead, "checker")) or 2)))
    lead = members.checked(ask("Who leads them", got.get("--lead") or old_lead))
    checker = members.checked(ask("Who checks their work", got.get("--checker") or "checker"))
    builders, n = others(lead, checker), 1
    while len(builders) < count:
        who = "builder-%d" % n
        if who not in team and who not in (lead, checker):
            builders.append(who)
        n += 1
    return lead, checker, builders


def settings_for(lead, checker, builders):
    return dict(company.DEFAULTS, leads=[lead], helpers=builders + ([checker] if checker != lead else []),
                pushed_first=bool(company.git("remote")))


def show_plan(files, new, lead, kept, unsure, in_git):
    for path, _ in files:
        print("  %s company/%s" % ("keep" if os.path.exists(company.folder(*path.split("/"))) else "write", path))
    for who in new:
        print("  record %s, who answers to %s" % (who, "you" if who == lead else lead))
    if kept:
        print("  keep as they are: %s" % ", ".join(kept))
    if unsure:
        print("  still to be confirmed by you: %s" % ", ".join(unsure))
    print("  " + ("commit the new files in company/, and nothing else" if in_git else
                  "no commit: this folder is not a git project"))


def commit(made):
    """Commit the files this run made, with the project's own hooks. Nothing else that is staged goes in."""
    paths = ["company/" + path for path in made]
    for args in (["add", "--"] + paths, ["commit", "-q", "-m", "company", "--"] + paths):
        r = subprocess.run(["git", "-C", company.top()] + args, capture_output=True, text=True, timeout=120)
        if r.returncode:
            said = (r.stderr or r.stdout).strip().splitlines()
            print("Not committed (%s). Commit it yourself: git add company && git commit -m company"
                  % company.plain(said[0] if said else "git said no"))
            return
    print("Committed: %s." % ", ".join(paths))


def team(rest):
    yes, got = options(list(rest))
    asking = not yes and sys.stdin.isatty()
    ask = (lambda question, usual: members.ask(question, usual)) if asking else (lambda question, usual: usual)
    if os.path.exists(company.folder()) and not os.path.isdir(company.folder()):
        raise company.Wrong("There is a file called company where the team's folder goes. Move or rename it. "
                            "Nothing is written.")
    have = there()
    lead, checker, builders = plan(have, got, ask)
    wanted = list(dict.fromkeys([lead] + builders + [checker]))
    new = [who for who in wanted if who not in have]
    model = ask("Which model should the new ones use", got.get("--model") or MODEL) if new else MODEL
    may = ask("What may they do without asking you", got.get("--may") or MAY) if new else MAY
    unsure = [who for who, m in have.items() if m and not (m.get("model_confirmed_by") and m.get("may_confirmed_by"))]
    confirmer = None
    if asking and (new or unsure):
        confirmer = members.one_line(input("Your name, to record that you confirm model and permission "
                                           "(empty: nobody): ")) or None
        if confirmer and confirmer.lower() in set(wanted) | set(have):
            raise company.Wrong("A member does not confirm for itself. Nothing is written.")
    fresh = not os.path.isfile(company.folder("company.json"))
    start = settings_for(lead, checker, builders) if fresh else company.settings()
    files = company.company_files(start)
    in_git = company.git("rev-parse", "--git-dir") is not None
    missing = [path for path, _ in files if not os.path.exists(company.folder(*path.split("/")))]
    if not new and not (confirmer and unsure) and not missing:
        print("Nothing to add: the team is there.")
        return result()
    print("This is what will happen:")
    show_plan(files, new, lead, sorted(have), unsure, in_git)
    if not yes:
        if not asking:
            raise company.Wrong("Nobody to ask here, so Nothing is written. To do this, add --yes.")
        if members.ask("Type yes to do this").lower() != "yes":
            raise company.Wrong("Nothing is written.")
    made = company.write_company(start)
    for who in new:
        kept = {"name": who, "answers_to": "person" if who == lead else lead, "model": model, "may": may,
                "orders": members.usual(who), "model_confirmed_by": confirmer, "may_confirmed_by": confirmer,
                "awaits_first_order": True}
        company.write_record("orders/%s.md" % who, company.orders_head(who))
        if company.write_record("members/%s.json" % who, json.dumps(kept, indent=2) + "\n"):
            members.show(kept, footer=False)
    if confirmer:
        for who in unsure:
            kept = dict(have[who])
            for key in ("model_confirmed_by", "may_confirmed_by"):
                kept[key] = kept.get(key) or confirmer
            company.write_record("members/%s.json" % who, json.dumps(kept, indent=2) + "\n", only_new=False)
    if new:
        print("Open one session of your tool for each of them in the project folder, and paste its message. This "
              "command started none and changed no permission.")
    if in_git and made:
        commit(made)
    elif not in_git:
        print("No commit: this folder is not a git project.")
    result()


def result():
    """The last line: what company.py check finds."""
    everyone, faults = members.faults()
    if not faults:
        print("Nothing is missing, in %d members checked." % len(everyone))
    elif all(f.endswith("confirmed by nobody") for f in faults):
        print("The team of %d is set up. One thing is left for you: confirm model and permission, by running "
              "company.py team in your own terminal." % len(everyone))
    else:
        for fault in faults:
            print("- " + fault)
        print("The team is set up; company.py check still misses %d things, named above." % len(faults))
# rulestop: whole
