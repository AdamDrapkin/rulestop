"""The site folders a person named, for the Web pages pack: each link on a page goes somewhere, and what was changed in
an answer is looked at again when the answer ends, with the person's own build command. Loaded only when "site_folders"
names a folder. Nothing is fetched and no address outside the site is asked.
checks.py puts its own functions in WEB before it calls anything here."""
import contextlib, hashlib, html, json, os, re, subprocess, time
from urllib.parse import unquote

import lib, packs

WEB = None
NAME = "web-pages"
MOST_LINKS, MOST_FILES = 500, 200
BUILD_SECONDS, KEEP_FREE = 9, 2       # the hook that reads an answer has 12 seconds for every pack
PLAIN = (".html", ".htm")
SHOWN_FROM = ("public", "static")     # folders whose content a site shows from its top
HOST_RULES = ("_redirects", "netlify.toml", "vercel.json", ".htaccess", "firebase.json", "staticwebapp.config.json",
              "nginx.conf")
SERVERS = ("app.py", "main.py", "server.py", "wsgi.py", "manage.py", "server.js", "app.js", "server.ts", "main.go", "config.ru")
MADE_LATER = re.compile(r"(?i)(?:^|/)(?:sitemap[\w-]*\.xml|(?:feed|rss|atom|index)\.xml)$|^/(?:api|cgi-bin|\.netlify|_vercel|wp-[\w-]+)(?:/|$)")
HREF = re.compile(r"""(?is)<(?:a|area)\b[^>]*?\shref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""")
MADE_BY_PROGRAM = re.compile(r"\{\{|\{%|<%|<\?php|<\?=|\$\{")


# ---------- the folders ----------
def folder_of(name, settings):
    """The named folder this file is in ("" for the whole project), or None."""
    found = []
    for one in settings.get("site_folders") or []:
        top = os.path.normpath(str(one).strip() or "\0").replace("\\", "/")
        if top == ".":
            top = ""
        if top.startswith(("..", "/", "\0")):
            continue
        if not top or name.startswith(top + "/"):
            found.append(top)
    if name.startswith("..") or name.split("/")[0] in (".git", ".rulestop", ".claude"):
        return None
    return max(found, key=len) if found else None


def kind(name, settings):
    """As the pack's own kind, read from inside the named folder: a site kept in examples/shop is still a site."""
    top = folder_of(name, settings)
    if top is None or name == str(settings.get("facts") or ""):
        return None
    return WEB["kind"](name[len(top) + 1:] if top else name, settings)


# ---------- links ----------
def there(path, own):
    """The file this path would show, or None. A folder shows its index; a host may leave .html out of an address."""
    if path == own or os.path.isfile(path):
        return path
    if not path.endswith("/"):
        stem = path[:-5] if path.lower().endswith(".html") else path
        for ext in WEB["PAGE_TYPES"]:                     # the page itself, or the source it is made from
            if stem + ext == own or os.path.isfile(stem + ext):
                return stem + ext
    for ext in WEB["PAGE_TYPES"]:
        index = os.path.join(path, "index" + ext)
        if index == own or os.path.isfile(index):
            return index
    return None


def holds(body, mark):
    """True when the page has a place of that name, or a script on it speaks of one."""
    if re.search(r"""(?i)\s(?:id|name)\s*=\s*["']?%s(?=["'\s>/])""" % re.escape(mark), body):
        return True
    return "#include" in body or any(mark in s for s in re.findall(r"(?is)<script\b[^>]*>(.*?)</script", body))


def by_the_host(path, top):
    """True when a rule of the host, or a server in the project, may answer an address no file stands for."""
    first = path.strip("/").split("/")[0]
    for folder in dict.fromkeys((lib.project(), os.path.join(lib.project(), top))):
        for n in HOST_RULES:
            rules = lib.read(os.path.join(folder, n))
            if rules and (first and first in rules or re.search(r"/\*|/\(\.\*\)|\"\*\*\"", rules)):
                return True
        if not os.path.splitext(path)[1] and any(os.path.isfile(os.path.join(folder, n)) for n in SERVERS):
            return True
    return False


def dead_links(name, body, settings):
    """The links of a plain HTML page that lead nowhere inside the site. A page that a program still fills in, or one
    that says its addresses start elsewhere, is not judged."""
    top = folder_of(name, settings)
    if top is None or not name.lower().endswith(PLAIN) or len(body) > WEB["PAGE_LIMIT"]:
        return []
    source = re.sub(r"(?is)<(script|style|template)\b[^>]*>.*?</\1\s*>", " ", WEB["without_code"](body, "markup"))
    if re.match(r"\s*---\s*\n", body) or MADE_BY_PROGRAM.search(source) or re.search(r"(?i)<base\b[^>]*\bhref", source):
        return []
    project = lib.project()
    own = os.path.join(project, name).replace("\\", "/")
    here, site = os.path.dirname(own), os.path.join(project, top).replace("\\", "/").rstrip("/")
    tops, at = [], here
    while at == site or at.startswith(site + "/"):       # the site may start anywhere from the named folder down
        tops.append(at)
        at = os.path.dirname(at)
    tops += ["%s/%s" % (f, s) for f in dict.fromkeys((site, project.replace("\\", "/"))) for s in SHOWN_FROM]
    routed = re.search(r"""(?i)<script\b[^>]*\bsrc=["']/?src/|\bid=["'](?:root|app|__next)["']""", body)
    out = []
    for found in list(HREF.finditer(source))[:MOST_LINKS]:
        said = html.unescape(next((g for g in found.groups() if g is not None), "")).strip()
        if re.match(r"(?i)file:", said):                  # opens on this computer only
            out.append(said)
            continue
        if said in out or re.match(r"(?i)[a-z][a-z0-9+.-]*:|//", said):
            continue
        path, _, mark = said.partition("#")
        path = unquote(path.partition("?")[0]).replace("\\", "/")
        target = own
        if path:
            if MADE_LATER.search(path):
                continue
            roots = tops if path.startswith("/") else [here]
            tail = "/" if path.endswith("/") else ""
            target = next((t for t in (there(os.path.normpath(r + "/" + path).replace("\\", "/") + tail, own)
                                       for r in roots) if t), None)
            if not target:
                if not (routed and not os.path.splitext(path)[1]) and not by_the_host(path, top):
                    out.append(said)
                continue
        mark = unquote(mark)
        if not mark or mark.lower() == "top" or re.search(r"[/=!:?&]", mark) or not target.lower().endswith(PLAIN):
            continue
        text = body if target == own else lib.read(target)
        if not holds(text, mark) and not MADE_BY_PROGRAM.search(text):
            out.append(said)
    return out


# ---------- one edit ----------
def mark_of(path):
    try:
        s = os.stat(path)
        return "%d-%d" % (s.st_mtime_ns, s.st_size)
    except OSError:
        return ""


def state(d):
    return lib.State("web-site-" + str(d.get("session_id") or "none"))


def faults(name, body, how, settings):
    """[[check, item]] of one page of a site: what a visitor would trip over."""
    found = WEB["problems"](name, body, how, settings, []) if how else set()
    return [[c, i] for c, i in sorted(found) if c in ("placeholder", "picture")] \
        + [["links", i] for i in dead_links(name, body, settings)]


def edited(d, name, old, new, how, settings):
    """Before a file of the site is written: note it for the end of the answer, and give the links this edit adds that
    lead nowhere. They are only said here: the page they lead to may be the next one to be written."""
    before = faults(name, old, how, settings) if how and old else []
    with state(d) as st:
        pages = st.setdefault("pages", {})
        if name not in pages and len(pages) < MOST_FILES:
            pages[name] = {"was": mark_of(os.path.join(lib.project(), name)), "had": before}
        had = [i for c, i in before if c == "links"]
        told = st.setdefault("told", [])
        gone = [l for l in (dead_links(name, new, settings) if how else []) if l not in had and l not in told]
        st["told"] = (told + gone)[-200:]
    if not gone:
        return []
    return [("links", "Change", "a link leads nowhere in the site as it is now: %s (%s)." % (WEB["few"](gone), name),
             "Write the page it leads to before you end, or correct the link.", "watch")]


# ---------- the end of an answer ----------
def note(d, line):
    """For the person, with this answer. The agent is not sent back for it."""
    with lib.State("unchecked-" + str(d.get("session_id") or "none")) as st:
        st.setdefault("notes", []).append(line)


def tail(out):
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out.decode("utf-8", "replace"))
    text = re.sub(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]", " ", text)
    lines = [" ".join(l.split()) for l in text.split("\n") if l.strip()][-5:]
    return lib.mask(" / ".join(lib.shown(l) for l in lines))[-400:]


def build(command, seconds):
    """(exit code or None when it did not end in time, its last lines)"""
    import merge
    p = merge.launch(command, lib.project())
    try:
        out = p.communicate(timeout=seconds)[0]
        return p.returncode, tail(out)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(OSError):
            merge.kill(p)
        with contextlib.suppress(subprocess.TimeoutExpired):
            p.communicate(timeout=1)
        return None, ""


def built(d, st, settings):
    """The finding of a build that failed, or None. It never runs without the person's yes on this computer."""
    command = str(settings.get("build") or "").strip()
    if not command:
        return None
    if not lib.approved(command):
        with lib.State(NAME) as once:
            first = once.get("unapproved") != command
            once["unapproved"] = command
        if first:
            note(d, "the build command `%s` of this project is not approved on this computer, so it did not run. If it is "
                    "yours, run in your own terminal, from the project folder: %s" % (lib.shown(command), lib.approve_line()))
        return None
    if st.get("slow") == command:
        return None
    left = lib.REPLY_ENDS - time.monotonic() - KEEP_FREE if lib.REPLY_ENDS else BUILD_SECONDS
    seconds = min(BUILD_SECONDS, left)
    if seconds < 1:
        note(d, "there was no time left to run your build command, so it is not known whether the site builds.")
        return None
    try:
        code, said = build(command, seconds)
    except OSError as e:
        note(d, "your build command could not be started (%s), so it is not known whether the site builds." % type(e).__name__)
        return None
    lib.log(NAME, "build", "%s | %s" % (lib.shown(command), "not finished" if code is None else "exit %d" % code))
    if code is None:
        st["slow"] = command
        note(d, "your build command did not end within %d seconds and was stopped, so it is not known whether the site "
                "builds. It is not started again in this session." % seconds)
        return None
    if code:
        return ("build", "the site does not build: `%s` ended with code %d%s" % (
            lib.shown(command), code, ". Its last lines: " + said if said else ""), None,
            "Mend it, run that command yourself and see it end well.")
    return None


def ended(d, settings):
    """[(check, reason, None, what to do)] for the files of the site this session changed. Only what was not there
    before the first change is said."""
    with state(d) as st:
        kept = json.loads(json.dumps(st))
    pages = kept.get("pages") or {}
    now = {n: mark_of(os.path.join(lib.project(), n)) for n in pages}
    if not any(now[n] != pages[n]["was"] for n in pages):
        if pages:                                         # refused or taken back: nothing was changed
            with state(d) as st:
                st.pop("pages", None)
        return []
    seal = hashlib.sha256(json.dumps(sorted(now.items())).encode()).hexdigest()
    seen, again = kept.get("seen") == seal, d.get("stop_hook_active") is True
    if seen and not again:
        return []                                         # said already, and nothing was changed since
    found = []
    for name in sorted(pages):
        path = os.path.join(lib.project(), name)
        how = kind(name, settings)
        if now[name] and how and os.path.getsize(path) <= WEB["PAGE_LIMIT"]:
            found += [(c, i, name) for c, i in faults(name, lib.read(path), how, settings) if [c, i] not in pages[name]["had"]]
    out = []
    for check, words, fix in (
            ("placeholder", "an unfilled placeholder is on a page of the site", "Fill it in, or take the line out."),
            ("picture", "a picture on a page of the site has no words", 'Add alt text that says what it shows, or alt="" '
                                                                       "if it is only decoration."),
            ("links", "a link on a page of the site leads nowhere", "Write the page it leads to, or correct the link.")):
        items = ["%s (%s)" % (i, n) for c, i, n in found if c == check]
        if items:
            out.append((check, "%s: %s" % (words, WEB["few"](items)), None, fix))
    failed = built(d, kept, settings) if not seen or kept.get("failed") else None
    if failed:
        out.append(failed)
    with state(d) as st:
        st.update({k: kept[k] for k in ("slow",) if k in kept}, seen=seal, failed=bool(failed))
        if not out:                                       # the next change starts from here
            for k in ("pages", "told", "seen", "failed"):
                st.pop(k, None)
    return out
# rulestop: whole
