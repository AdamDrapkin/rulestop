"""company.py's records kept on branches of a shared remote, so that separate clones see one another.

  company/claim/JOB   one for each claim: claim.json, and report.md once one is written. Only the first push can
                      make it, because every claim is its own commit with no parent.
  company/orders      everything else under company/ (orders, members, may-clear words), one file for each

Only git plumbing is used: no index, HEAD, working file or local branch is touched. Nothing is ever forced. When the
remote cannot be reached, nothing is taken or written here instead."""
import json, os, random, subprocess, time, uuid

ORDERS = "refs/heads/company/orders"
CLAIMS = "refs/heads/company/claim/"
# claims/JOB.json and reports/JOB.md are files on the job's own branch
ON_CLAIM = {"claims": (".json", "claim.json"), "reports": (".md", "report.md")}
ENV = {"GIT_TERMINAL_PROMPT": "0", "GIT_AUTHOR_NAME": "company.py", "GIT_AUTHOR_EMAIL": "company@localhost",
       "GIT_COMMITTER_NAME": "company.py", "GIT_COMMITTER_EMAIL": "company@localhost"}


class Shared:
    def __init__(self, remote, wrong):
        self.remote, self.Wrong = remote, wrong
        if not isinstance(remote, str) or remote not in self.git("remote").split():
            raise wrong("company/company.json says shared: %r, and this clone has no remote of that name. Nothing was "
                        "taken or written." % remote)
        if remote.startswith("-"):      # git would read it as an option
            raise wrong("company/company.json says shared: %r, and a remote's name that starts with - is not used. "
                        "Nothing was taken or written." % remote)

    # --- git

    def run(self, args, text=None):
        """(exit code, what it printed, what it complained of). No hook or monitor of the folder is run."""
        try:
            r = subprocess.run(["git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=" + os.devnull] + list(args),
                               input=None if text is None else text.encode("utf-8"), capture_output=True, timeout=30,
                               env=dict(os.environ, **ENV), **({} if text is not None else {"stdin": subprocess.DEVNULL}))
        except (OSError, subprocess.TimeoutExpired) as e:
            return -1, "", str(e)
        return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")

    def git(self, *args, text=None):
        code, out, err = self.run(args, text)
        if code:
            raise self.Wrong("Git would not do it, so nothing was taken or written. Try again. git said: " + err.strip())
        return out

    def unreachable(self, said):
        return self.Wrong("The remote %s could not be reached, so nothing was taken or written. Try again.\n%s"
                          % (self.remote, said.strip()))

    def tips(self, pattern):
        """{branch: commit} on the remote now."""
        code, out, err = self.run(["ls-remote", "--refs", self.remote, pattern])
        if code:
            raise self.unreachable(err)
        return dict(reversed(line.split("\t", 1)) for line in out.splitlines())

    def fetch(self, found):
        """Bring the objects of these branches here. No ref is written, and not FETCH_HEAD."""
        need = [ref for ref, sha in found.items() if self.run(["cat-file", "-e", sha + "^{commit}"])[0]]
        if need:
            code, _, err = self.run(["fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules",
                                     "--refmap=", self.remote] + need)
            if code:
                raise self.unreachable(err)

    def tip(self, ref):
        """The commit at the top of a branch of the remote, fetched; None where there is no such branch."""
        for _ in range(5):
            sha = self.tips(ref).get(ref)
            if sha is None:
                return None
            self.fetch({ref: sha})
            if not self.run(["cat-file", "-e", sha + "^{commit}"])[0]:
                return sha
        raise self.Wrong("%s changes too fast to be read. Nothing was taken or written. Try again." % ref)

    def show(self, commit, path):
        if commit is None:
            return None
        code, out, _ = self.run(["cat-file", "blob", "%s:%s" % (commit, path)])
        return None if code else out

    def entries(self, tree):
        """{name: (mode, type, object)} of one tree."""
        got = {}
        for line in self.git("ls-tree", "-z", tree).split("\0") if tree else []:
            if line:
                about, name = line.split("\t", 1)
                got[name] = tuple(about.split())
        return got

    def tree(self, old, parts, blob):
        """The tree old with the file at parts set to blob, or taken out where blob is None."""
        got = self.entries(old)
        if len(parts) > 1:
            below = got.get(parts[0])
            sub = self.tree(below[2] if below else None, parts[1:], blob)
            got[parts[0]] = ("040000", "tree", sub)
        elif blob is None:
            got.pop(parts[0], None)
        else:
            got[parts[0]] = ("100644", "blob", blob)
        return self.git("mktree", "-z", text="".join("%s %s %s\t%s\0" % (got[n] + (n,)) for n in got)).strip()

    def commit(self, parent, path, content, what):
        """A commit on parent with one file changed. The nonce keeps two writers from making the very same commit,
        which git would take from both of them without a word."""
        blob = None if content is None else self.git("hash-object", "-w", "--stdin", text=content).strip()
        tree = self.tree(parent + "^{tree}" if parent else None, path.split("/"), blob)
        message = "%s\n\nat %.6f, nonce %s\n" % (what, time.time(), uuid.uuid4().hex)
        return self.git("commit-tree", tree, *(["-p", parent] if parent else []), text=message).strip()

    def push(self, spec, flags):
        """Push one refspec, never forced. (did git report one of these flags for it, what it said)"""
        code, out, err = self.run(["push", "--porcelain", "--no-follow-tags", "--no-recurse-submodules",
                                   self.remote, spec])
        ok = code == 0 and any(line[:1] in flags and "\t" + spec + "\t" in line for line in out.splitlines())
        return ok, (out + err).strip()

    def change(self, ref, path, edit, what):
        """Put a new commit on top of a branch. edit(tip) gives (True, new content or None) or (False, _) to leave
        it. A refused push means somebody was first: read again and redo on top of theirs."""
        end, stuck, last = time.time() + 90, 0, None
        while True:
            tip = self.tip(ref)
            wanted, content = edit(tip)
            if not wanted:
                return False
            new = self.commit(tip, path, content, what)
            ok, said = self.push("%s:%s" % (new, ref), "* ")
            if ok:
                return True
            try:
                now = self.tip(ref)
            except self.Wrong:
                raise self.Wrong("The connection to %s broke while writing, so it is not known whether it arrived. Look "
                                 "again before you repeat it.\n%s" % (self.remote, said))
            if now and not self.run(["merge-base", "--is-ancestor", new, now])[0]:
                return True                  # it arrived, only the answer was lost
            stuck = stuck + 1 if now == last else 0
            last = now
            if stuck >= 8 or time.time() > end:
                raise self.Wrong("%s would not take the write, so nothing was written. Try again.\n%s"
                                 % (self.remote, said))
            time.sleep(random.uniform(0.02, 0.2) * (1 + stuck))

    # --- the records

    def place(self, rel):
        """(branch, path on it) of a record."""
        part, _, file = rel.partition("/")
        if part in ON_CLAIM and file.endswith(ON_CLAIM[part][0]):
            return self.claim_ref(file[:-len(ON_CLAIM[part][0])]), ON_CLAIM[part][1]
        return ORDERS, rel

    def claim_ref(self, job):
        if ".." in job or job.endswith(".") or job.endswith(".lock"):
            raise self.Wrong("%s cannot be the name of a branch. Give the job another name." % job)
        return CLAIMS + job

    def read(self, rel):
        ref, path = self.place(rel)
        tip = self.tip(ref)
        text = self.show(tip, path)
        if text is None and tip is not None and path == "claim.json":
            return ""                        # the branch is there, so nobody else can claim: a damaged claim
        return text

    def create(self, ref, path, content):
        """Make a claim branch. True only for the one whose push made it."""
        said = ""
        for attempt in range(6):
            if self.tip(ref):
                return False
            new = self.commit(None, path, content, "claim " + ref[len(CLAIMS):])
            ok, said = self.push("%s:%s" % (new, ref), "*")
            if ok:
                return True
            try:
                now = self.tip(ref)
            except self.Wrong:
                raise self.Wrong("The connection to %s broke while claiming, so it is not known whether the claim "
                                 "arrived. Run company.py claims before you start.\n%s" % (self.remote, said))
            if now:
                return now == new            # ours, where only the answer was lost
            time.sleep(random.uniform(0.05, 0.3) * (attempt + 1))
        raise self.Wrong("%s would not take the claim, so nothing was taken. Try again.\n%s" % (self.remote, said))

    def write(self, rel, text, only_new=True):
        ref, path = self.place(rel)
        if ref == ORDERS:
            return self.change(ref, path, lambda tip: (not (only_new and self.show(tip, path) is not None), text),
                               "write " + rel)
        if only_new:
            return self.create(ref, path, text)

        def on_top(tip):
            if tip is None:
                raise self.Wrong("Nobody holds %s any more. Nothing was written." % ref[len(CLAIMS):])
            if path == "claim.json":
                had = self.show(tip, path)
                if had is None or json.loads(had).get("by") != json.loads(text).get("by"):
                    raise self.Wrong("%s is held by somebody else now. Nothing was written." % ref[len(CLAIMS):])
            return True, text
        return self.change(ref, path, on_top, "write " + rel)

    def change_text(self, rel, edit, head=""):
        """edit(old text) in place of the record, redone on top where somebody else was first."""
        ref, path = self.place(rel)

        def more(tip):
            old = self.show(tip, path)
            return True, edit(head if old is None else old)
        self.change(ref, path, more, "add to " + rel)

    def list(self, sub):
        if sub in ON_CLAIM:
            found = self.tips(CLAIMS + "*")
            self.fetch(found)
            end, file = ON_CLAIM[sub]
            return sorted(ref[len(CLAIMS):] + end for ref, sha in found.items()
                          if sub == "claims" or self.show(sha, file) is not None)
        tip = self.tip(ORDERS)
        if tip is None:
            return []
        code, out, _ = self.run(["ls-tree", "-z", "--name-only", "%s:%s" % (tip, sub)])
        return [] if code else sorted(n for n in out.split("\0") if n)

    def remove(self, rel):
        ref, path = self.place(rel)
        if ref == ORDERS:
            return self.change(ref, path, lambda tip: (self.show(tip, path) is not None, None), "remove " + rel)
        elif path == "claim.json" and self.tips(ref):
            # Freeing a claim: the branch goes, with its proof and report. Only free() asks for this, after a yes.
            ok, said = self.push(":" + ref, "-")
            if not ok:
                raise self.Wrong("The claim could not be deleted on %s. Look with company.py claims and try again.\n%s"
                                 % (self.remote, said))
# rulestop: whole
