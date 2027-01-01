"""The "proof" check of the Web pages pack. The person names a proof file in a folder of its own; it lists the evidence
that the page was looked at. The stamp holds a fingerprint of the page's source and of each piece of evidence, so a
change made afterwards voids it. It cannot see whether a report is true or whether anyone looked.

    python3 proof.py stamp    refused while a piece of evidence is missing, empty or older than the page
    python3 proof.py check    what a deploy would be told
"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/../../scripts/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import hashlib, json, os, stat, sys, time

if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "scripts"))

import behind, lib, packs

# build output, installed code and the tools' own folders: not the page's source unless the person names one
LEFT_OUT = {".git", ".rulestop", ".claude", "node_modules", "dist", "build", "out", "target", "coverage", "_site",
            ".next", ".nuxt", ".output", ".svelte-kit", ".astro", ".vercel", ".netlify", ".wrangler", ".cache",
            "__pycache__", ".venv", "venv"}
FILES, SOURCE_BYTES, EVIDENCE_BYTES, SECONDS = 2000, 100_000_000, 300_000_000, 4
AHEAD = 120                                              # seconds a file's date may run ahead of the clock
GRAIN = 0.05                        # seconds: file dates and the clock move in steps, on Windows about 0.016 apart


class No(Exception):
    """Why there is no pass, in plain words."""


def digest(path, room, until):
    """(sha256, what is left of the room). Only a plain file is opened, and no more than the limits."""
    s = os.stat(path)
    if not stat.S_ISREG(s.st_mode):
        raise No("not read: %s is not a plain file" % shown(path))
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            part = f.read(1 << 20)
            room -= len(part)
            if room < 0 or time.time() > until:
                raise No("not read: too much to read (%s)" % shown(path))
            if not part:
                return h.hexdigest(), room
            h.update(part)


def shown(path):
    return os.path.relpath(path, lib.project()).replace("\\", "/")


def inside(path, folder):
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def places(settings):
    """(the proof file, its folder, the source folders as named)"""
    top = lib.project()
    proof = os.path.normpath(os.path.join(top, str(settings.get("proof")).strip()))
    folder = os.path.dirname(proof)
    named = sorted({str(n).strip() for n in settings.get("source") or [] if str(n).strip()}) or ["."]
    if not inside(folder, top) or folder == top or os.path.realpath(folder) != folder \
            or any(inside(os.path.normpath(os.path.join(top, n)), folder) for n in named):
        raise No('the proof file needs a folder of its own inside the project, such as "proof/ready.json"')
    return proof, folder, named


def source(named, leave, until):
    """(fingerprint, date of the last change, the file last changed)"""
    top, found = lib.project(), {}

    def unread(e):
        raise No("not read: %s" % shown(e.filename))

    def take(path):
        if len(found) >= FILES or time.time() > until:
            raise No("not read: more than %d files, or too slow; name the source folders under \"source\"" % FILES)
        found[shown(path)] = path

    for name in named:
        start = os.path.normpath(os.path.join(top, name))
        if not inside(start, top) or not os.path.exists(start):
            raise No("not read: the source folder %s is not in the project" % name)
        if os.path.isfile(start):
            take(start)
            continue
        for d, dirs, files in os.walk(start, onerror=unread):
            keep = []
            for x in sorted(dirs):
                path = os.path.join(d, x)
                if x.lower() in LEFT_OUT or path == leave:
                    continue
                if os.path.islink(path):
                    raise No("not read: %s is a link to a folder; name the real folder under \"source\"" % shown(path))
                keep.append(x)
            dirs[:] = keep
            for x in sorted(files):                      # notes in the top folder are not the page
                if x not in (".DS_Store", "Thumbs.db") and not (d == top and x.lower().endswith(".md")):
                    take(os.path.join(d, x))
    if not found:
        raise No("not read: there is no file in the source folders")
    whole, newest, last, room = hashlib.sha256(), 0, "", SOURCE_BYTES
    for name in sorted(found):
        try:
            one, room = digest(found[name], room, until)
            changed = os.stat(found[name]).st_mtime
        except OSError:
            raise No("not read: %s" % name)
        whole.update(name.encode("utf-8", "surrogateescape") + b"\0" + one.encode() + b"\0")
        if changed > newest:
            newest, last = changed, name
    return whole.hexdigest(), newest, last


def listed(proof):
    try:
        with open(proof, encoding="utf-8-sig") as f:
            d = json.loads(f.read(1_000_000))
        names = d["evidence"]
        if not isinstance(names, list) or not all(isinstance(n, str) and n.strip() for n in names):
            raise ValueError
    except OSError:
        raise No("there is no proof file at %s" % shown(proof))
    except (ValueError, KeyError, TypeError):
        raise No('the proof file %s does not read as {"evidence": ["a file beside it", ...]}' % shown(proof))
    if not names:
        raise No("the proof file %s lists no evidence" % shown(proof))
    return d, names


def evidence(proof, folder, names, until):
    """{name: (sha256, date)}"""
    out, room = {}, EVIDENCE_BYTES
    for name in names:
        path = os.path.normpath(os.path.join(folder, name))
        real = os.path.realpath(path)
        if not inside(real, folder) or real in (folder, proof):
            raise No("the evidence %s is outside the proof file's folder, or is the proof file" % name)
        if not os.path.isfile(path):
            raise No("the evidence %s is not there" % name)
        s = os.stat(path)
        if s.st_size < 4096:
            with open(path, "rb") as f:
                if not f.read().strip():
                    raise No("the evidence %s is empty" % name)
        sha, room = digest(path, room, until)
        out[name] = (sha, s.st_mtime)
    return out


def look(settings):
    """(the stamp the page would get now, the proof file's content, its path, evidence, last change)"""
    until = time.time() + SECONDS
    try:
        proof, folder, named = places(settings)
        d, names = listed(proof)
        had = evidence(proof, folder, names, until)
        print_, newest, last = source(named, folder, until)
    except OSError as e:
        raise No("not read: %s" % (e.strerror or type(e).__name__))
    stamp = {"source": print_, "folders": named, "evidence": {n: had[n][0] for n in sorted(had)}}
    return stamp, d, proof, had, (newest, last)


def mark(stamp):
    return hashlib.sha256(json.dumps(stamp, sort_keys=True).encode()).hexdigest()


def problem(settings):
    """What a deploy is told, or "" when the stamp holds for the page as it is."""
    try:
        now, d = look(settings)[:2]
    except No as e:
        return str(e)
    old = d.get("stamp")
    if not isinstance(old, dict):
        return "there is no stamp yet"
    if old.get("source") != now["source"]:
        return "the stamp is void: the page changed after it"
    if old.get("folders") != now["folders"]:
        return "the stamp is void: the source folders named in the settings changed"
    if old.get("evidence") != now["evidence"]:
        return "the stamp is void: the evidence changed after it"
    with lib.State("web-proof") as st:                   # only the stamp command writes this list
        if mark(old) not in st.get("stamps", []):
            return "the stamp was not written by the stamp command here"
    return ""


def stamp(settings):
    """(lines to print, exit code)"""
    now, d, proof, had, (newest, last) = look(settings)
    for name, (_, date) in had.items():
        if date > time.time() + AHEAD:
            raise No("the evidence %s is dated in the future" % name)
        if date < newest - GRAIN:
            raise No("the evidence %s is older than the last change to the page (%s)" % (name, last))
    with lib.State("web-proof") as st:
        seen = st.get("seen", {})
        old = [n for n, (sha, _) in had.items() if seen.get(sha, now["source"]) != now["source"]]
        if len(old) == len(had):
            raise No("every piece of evidence is the same as in the stamp of an earlier page, only their dates "
                     "changed; look at the page again and make them anew")
        seen.update({sha: now["source"] for sha, _ in had.values()})
        st["seen"] = dict(list(seen.items())[-500:])
        st["stamps"] = (st.get("stamps", []) + [mark(now)])[-100:]
    d["stamp"] = now
    lib.write_whole(proof, json.dumps(d, indent=2) + "\n")
    out = ["Stamped %s: the page as it is now, %d piece(s) of evidence." % (shown(proof), len(had))]
    if old:
        out.append("The same as for an earlier page, byte for byte: %s. Say so to the person." % ", ".join(old))
    out.append("This does not show that a report is true or that anyone looked.")
    return out


def main(argv):
    argv, elsewhere = behind.only_here(argv, lib.project())
    if elsewhere:
        print(elsewhere)
        return 2
    if argv not in (["stamp"], ["check"]):
        print(__doc__)
        return 2
    settings = packs.settings("web-pages")
    if not lib.is_set_up() or not str(settings.get("proof") or "").strip():
        print('No proof file is named here. The person names one under "proof" for web-pages in .rulestop/packs.json.')
        return 2
    if argv == ["check"]:
        gone = problem(settings)
        print("Not stamped: %s." % gone if gone else "The stamp holds for the page as it is now.")
        return 1 if gone else 0
    try:
        print("\n".join(stamp(settings)))
    except No as e:
        print("Not stamped: %s." % e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
