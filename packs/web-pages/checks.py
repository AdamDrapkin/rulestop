"""The Web pages pack. A page file is read as it would be after a write, and the site's pages are read when a
deploy is asked for. With a proof file named, a deploy also asks whether its stamp still holds (proof.py). It reads text
only: nothing is rendered or fetched, and nothing is built but by the person's own command for a named site folder (sitefolder.py)."""
import html, importlib.util, os, re, time

import behind, beside, lib, packs, shell
from backstop import later

NAME = "web-pages"
# pages built from a template: what stands in double braces is filled when the page is made
FILLED = (".php", ".njk", ".hbs", ".liquid", ".ejs", ".twig", ".erb")
MARKUP = (".html", ".htm", ".vue", ".svelte", ".astro") + FILLED
SCRIPTED = (".jsx", ".tsx")
TEXT = (".md", ".mdx")
SKIP_FOLDERS = {"node_modules", "vendor", ".git", ".claude", ".rulestop", "tests", "test",
                "__tests__", "__mocks__", "fixtures", "stories", "examples", "coverage", "__pycache__", ".next", ".venv"}
SKIP_FILES = later(r"(?i)\.(test|spec|stories|template|component)\.\w+$|^(readme|changelog|contributing|license|claude|agents|"
                        r"notes|handoff|todo|roadmap|security|code_of_conduct)\b.*\.mdx?$")
HIDDEN_BY_DESIGN = ("404", "500", "thank-you", "thanks", "success", "offline", "admin", "login")
PAGE_TYPES = MARKUP + SCRIPTED + TEXT
BUILD_OUTPUT = {"dist", "build", "out"}       # made from other files: left for the deploy
PAGE_LIMIT = 400000
# double braces that a framework fills are not placeholders
TEMPLATE = later(r"\{%|\{\{[#>/!^]|\{\{\s*\w+\s*[.|(\[]|\bv-(?:if|for|on|bind|model|show|html|text)\b|\bng-[a-z]|\*ng[A-Z]|"
                      r"createApp\(|\bnew Vue\b|\bx-data\b")
BRACES = later(r"\{\{\s*([A-Za-z_][\w -]{0,40}?)\s*\}\}")
LOREM = later(r"(?i)\blorem ipsum\b|\b(?:your|insert) (?:\w+ )?(?:text|headline|title|heading|name|company|business|"
                   r"description|content|tagline|copy) here\b|"
                   r"\[(?:your|insert|client|customer|business|company)\b[^\]\n]{0,40}\](?![(\[])")
TODO = later(r"\bTODO\b")
CLAIMS = (
    ("rating", r"\b([1-5](?:\.\d)?)\s*out of\s*5\b|\b([1-5]\.\d)\s*/\s*5\b|\b(five|[1-5](?:\.\d)?)[- ]?stars?\b|"
               r"\brated\s+([1-5]\.\d)\b|(★{3,5})"),
    ("reviews", r"(?<![\d,.])(\d[\d,]*)\+?\s+(?:[a-z-]+\s+){0,2}?reviews\b"),
    ("customers", r"(?<![\d,.])(\d[\d,]+|\d(?=\+))\+?\s+(?:happy |satisfied |local )?(?:customers|clients|families|homeowners)\b|"
                  r"\b(?:over|more than)\s+(\d{2}[\d,]*)\s+(?:projects|jobs|orders|businesses|users)\b|"
                  r"\b(hundreds|thousands|millions) of (?:happy |satisfied )?(?:customers|clients|families|homeowners)\b"),
    ("years", r"\b(\d{1,3})\+?\s+years?\s+(?:of\s+)?(?:\w+\s+)?(?:experience|in business|in the (?:trade|industry)|serving)|"
              r"\b(?:in business|family[- ](?:owned|run)|serving|trusted|open|proudly)\b[^.\n]{0,30}?\bsince\s+((?:19|20)\d\d)\b|"
              r"\b(?:established|est\.|founded)\s+(?:in\s+)?((?:19|20)\d\d)\b"),
    ("licence", r"\b(?:licen[cs]e|lic\.|registration|reg\.|HIC)\s*(?:#|no\.|number)\s*:?\s*([A-Z]{0,4}-?\d[\w-]{2,})"),
    ("price", r"(?<![\w$])[$£€]\s?(\d[\d,]*(?:\.\d\d)?)"),
)
# the words a line of the facts file needs, next to the figure, to back a claim of that kind
BACKS = {"rating": r"rating|rated|star|out of 5|/ ?5", "reviews": r"review|rating",
         "customers": r"customer|client|famil|homeowner|project|job|order|business|user",
         "years": r"since|year|establish|\best\b|founded|business", "licence": r"licen|\blic\b|registration|\breg\b|\bhic\b",
         "price": r"[$£€]|price|cost|fee|rate"}
QUOTED_PRAISE = later(r"(?i)testimonial|what (?:our )?(?:customers|clients|people|neighbou?rs) (?:say|are saying)|"
                           r"class(?:Name)?=[\"'{][^>]*review")
ROBOTS = later(r"(?i)<meta\b[^>]*(?:name=[\"']?(?:robots|googlebot)\b[^>]*(?:noindex|content=[\"']?none\b)|noindex[^>]*name=[\"']?(?:robots|googlebot)\b)"
                    r"|\brobots\s*:\s*\{[^}]*\bindex\s*:\s*false")
DEPLOY_SCRIPT = later(r"(?:^|[;&|]\s*)(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?deploy(?::[\w-]+)?(?![\w-])")


# ---------- which files are pages ----------
def kind(name, settings):
    """"markup", "scripted", "text", or None for a file that is not read as a page."""
    parts = name.replace("\\", "/").split("/")
    ext = os.path.splitext(parts[-1])[1].lower()
    if parts[0] == ".." or set(p.lower() for p in parts[:-1]) & SKIP_FOLDERS or SKIP_FILES.search(parts[-1]):
        return None
    if ext in MARKUP:
        return "markup"
    if ext in SCRIPTED:
        return "scripted"
    if ext in TEXT and set(parts[:-1]) & set(settings.get("markdown_folders") or []):
        return "text"
    return None


def after_command(name, settings):
    """As kind, for a page a shell command wrote: the facts file and build output are none."""
    if name == str(settings.get("facts") or "") or set(p.lower() for p in name.split("/")[:-1]) & BUILD_OUTPUT:
        return None
    return kind(name, settings)


# ---------- what a visitor reads ----------
def without_code(body, how):
    """The source without comments and code samples."""
    body = re.sub(r"(?s)<!--.*?-->", " ", body)
    body = re.sub(r"(?is)<(pre|code)\b[^>]*>.*?</\1\s*>", " ", body)
    if how == "text":
        body = re.sub(r"(?ms)^[ \t]*(```|~~~).*?(?:^[ \t]*\1[^\n]*$|\Z)", " ", body)
        body = re.sub(r"`[^`\n]*`", " ", body)
    return body


def literals(code):
    code = re.sub(r"(?s)/\*.*?\*/", " ", code)
    code = re.sub(r"(?m)(^|[\s;{}(),])//[^\n]*", r"\1", code)
    code = re.sub(r"(?m)^\s*(?:import|export\s+\*)\b[^\n]*", " ", code)
    found = re.findall(r"\"([^\"\n]{1,300})\"|'([^'\n]{1,300})'|`([^`]{1,300})`", code)
    return code, [s for group in found for s in group if s and not re.fullmatch(r"\$\d", s) and "\\" not in s]


def reading(body, how):
    """(what a visitor reads as running text, short strings held in code)"""
    body = without_code(body, how)
    if how == "text":
        return body, []
    strings = []
    if how == "scripted":
        code, strings = literals(body)
        return "\n".join(re.findall(r">([^<>]+)<", code)), strings
    front = re.match(r"(?s)\s*---\n(.*?)\n---", body)          # Astro
    if front:
        strings = literals(front.group(1))[1]
        body = body[front.end():]
    for block in re.findall(r"(?is)<script\b[^>]*>(.*?)</script\s*>", body):
        strings += literals(block)[1]
    body = re.sub(r"(?is)<(script|style)\b[^>]*>.*?</\1\s*>", " ", body)
    attrs = [a or b for a, b in re.findall(r"(?i)(?<![\w:-])(?:alt|title|content|aria-label)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", body)]
    read = "\n".join([re.sub(r"<[^<>]*>", " ", body)] + attrs)
    return html.unescape(read).replace("\xa0", " "), strings          # "212&nbsp;reviews" is read as it is shown


# ---------- pictures ----------
def tags(body):
    """The whole of each <img> or <Image> tag; a ">" inside quotes or braces does not end it."""
    for m in re.finditer(r"<(?:img|Image)(?![\w-])", body):
        depth, quote, i = 0, "", m.end()
        while i < len(body) and i - m.end() < 2000:
            c = body[i]
            if quote:
                quote = "" if c == quote else quote
            elif c in "\"'`":
                quote = c
            elif c in "{}":
                depth += 1 if c == "{" else -1
            elif c == ">" and depth <= 0:
                yield body[m.start():i + 1]
                break
            i += 1


def bare_pictures(body, how):
    body = without_code(body, how)
    body = re.sub(r"(?is)<script\b[^>]*>.*?</script\s*>", " ", body) if how == "markup" else body
    out = []
    for tag in tags(body):
        if re.search(r"(?<![\w-])(?::|v-bind:)?alt(?=[\s=/>])|\{\s*\.\.\.|\bv-bind=|aria-hidden=|role=[\"'](?:presentation|none)", tag):
            continue
        src = re.search(r"src=\{?[\"']?([^\"'\s}>]+)", tag)
        out.append(src.group(1) if src else "an image")
    if how == "text":
        out += re.findall(r"!\[\s*\]\(\s*<?([^)\s>]+)", body)
    return out


def twice(body, how):
    """A badge or logo picture that a visitor sees twice on one page. A logo at the top and again in the foot is the
    ordinary way, so a logo counts only outside them; a badge counts anywhere. A copy hidden from readers, or one for
    another screen width, is not counted."""
    body = without_code(body, how)
    inner = re.sub(r"(?is)<(header|nav|footer)\b[^>]*>.*?</\1\s*>", " ", body)
    out = []
    for where, words in ((body, r"badge|seal\b|certif|accredit|award"), (inner, r"logo")):
        seen = []
        for tag in tags(where):
            src = re.search(r"(?<![\w-])src=[\"']([^\"'{}]+)[\"']", tag)
            if not src or re.search(r"aria-hidden|(?<![\w-])hidden(?![\w=-])|\b(?:sm|md|lg|xl):(?:hidden|block|inline|flex)", tag):
                continue
            src = src.group(1)
            if re.search(words, tag, re.I) and src in seen:
                out.append(src)
            seen.append(src)
    return out


# ---------- the logo file ----------
LOGO = later(r"(?:(?i:(?:^|[-_. @])logo)|Logo)(?![a-z])[^/]*\.(?i:svg|png|jpe?g|webp|gif|avif|ico)$")


def logo_file(path):
    """The name in the project of a logo picture that is already there, else None. Built copies are not judged."""
    name = os.path.relpath(path, lib.project()).replace("\\", "/")
    parts = name.split("/")
    if parts[0] == ".." or set(p.lower() for p in parts[:-1]) & (SKIP_FOLDERS | BUILD_OUTPUT) or not LOGO.search(parts[-1]):
        return None
    return name if os.path.isfile(path) else None


def same(a, b):
    try:
        with open(a, "rb") as f, open(b, "rb") as g:
            return f.read(5000000) == g.read(5000000)
    except OSError:
        return False


def logos_written(cmd, cwd):
    """[names] of the logo pictures a command puts other bytes into."""
    out = []
    try:
        found = list(shell.commands(cmd, cwd))
    except ValueError:
        return []
    for verb, args, redirects, where, *_ in found:
        where = str(where)
        args = [a for a in args if not isinstance(a, shell.Script)]
        plain = [a for a in args if a and not a.startswith("-")]
        into = [(t, None) for t, *_ in redirects]
        if verb in ("cp", "mv", "install", "rsync") and len(plain) > 1:
            dest = shell.abspath(plain[-1], where)
            into += [(shell.destination(s, dest), s) for s in (shell.abspath(a, where) for a in plain[:-1])]
        elif verb == "tee" or verb in ("sed", "perl") and any(re.match(r"-[a-zA-Z]*i|--in-place", a) for a in args) \
                or verb == "mogrify" and "-path" not in args:
            into += [(a, None) for a in plain]
        elif verb in ("convert", "magick", "ffmpeg") and len(plain) > 1 and plain[0] not in ("identify", "compare"):
            into += [(args[-1], None)]
        elif verb == "sips" and {"-z", "-Z", "-r", "-f", "-c", "-s", "--resampleHeightWidth", "--resampleHeightWidthMax"} & set(args):
            into += [(a, None) for k, a in enumerate(args) if args[k - 1] in ("-o", "--out")] \
                or [(a, None) for a in plain]
        elif verb in ("curl", "wget"):
            into += [(p, None) for p in shell.written_over(verb, args, where)]
        for target, source in into:
            path = shell.abspath(target, where)
            name = logo_file(path)
            if name and not (source and same(source, path)):
                out.append(name)
    return list(dict.fromkeys(out))


# ---------- claims ----------
def claims_in(body, how):
    """[(kind, what it says, the figure or the quoted words)]"""
    text, strings = reading(body, how)
    read = text + "\n" + "\n".join(strings)
    out = []
    for what, pattern in CLAIMS:
        for m in re.finditer(pattern, read, re.I):
            figure = next(g for g in m.groups() if g).replace(",", "").rstrip("+").lower()
            figure = "5" if figure == "five" else str(len(figure)) if figure.startswith("★") else re.sub(r"\.00$", "", figure)
            out.append((what, " ".join(m.group(0).split())[:60], figure))
    if how != "text":                          # the rating a search engine is told, in structured data
        for m in re.finditer(r'"(ratingValue|reviewCount|ratingCount)"\s*:\s*"?(\d+(?:\.\d+)?)', without_code(body, how)):
            out.append(("rating" if m.group(1) == "ratingValue" else "reviews", m.group(0)[:60], m.group(2)))
    if how != "text" and QUOTED_PRAISE.search(body):
        quotes = re.findall(r"[\"“]([^\"“”<>\n]{12,300})[\"”]", text)
        quotes += [re.sub(r"<[^<>]*>", " ", q) for q in re.findall(r"(?is)<blockquote\b[^>]*>(.*?)</blockquote>", without_code(body, how))
                   if not re.search(r"[\"“]", q)]
        out += [("review", '"%s"' % " ".join(q.split())[:50], q) for q in quotes if q.strip()]
    return out


def plain(text):
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split())


def backed(what, figure, facts):
    if what == "review":
        return plain(figure) in plain(" ".join(facts))
    if figure in ("hundreds", "thousands", "millions"):
        return any(figure in line for line in facts)
    number = re.compile(r"(?<![\d.])%s(?:\.00)?(?!\d|\.\d)" % re.escape(figure))
    return any(number.search(line) and re.search(BACKS[what], line) for line in facts)


STATUSES = ("confirmed", "open", "not confirmed", "unconfirmed")


def sheet(settings):
    """[(the fact, True while it is open)] of the person's facts file, or None when none is named or it is not there.
    In a line "the fact | who said it | when | confirmed or open" only the first part backs a claim."""
    name = str(settings.get("facts") or "").strip()
    path = os.path.join(lib.project(), name)
    if not name or not os.path.isfile(path):
        return None
    out = []
    for line in lib.read(path).split("\n"):
        parts = [p.strip() for p in line.strip().strip("|").split("|")]
        status = parts[-1].lower() if len(parts) > 1 else ""
        if line.strip():
            out.append((parts[0] if status in STATUSES else line, status in STATUSES[1:]))
    return out


def facts_lines(settings):
    lines = sheet(settings)
    return None if lines is None else [re.sub(r"(?<=\d),(?=\d{3})", "", f.lower()) for f, _ in lines]


def unconfirmed(body, how, settings):
    """The open lines of the facts file that the page uses: said in its words, or the only ground of a claim on it."""
    lines = sheet(settings) or []
    text, strings = reading(body, how)
    page, claims = " %s " % plain(text + " " + " ".join(strings)), claims_in(body, how)
    number = lambda f: re.sub(r"(?<=\d),(?=\d{3})", "", f.lower())
    sure = [number(f) for f, is_open in lines if not is_open]
    return [f for f, is_open in lines if is_open and (
        len(plain(f)) >= 8 and " %s " % plain(f) in page
        or any(backed(w, x, [number(f)]) and not backed(w, x, sure) for w, _, x in claims))]


def once(d, what):
    """True the first time in this session."""
    with lib.State("web-%s-%s" % (what, d.get("session_id") or "none")) as st:
        first = not st.get("told")
        st["told"] = True
    return first


# ---------- one page ----------
def preview(name, settings):
    return any(name == f.strip("/") or name.startswith(f.strip("/") + "/") for f in settings.get("preview_folders") or [] if f.strip("/"))


def problems(name, body, how, settings, facts):
    """{(check, item)} of one page. With no facts file every claim is listed under "untold"."""
    text, strings = reading(body, how)
    out = set()
    said = text if how != "scripted" else text + "\n" + "\n".join(s for s in strings if " " in s)
    for pattern in (LOREM, TODO):
        out |= {("placeholder", m.group(0)) for m in pattern.finditer(said)}
    source = without_code(body, how)
    if not (name.lower().endswith(FILLED) or {"templates", "template"} & set(name.lower().split("/")[:-1]) or how == "markup" and name.lower().endswith((".html", ".htm"))
            and TEMPLATE.search(source)):
        loose = how == "text" and name.lower().endswith(".md") or name.lower().endswith((".html", ".htm"))
        for m in BRACES.finditer(said + "\n" + "\n".join(strings)):
            word = m.group(1)
            if loose or " " in word or (word.isupper() and len(word) > 1):
                out.add(("placeholder", m.group(0)))
    out |= {("picture", src) for src in bare_pictures(body, how)}
    if "badge" in also(settings) and how != "text":
        out |= {("badge", src) for src in twice(body, how)}
    for what, shown, figure in claims_in(body, how):
        if facts is None:
            out.add(("untold", shown))
        elif not backed(what, figure, facts):
            out.add(("fact", shown))
    stem = os.path.splitext(name.rsplit("/", 1)[-1])[0].lower()
    if preview(name, settings) and how == "markup" and re.search(r"(?i)<head[\s>]|<html[\s>]", source) and not ROBOTS.search(source):
        out.add(("unmarked", name))
    elif ROBOTS.search(source) and not preview(name, settings) and stem not in HIDDEN_BY_DESIGN and not name.startswith("admin/"):
        out.add(("marked", name))
    return out


def also(settings):
    """The checks the person switched on by name, under "also"."""
    return set(str(x) for x in settings.get("also") or [])


def undecided(settings):
    """The listed skills and guides with no line "name: used" or "name: left out, why" in the note."""
    body = lib.read(os.path.join(lib.project(), str(settings.get("guides_note") or "guides.md")))
    out = []
    for name in [str(g).strip() for g in settings.get("guides") or [] if str(g).strip()]:
        said = r"(?im)^[\W_]*%s(?![\w-])[^\w\n]*(?:used\b|(?:left out|not used|skipped)\b[^\w\n]*(?:because )?\w{3})" % re.escape(name)
        if not re.search(said, body):
            out.append(name)
    return out


def unread_guides(d, name, settings):
    if name == str(settings.get("guides_note") or "guides.md"):
        return []
    missing = undecided(settings)
    if not missing or packs.mode(NAME) != "block" and not once(d, "guides"):
        return []
    note = str(settings.get("guides_note") or "guides.md")
    return [("guides", "Change", "a page file is about to change and %s does not say for: %s." % (note, ", ".join(missing[:5])),
             'Read each, then write one line each in %s: "name: used" or "name: left out, and why".' % note)]


# ---------- what a whole site has ----------
def is_footer(name, body):
    stem = os.path.splitext(name.rsplit("/", 1)[-1])[0].lower()
    return [body] if "footer" in stem else re.findall(r"(?is)<footer\b.*?</footer\s*>", body)


def no_privacy(pages):
    return no_link(pages, "privacy", r"<\w*(?:Privacy|Legal)\w*")


def no_terms(pages):
    return no_link(pages, r"(?:terms|conditions|\btos\b|user[-_ ]?agreement|t[e\u00e9]rminos)", r"<\w*(?:Terms|Legal)\w*")


ANCHOR = later(r"""(?is)<(a|[\w.-]*link)(?![\w.-])(?:"[^"]*"|'[^']*'|\{(?:[^{}]|\{[^{}]*\})*\}|[^>"'{])*(?<!/)>(.*?)</\1\s*>""")
INCLUDED = later(r"""(?:\{%-?\s*include|\b(?:include|require)(?:_once)?\b)[^"'\n]{0,40}["']([^"'\n]+)["']""")
LOOPED = later(r"\.map\(|\bv-for\b|\{#each\b|\{%-?\s*for\b|\bforeach\b")


def links_to(foot, word):
    address = r"""(?i)(?:href|to|link|url|path)\s*[=:]\s*(?:"[^"]*%s|'[^']*%s|`[^`]*%s|\{[^<>]{0,80}?%s)""" % ((word,) * 4)
    if re.search(address, foot) or re.search(r"(?i)>\s*%s\b" % word, foot):
        return True
    return any(re.search(r"(?i)\b%s\b" % word, re.sub(r"<[^<>]*>", " ", m.group(2))) for m in ANCHOR.finditer(foot))


def parts_of(foot, pages):
    """The other files a foot is made of, as far as they are read here: its own components and what it includes."""
    def flat(name):
        return re.sub(r"[-_]", "", os.path.splitext(name.rsplit("/", 1)[-1])[0].lower())

    wanted = {flat(n) for n in re.findall(r"<([A-Z]\w*|[a-z]+(?:-[a-z]+)+)", foot) + INCLUDED.findall(foot)}
    if not wanted:
        return []
    return [without_code(body, how) for name, body, how in pages if flat(name) in wanted]


def no_link(pages, word, component):
    """No link to a privacy (or terms) page in any foot. A site whose foot is not in the files read here is not judged."""
    feet = []
    for name, body, how in pages:
        source = without_code(body, how)
        for foot in is_footer(name, source):
            if re.fullmatch(r"(?is)<footer\b[^>]*>\s*</footer\s*>", foot) and re.search(r"(?i)<script\b", source):
                return False                  # an empty foot that a script fills
            # a foot built by a loop may take its links from a list elsewhere in the same file
            if LOOPED.search(foot) and re.search(r"""(?i)["'`]/[^"'`\s]*%s""" % word, source):
                return False
            feet += [foot] + parts_of(foot, pages)
    if feet:
        return not any(links_to(f, word) or re.search(component, f) for f in feet)
    whole = [body for name, body, how in pages if how == "markup" and name.lower().endswith((".html", ".htm"))]
    return bool(whole) and not any(how == "scripted" for _, _, how in pages) \
        and not any(re.search(r"(?i)<script\b|\{\{|\{%|<\?php|<slot\b", b) for b in whole)


def no_notfound(pages):
    for name, body, how in pages:
        stem = re.sub(r"[-_+]", "", os.path.splitext(name.rsplit("/", 1)[-1])[0].lower())
        if stem in ("404", "notfound", "error", "catchall", "[...slug]") or re.search(r"path=[\"'{]+\*|path:\s*[\"'](?:\*|/:\w+\(\.\*\))", body):
            return False
    return True


def unshared(pages):
    """[(what is missing, page)] for each page that writes its own head: a share picture, a title, a description."""
    pictured = any(re.match(r"(?i)(opengraph|twitter)-image\.", n) for _, _, names in os.walk(lib.project()) for n in names)
    out = []
    for name, body, how in pages:
        stem = os.path.splitext(name.rsplit("/", 1)[-1])[0].lower()
        source = without_code(body, how)
        meta = re.search(r"\bexport\s+(?:const\s+metadata|async\s+function\s+generateMetadata)", source)
        head = re.search(r"(?is)<head\b[^>]*>(.*?)</head\s*>", source)
        if stem in HIDDEN_BY_DESIGN or not (meta or head) or head and not meta and re.search(
                r"<[A-Z]|\{%|\{\{>|\{\{-?\s*template|<\?php|<%", head.group(1)):
            continue
        at = source if meta else head.group(1)
        gone = [what for what, found in (
            ("picture", pictured or re.search(r"og:image|twitter:image|openGraph[\s\S]{0,300}?images", at)),
            ("title", re.search(r"(?i)<title\b|og:title|\btitle\s*:", at)),
            ("description", re.search(r"(?i)[\"']description[\"']|og:description|\bdescription\s*:", at))) if not found]
        if gone:
            out.append(("share " + " and ".join(gone), name))
    return out


def whole_site(pages, settings, complete):
    """[(check, item, file)] a site as a whole lacks. With not every page read, an absence is not claimed."""
    on = also(settings)
    pages = [p for p in pages if not preview(p[0], settings)]
    found = []
    if complete and pages and "privacy" in on and no_privacy(pages):
        found.append(("privacy", "no link to a privacy page in the foot", "the site"))
    if complete and pages and "terms" in on and no_terms(pages):
        found.append(("terms", "no link to a terms page in the foot", "the site"))
    if complete and pages and "notfound" in on and no_notfound(pages):
        found.append(("notfound", "no page of your own for an address that is not there, such as 404.html", "the site"))
    if "share" in on:
        found += [("share", "no " + what, name) for what, name in unshared(pages)]
    return found


# ---------- the site folders the person named ----------
_beside = {}


def beside_this(name):
    """A program file of this pack, loaded only when a setting asks for it."""
    if name not in _beside:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
        spec = importlib.util.spec_from_file_location("pack_web_pages_" + name, path)
        module = importlib.util.module_from_spec(spec)
        exec(compile(spec.loader.get_data(path), path, "exec", dont_inherit=True), module.__dict__)    # never a compiled copy
        _beside[name] = module
    return _beside[name]


def site_part(settings):
    """sitefolder.py, or None while the person has named no site folder."""
    if not settings.get("site_folders"):
        return None
    part = beside_this("sitefolder")
    part.WEB = globals()
    return part


def few(items):
    items = list(dict.fromkeys(items))
    return "; ".join(items[:3]) + (" and %d more" % (len(items) - 3) if len(items) > 3 else "")


def stop(d, text):
    """At the end of an answer: the pages of the named site folders that were changed, and the build."""
    if d.get("hook_event_name") == "SubagentStop":
        return []
    settings = packs.settings(NAME)
    part = site_part(settings)
    return part.ended(d, settings) if part else []


# ---------- what is said ----------
def findings(found, subject, settings, deploying):
    """found is [(check, item, file)]. One finding per check, with at most three items named."""
    def listed(check):
        return few("%s (%s)" % (i, f) if i != f else f for c, i, f in found if c == check)

    out = []
    if listed("placeholder"):
        out.append(("placeholder", subject, "an unfilled placeholder where a visitor reads it: %s." % listed("placeholder"),
                    "Fill it in, or take the line out."))
    if listed("fact"):
        out.append(("fact", subject, "not in your facts file (%s): %s." % (settings.get("facts"), listed("fact")),
                    "Check it. If it is true, the person adds it to the facts file, one fact per line; if not, take it out."))
    if listed("untold"):
        with lib.State(NAME) as st:
            first = not st.get("told")
            st["told"] = True
        if first:
            note = ("watch",) if packs.mode(NAME) == "block" else ()     # not knowing never stops anything
            out.append(("fact", subject, "I cannot tell whether this is true, there is no facts file: %s. This is said once."
                        % listed("untold"), 'Name a file with one fact per line under "facts" in .rulestop/packs.json.') + note)
    if deploying and listed("marked"):
        out.append(("noindex", subject, 'a "do not index" mark is still on what is being deployed: %s.' % listed("marked"),
                    'Take it off, or if it should stay hidden, list its folder under "preview_folders" in .rulestop/packs.json.'))
    if listed("unmarked"):
        out.append(("noindex", subject, 'a page in a preview folder has no "do not index" mark: %s.' % listed("unmarked"),
                    'Add <meta name="robots" content="noindex"> to its head.'))
    if listed("badge"):
        out.append(("badge", subject, "the same badge or logo picture is on one page twice: %s." % listed("badge"),
                    "Show it once, or keep the second copy only where the first is not seen."))
    if listed("privacy"):
        out.append(("privacy", subject, "%s." % listed("privacy"), "Add a privacy page and link it in the foot."))
    if listed("terms"):
        out.append(("privacy", subject, "%s." % listed("terms"), "Add a terms page and link it in the foot."))
    if listed("logo"):
        out.append(("badge", subject, "a logo picture that was there is about to be changed: %s." % listed("logo"),
                    "Use the real logo as it is (size it in the page, or save a copy under a new name). If the person "
                    "gave a new logo or asked for this, say so and go on."))
    if listed("crawlers"):
        out.append(("noindex", subject, "a search or AI answer crawler is shut out of the whole site: %s." % listed("crawlers"),
                    "Take that rule out, or ask the person whether they want to be left out. This list of names may be out of "
                    "date: those of OpenAI, Google, Microsoft and Perplexity were not checked against those companies' "
                    "own pages."))
    if listed("notfound"):
        out.append(("notfound", subject, "%s." % listed("notfound"), "Add that page."))
    if listed("share"):
        out.append(("share", subject, "a page has nothing to show when its link is shared: %s." % listed("share"),
                    "Give it a title, a description and a share picture (og:image)."))
    if listed("links"):
        out.append(("links", subject, "a link leads nowhere in the site as it is now: %s." % listed("links"),
                    "Write the page it leads to, or correct the link."))
    if listed("picture"):
        out.append(("picture", subject, "a picture has no description: %s." % listed("picture"),
                    'Add alt text that says what it shows, or alt="" if it is only decoration.'))
    return out


def written(d, ti, tool, settings):
    """Only what this write adds: a problem the file already had is not repeated on every edit."""
    path = shell.abspath(ti.get("file_path") or "", d["cwd"])
    name = os.path.relpath(path, lib.project()).replace("\\", "/")
    how = kind(name, settings) if ti.get("file_path") else None
    part = site_part(settings) if ti.get("file_path") else None
    part = part if part and part.folder_of(name, settings) is not None else None
    how = how or part and part.kind(name, settings)
    if name == str(settings.get("facts") or ""):
        return []
    changed = logo_file(path) if "logo" in also(settings) and ti.get("file_path") else None
    logo = findings([("logo", changed, changed)], "Change", settings, False) if changed else []
    if not (how or part):
        return logo
    old = lib.read(path)
    if not how:                                    # a style sheet or a program file of the site: noted for the build
        return logo + part.edited(d, name, "", "", None, settings)
    if tool == "Write":
        new = ti.get("content") or ""
    else:
        new = old
        for e in (ti.get("edits") if tool == "MultiEdit" else [ti]) or []:
            o, n = e.get("old_string") or "", e.get("new_string") or ""
            new = new.replace(o, n, -1 if e.get("replace_all") else 1) if o else new + n
    facts = facts_lines(settings)
    found = problems(name, new, how, settings, facts) - (problems(name, old, how, settings, facts) if old else set())
    out = logo + findings([(c, i, name) for c, i in sorted(found)], "Change", settings, False)
    out += unread_guides(d, name, settings)
    out += part.edited(d, name, old, new, how, settings) if part else []
    used = unconfirmed(new, how, settings) if "open" in also(settings) else []
    if used and once(d, "open"):
        out.append(("open", "Change", "%s uses what your facts file still holds open: %s. This is said once."
                    % (name, "; ".join(used[:3])), "Ask the person to confirm it, then mark the line confirmed, or take it "
                    "off the page.", "watch"))
    return out


def page_problems(path, name, how, settings, body=None):
    """[[check, item, file]] of one page as it is now, or of the text given for it."""
    body = lib.read(path) if body is None else body
    found = [[c, i, name] for c, i in sorted(problems(name, body, how, settings, facts_lines(settings)))]
    part = site_part(settings)
    return found + [["links", i, name] for i in (part.dead_links(name, body, settings) if part else [])]


def git(path, *args):
    """git in the file's own folder, on that file: (left with 0, what it said)."""
    import subprocess
    try:
        r = lib.git(os.path.dirname(path), *args, timeout=2)
    except (OSError, subprocess.TimeoutExpired):
        return False, ""
    return r.returncode == 0, r.stdout


def added_by_command(path, name, settings, had):
    """[[check, item, file]] a shell command added to a page. "had" is what stood on it before the command, or None
    when it was not read then: the last commit's page stands for it."""
    how = after_command(name, settings)
    found = page_problems(path, name, how, settings) if how else []
    if found and had is None:
        ok, old = git(path, "show", "HEAD:./" + os.path.basename(path))
        had = page_problems(path, name, how, settings, old) if ok else []
    found = [f for f in found if f not in (had or [])]
    if found and git(path, "check-ignore", "-q", "--", os.path.basename(path))[0]:
        return []
    return found


def deploying(d, tool, ti):
    if tool == "Bash":
        cmd = str(ti.get("command") or "")
        return "deploy" in shell.gate_kinds(cmd, d["cwd"]) or bool(DEPLOY_SCRIPT.search(cmd))
    return tool.startswith("mcp__") and "deploy" in beside.words(tool) and beside.sort(tool) != "reads"


def hidden_for_all(name, body):
    """A header file, host file or robots.txt that keeps the whole site out of search."""
    if name == "_headers":
        return bool(re.search(r"(?im)^/\*[ \t]*\n(?:[ \t]+[^\n]*\n)*?[ \t]+X-Robots-Tag:[^\n]*noindex", body))
    if name == "robots.txt":
        return bool(re.search(r"(?im)^User-agent:\s*\*\s*\n(?:(?!User-agent)[^\n]*\n)*?Disallow:\s*/[ \t]*$", body))
    return False


# the crawlers that make a site found: search, and the answers of AI tools. Those that only gather training
# text (GPTBot, ClaudeBot, Google-Extended, CCBot) are a choice of the person and are not named here
FOUND_BY = ("googlebot", "bingbot", "oai-searchbot", "chatgpt-user", "claude-searchbot", "claude-user", "perplexitybot",
            "perplexity-user")


def shut_out(body):
    """[names] of those crawlers that a group of robots.txt keeps from the whole site."""
    groups, naming = [], False
    for line in body.split("\n"):
        key, colon, value = line.split("#")[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if not colon:
            continue
        if key == "user-agent":
            if not naming:
                groups.append(([], []))
            groups[-1][0].append(value.lower())
            naming = True
        elif key in ("allow", "disallow", "crawl-delay"):
            naming = False
            if groups:
                groups[-1][1].append((key, value))
    return [n for n in FOUND_BY if any(n in names and ("disallow", "/") in rules and not any(k == "allow" and v for k, v in rules)
                                       for names, rules in groups)]


def site(settings):
    """Every page in the project, read for a deploy. Stops at 600 pages or four seconds."""
    facts, found, seen, until = facts_lines(settings), [], 0, time.time() + 4
    pages, complete = [], True
    for folder, dirs, names in os.walk(lib.project()):
        dirs[:] = sorted(x for x in dirs if x.lower() not in SKIP_FOLDERS)
        for n in sorted(names):
            path = os.path.join(folder, n)
            name = os.path.relpath(path, lib.project()).replace("\\", "/")
            how = kind(name, settings)
            if not (how or n in ("_headers", "robots.txt")):
                continue
            if seen >= 600 or time.time() > until:
                complete = False
                continue
            try:
                if os.path.getsize(path) > 400000:
                    complete = False
                    continue
            except OSError:
                continue
            body = lib.read(path)
            if not how:
                if hidden_for_all(n, body) and not preview(name, settings):
                    found.append(("marked", name, name))
                if n == "robots.txt" and "crawlers" in also(settings) and not preview(name, settings):
                    found += [("crawlers", bot, name) for bot in shut_out(body)]
                continue
            seen += 1
            pages.append((name, body, how))
            found += [(c, i, name) for c, i in sorted(problems(name, body, how, settings, facts))]
    return found + whole_site(pages, settings, complete)


def proof(settings):
    """One finding when the person named a proof file and its stamp does not hold for the page as it is."""
    if not str(settings.get("proof") or "").strip():
        return []
    module = beside_this("proof")
    path = module.__file__
    gone = module.problem(settings)
    if not gone:
        return []
    return [("proof", "Deploy", "no stamp holds for the page as it is: %s." % gone,
             'Look at the page again as it is now, make the evidence anew, then run: %s'
             % behind.line(path, "stamp"))]


def pre(d, tool, ti):
    settings = packs.settings(NAME)
    if tool in ("Write", "Edit", "MultiEdit"):
        return written(d, ti, tool, settings)
    if tool.startswith("mcp__") and beside.sort(tool) != "reads":
        values = {str(k).lower(): v for k, v in shell.strings(ti)}
        path = next((values[k] for k in ("path", "file_path", "filepath", "filename", "file") if values.get(k)), "")
        body = next((values[k] for k in ("content", "contents", "text", "body", "data") if values.get(k)), "")
        if body and path and "\n" not in path and len(path) < 500:
            return written(d, {"file_path": path, "content": body}, "Write", settings)
    out = []
    if tool == "Bash" and "logo" in also(settings):
        out = findings([("logo", n, n) for n in logos_written(str(ti.get("command") or ""), d["cwd"])], "Command", settings, False)
    if deploying(d, tool, ti):
        out += findings(site(settings), "Deploy", settings, True) + proof(settings)
    return out
# rulestop: whole
