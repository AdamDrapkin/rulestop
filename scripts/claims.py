#!/usr/bin/env python3
"""Two claims a program can test in a reply or a message:
  attachment  the text says something is attached; a file that exists does not make that true, only a
              real attachment does, and the caller knows about those (reply_check.py, guard.py)
  unmatched   a figure sits beside a local file that does not hold it
From the command line: python3 claims.py < draft.md   (exit 1 when there is a finding)"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import ast, operator, os, re, sys

from backstop import later

EXT = r"(?:md|json|jsonl|tsv|csv|txt|py|sh|js|ts|tsx|html|css|png|jpg|pdf|log|yml|yaml)"
FILE = r"[\w~./-]*[\w-]\.(?:pdf|md|html|docx?|xlsx?|pptx?|csv|png|jpe?g|txt|zip)\b"
PATH = later(r"(?<![\w/.@-])((?:~/|\.{1,2}/|/)?(?:[\w.@+-]+/)+[\w.@+-]*|[\w-][\w.-]*\." + EXT + r")(?![\w/])")
URL = later(r"https?://\S+")
HEDGE = later(r"\b(assumed|not checked|unverified|not verified)\b", re.I)
FIGURE = later(r"\$\s?(\d[\d,]*(?:\.\d+)?)|(?<![\w.])(\d+(?:\.\d+)?)\s?(?:%|percent\b)|(?<![\w.$/-])(\d\d[\d,]*)\s"
                    r"(?:runs|rows|files|emails|lines|words|pages|rules|calls|tests|checks|commits)\b")
# figures that say nothing about what a file holds: a limit set, a proposal, a test run's own count
LIMIT = later(r"(?i)\b(?:under|up to|at most|no more than|fewer than|less than|maximum of|within)\s+\$?$")
SUPPOSED = later(r"(?i)\b(?:would|could)\b")
RAN = later(r"(?i)^\s*(?:tests?|checks?|runs?)\b[^.!?\n]{0,30}?\b(?:pass(?:ed|es)?|fail(?:ed|s)?|green)\b")


# a count of the file itself ("15 lines", "12 rows") is not quoted from it, unless the file is said to say or have so many;
# lines and words are then counted
OWN_COUNT = later(r"(?i)^\s*(?:lines|words|pages|files|rows)\b")
SAYS = later(r"(?i)\b(?:is|according to|says?|said|shows?|states?|reports?|reads|has|have|holds?|contains?|lists?)\b")


def counts(number, unit, path):
    """True when the file has this many lines or words."""
    words = OWN_COUNT.match(unit).group(0).strip().lower()
    if words not in ("lines", "words"):
        return False
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    return plain(number) == len(text.splitlines() if words == "lines" else text.split())


def told(block, figure):
    """A count of lines or words given as a total, "900 words in total": no work described is worded so."""
    return bool(re.search(r"\b%s\s*(?:lines|words)\s+in\s+total\b" % re.escape(figure.strip()), block))


# A thing a person attaches to a message. "The handler is attached" or "the volume is attached" is not about one.
DOC = (r"(?:attachment|contract|invoice|report|file|document|doc|pdf|screenshot|spreadsheet|sheet|quote|estimate|proposal|agreement|"
       r"form|receipt|menu|brochure|flyer|catalogue|catalog|log|photo|picture|image|resume|letter|summary|list|copy|draft|deck|csv|zip)s?\b")
# one word of a description, or a quoted name. A joining or pointing word ends the description
BETWEEN = (r"(?:\"[^\"\n]{1,60}\"|\u201c[^\u201d\n]{1,60}\u201d|of\s+(?:the|a|an|my|our|your)\b|"
           r"(?!(?:to|onto|on|in|at|by|as|for|with|from|into|under|then|so|because|before|after|while|when|which|that|who|whom|"
           r"I|we|you|he|she|they|it|the|a|an|my|our|your)\b)[\w'-]+,?)")
ATTACH = later(
    r"(?:\bI(?:'ve| have|'m| am)?\s+(?:also\s+|already\s+|now\s+)?attach(?:ed|ing)|^\s*attaching)\s+(?:(?!(?:to|onto|on|in(?!\s+this)|before|after|because|while|when|then|I|and\s+[\w'-]+\s+(?:the|a|an))\b)[\w'-]+\s+){0,6}?" + DOC +
    # a longer run of words, or a quoted name, between: only a run that stays one thing's description
    r"|(?:\bI(?:'ve| have|'m| am)?\s+(?:also\s+|already\s+|now\s+)?attach(?:ed|ing)|^\s*attaching)\s+"
    r"(?:(?:the|a|an|my|our|your|this)\s+|(?=[\"\u201c]))(?:" + BETWEEN + r"\s+){0,11}?" + DOC +
    r"|\bI(?:'ve| have)?\s+(?:also\s+|now\s+)?attached\s+(?:that|it|this|the thing)(?=\s+as\b|\s*[.!]|\s*$)"
    r"|^\s*(?:(?:the|your)\s+)?(?:[\w'-]+\s+){0,2}?" + DOC + r"\s+attached(?=[.!]?\s*$)"
    r"|\b(?:included|added|sent|sending)\b[^.!?\n]{0,60}?\bas\s+(?:an\s+)?attachment\b"
    r"|\b(?:see|find|review)\s+(?:the\s+|my\s+)?(?:attached|enclosed)\b"
    r"|\b" + DOC + r"[^.!?;\n]{0,40}?\b(?:is|are|has been|have been)\s+(?:also\s+)?(?:attached|enclosed)\b"
    r"|\b(?:I've|I have|is|are|was|were)\s+(?:attached|enclosed)\s+(?:the|a|an|my|our)\s+(?:[\w'-]+\s+){0,3}?" + DOC +
    r"|\b(?:attached|enclosed)\s+(?:is|are|you will|below|here)\b|^\s*attach(?:ed|ments?)\s*:\s*(?!(?:none|nothing|no)\b)\S"
    r"|\b(?:the|my|your)\s+attachment\s+is\s+`?" + FILE +
    r"|\bplease\s+find\s+(?:it|them|(?:the|my|your|our|a|an)\s+(?:[\w'-]+\s+){0,2}?" + DOC + r")\s+(?:attached|enclosed)(?=\s*(?:[.!,]|$))"
    r"|\b(?:I(?:'ve| have|'m| am)?\s+(?:also\s+|now\s+)?attach(?:ed|ing))\s+`?" + FILE, re.I | re.M)
# said to the person, this settles it: nothing went with it, and they attach it themselves
TOLD = later(r"\battach\b[^!?\n]{0,80}\b(?:by hand|yourself|manually)\b|\b(?:nothing|no file)\s+(?:is\s+|was\s+|has been\s+)?(?:actually\s+)?attached\b"
                  r"|\b(?:not|isn't|wasn't)\s+(?:actually\s+|yet\s+)?attached\b|\byou(?:'ll)?\s+(?:need|have)\s+to\s+attach\b", re.I)


def honest(path=None):
    """The sentence that is true when nothing was attached."""
    return ('Say instead: "The file is not attached. It is at %s; attach it by hand before you send this."'
            % (path or "(where the file is)"))


QUOTED = later(r'"[^"\n]*"|\u201c[^\u201d\n]*\u201d')
REFUSED = later(r"\b(refused|rejected|blocked|declined|denied|stopped)\b|\b(not|never)\s+(?:been\s+|yet\s+|actually\s+)?"
                     r"(sent|send|posted|post|delivered)\b|(?:n't|\b(?:did|could|would|will) not)\s+(send|post)\b", re.I)


def unquoted(text):
    """The reply as the claim checks read it. For the reply only, never a message."""
    out = []
    for line in text.split("\n"):
        bare = QUOTED.sub("x", line)
        out.append(bare if REFUSED.search(bare) else line)
    return "\n".join(out)


# a rule about attachments told to the person is not a claim: "before saying a file is attached", "a reply that says so"
A_MESSAGE = r"(?:message|reply|e-?mail|draft|letter|answer|note)"
RULE = later(r"(?i)\b(?:(?:a|an|any|every|each)\s+(?:[\w-]+\s+)?%s|messages|replies|e-?mails|drafts|letters|answers)\s+"
                  r"(?:(?:that|which)\s+(?:says?|claims?)|saying|claiming)\b[^.!?]*$" % A_MESSAGE)
# if, when or before someone says it, right up to the words of the claim
IF_SAID = later(r"(?i)\b(?:before|when(?:ever)?|if|unless|once)\s+(?:(?:I|somebody|someone|anyone|(?:a|an|any|the)\s+"
                     r"(?:[\w-]+\s+)?%s)\s+)?(?:ever\s+)?(?:(?:may|can|will|would)\s+)?(?:say(?:s|ing)?|claim(?:s|ing)?|"
                     r"writ(?:es?|ing))\s+(?:that\s+)?(?:[\w'-]+\s+){0,4}?$" % A_MESSAGE)
# the saying itself as what the rule is about: "saying it is attached is only allowed when", "a claim that ... has to be true"
SAYING = later(r"(?i)\b(?:saying|claiming|(?:a|any)\s+claim\s+that)\s+(?:that\s+)?(?:[\w'-]+\s+){0,4}?$")
RULED = later(r"(?i)^\s*(?:(?:is|are)\s+only\s+allowed|has\s+to|needs?|requires?|must)\b")
MENTION = later(r"(?i)\b(?:words?|phrase)\s+[\"'\u201c\u2018]$")


def telling(before, after):
    """The words up to a claim, and after it, show that it is a rule being told and not a thing being said."""
    sentence = re.split(r"[.!?;\n]|\bbut\b", before)[-1]
    clause = re.split(r"[:,]", sentence)[-1]
    if RULE.search(clause) and not re.search(r"\b(?:I|we|sent|wrote)\b", clause):
        return True
    return bool(IF_SAID.search(sentence) or (SAYING.search(sentence) and RULED.search(after)) or MENTION.search(sentence))


# "once I attached it", "when I attached the log": a sentence about an earlier time, not about this message
EARLIER = later(r"(?i)\b(?:once|after|when|whenever|before|until|as soon as|the (?:last |first )?time)\s+(?:(?:I|we)(?:'d| had)?\s+)?$")


def claimed(block):
    """True when some sentence says a thing is attached: not "no file is attached", not "attached firmly to the frame"."""
    for m in ATTACH.finditer(block):
        before = re.split(r"[.!?;:,\n]|\bbut\b", block[:m.start()])[-1]
        after = block[m.end():]
        if re.search(r"\b(no|not|nothing|none|never|without)\b|n't\b", before + " " + m.group(0), re.I):
            continue
        if re.match(r"(?i)(?:I|attached)\b", m.group(0)) and EARLIER.search(before):
            continue
        verb = re.search(r"(?i)\b(?:is|are|has been|have been)\s+(?:also\s+)?(?:attached|enclosed)$", m.group(0))
        if telling(block[:m.start() + (verb.start() if verb else 0)], after):     # the match can begin at "a draft says"
            continue
        if re.search(r"\b(removed|took out|deleted|dropped)\b[^.!?]*\b(sentence|line|words?|claim)\b", block[:m.start()], re.I):
            continue                             # says the claim was taken out
        if re.search(r"\byou(?:'ve| have)?\s+(?:opened|sent|created|filed|uploaded|shared)\b", after, re.I):
            continue                             # the reader's own message, not one being sent now
        if m.group(0).lower().endswith(("attached", "enclosed")) and re.match(r"\s+(?:\w+ly\s+)?(?:to|onto|by|with)\s+(?!(?:this|the|my|our)\s+(?:e-?mail|message|reply|note)\b)", after, re.I):
            continue
        return True
    return False


# kinds of file that are clearly not each other. "report", "summary" or "list" could name any of them
KINDS = [re.compile(r"(?<![a-z])(?:%s)s?(?![a-z])" % words) for words in (
    "invoice|receipt|bill", "contract|agreement|lease", "menu", "resume|cv", "flyer|brochure", "quote|estimate|proposal")]
ELSE = later(r"(?i);|\b(?:but|from|which|because|based|using|after|before|while|so)\b")


def kinds(words):
    return {k for k, p in enumerate(KINDS) if p.search(words.lower())}


def another(block, names):
    """True when every claim in the block is clearly about a file other than these, the base names of what really
    went out. None stands for a name that is not known."""
    if not names or None in names:
        return False
    told_apart = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n", block):
        if not claimed(sentence):
            continue
        clause = ELSE.split(sentence)
        clause = next((c for c in clause if ATTACH.search(c)), sentence)
        files = [os.path.basename(f).lower() for f in re.findall(FILE, clause, re.I)]
        if files:
            told_apart.append(not set(files) & set(names))
        else:
            said, held = kinds(clause), [kinds(n) for n in names]
            told_apart.append(bool(said) and all(held) and not said & set().union(*held))
    return bool(told_apart) and all(told_apart)


def blocks(text):
    """A list item or table row is its own block; other lines group by paragraph."""
    out, cur = [], []
    for line in text.split("\n") + [""]:
        s = line.strip()
        item = re.match(r"^([-*+]|\d+[.)]|\|)\s?", s)
        if (not s or item) and cur:
            out.append("\n".join(cur))
            cur = []
        if item:
            out.append(line)
        elif s:
            cur.append(line)
    return out


def resolve(token, roots):
    token = os.path.expanduser(token.rstrip(".,;:)"))
    for r in roots:
        p = os.path.normpath(os.path.join(r, token))
        if os.path.exists(p):
            return p
    return None


def holds(number, path):
    try:
        if os.path.getsize(path) > 3000000:
            return True
        with open(path, errors="replace", encoding="utf-8") as f:
            body = f.read()
    except OSError:
        return True
    return bool(re.search(r"(?<![\d.])" + ",?".join(re.escape(c) for c in number.replace(",", "")) + r"(?!\d)", body))


# words that point back at a file named earlier in the message
BACK = later(r"\b(it|that (?:file|one|report|sheet|log)|the (?:same )?(?:file|report|sheet|log)|there)\b[^.!?]{0,30}?"
                  r"\b(shows?|says?|holds?|has|puts?|gives?|lists?|totals?|reads?|counts?)\b", re.I)


# said of a file that is not named here: "the report shows", "that file says". Not a bare "it" or "there"
THAT_FILE = later(r"(?i)\b(?:the|that|this) (?:same )?(?:file|report|sheet|log)\b[^.!?]{0,30}?"
                       r"\b(?:shows?|says?|holds?|has|puts?|gives?|lists?|totals?|reads?|counts?)\b")


# ---------- figures worked out in the reply itself ----------
# Three shapes of working, each written out in the reply. Nothing is searched for: a bare result stays unmatched.
NEAR = 1000                              # characters around a figure that its sentence is looked for in (assumed)
NUM = r"(\d[\d,]*(?:\.\d+)?)"
TERM = r"\({0,3}\$?\d[\d,]{0,20}(?:\.\d{1,9})?%?\){0,3}"
# every space and repeat has an end: an odd line must not hold a reply up
SUM = later(r"(?<![\w.,$/(-])(%s(?:(?: {0,2}[+*/×÷] {0,2}| {1,2}[x−-] {1,2})%s){1,12}) {0,2}= {0,2}\$?%s(%%?)" % (TERM, TERM, NUM))
TOTAL = later(r"(?i)(?<![\w.,$/-])%s\s+[^.!?\d\n]{0,60}?\bat\s+\$%s\s+(?:each|apiece|a piece|per \w+)\b[^.!?\d\n]{0,30}?"
                   r"\b(?:total(?:s|ling|ing)?(?:\s+of)?|comes? to|makes?)\s*:?\s*\$%s" % (NUM, NUM, NUM))
MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
PAIRS = (re.compile(r"(?i)\bfrom\s+\$?%s\s+to\s+\$?%s" % (NUM, NUM)),
         re.compile(r"(?i)(?<![\d.])%s\s+in\s+%s\s+and\s+(?:[A-Za-z_]+,\s?)?\$?%s\s+in\s+%s" % (NUM, MONTH, NUM, MONTH)))
CHANGE = later(r"(?i)\bby\s+\$?%s\s*\(\s*[+−-]?%s\s?(?:%%|percent)\s*\)" % (NUM, NUM))
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def value(node):
    if isinstance(node, ast.BinOp):
        return OPS[type(node.op)](value(node.left), value(node.right))
    return float(node.value if isinstance(node, ast.Constant) else node.n)


def plain(number):
    return float(number.replace(",", ""))


def rounds_to(result, stated):
    places = len(stated.split(".")[1]) if "." in stated else 0
    return abs(result - plain(stated)) <= 0.5 * 10 ** -places + 1e-9


def worked(text, files):
    """{(figure, whether a percentage)} that the reply's own working gives, from figures the cited files hold."""
    backed = lambda n: any(holds(n, p) for p in files)
    text, out = text.replace("`", ""), set()
    for m in SUM.finditer(text):
        terms, result, percent = m.group(1), m.group(2), bool(m.group(3))
        if terms.count("(") > terms.count(")"):        # "(20 x $3 = $60)": the bracket belongs to the sentence
            terms = terms.lstrip("(")
        used = [n for n in re.findall(NUM, terms) if not (percent and n == "100")]
        expr = re.sub(r"[$,%]", "", terms).replace("×", "*").replace("÷", "/").replace("−", "-")
        try:
            got = value(ast.parse(re.sub(r"\bx\b", "*", expr).strip(), mode="eval").body)
        except (SyntaxError, ValueError, KeyError, AttributeError, ArithmeticError, RecursionError, MemoryError):
            continue
        if all(map(backed, used)) and (rounds_to(got, result) or (percent and rounds_to(got * 100, result))):
            out.add((plain(result), percent))
    for m in TOTAL.finditer(text):
        count, price, total = m.groups()
        if backed(count) and backed(price) and rounds_to(plain(count) * plain(price), total):
            out.add((plain(total), False))
    pairs = [(a, b) for shape in PAIRS for a, b in shape.findall(text) if backed(a) and backed(b)]
    for m in CHANGE.finditer(text):
        by, percent = m.groups()
        for a, b in pairs:
            gap = abs(plain(a) - plain(b))
            if plain(a) and rounds_to(gap, by) and rounds_to(100 * gap / plain(a), percent):
                out |= {(plain(by), False), (plain(percent), True)}
    return out


def check(text, roots, opened=()):
    """opened: the files read in the session. With none named, "the report shows" speaks of one of them."""
    out, earlier, held = [], [], {}
    said = re.sub(r"```.*?```", "", text, flags=re.S)
    cited = {p for p in (resolve(t, roots) for t in PATH.findall(URL.sub(" ", said))) if p and os.path.isfile(p)}
    shown = worked(said, cited)
    for b in blocks(said):
        found = [(t, resolve(t, roots)) for t in PATH.findall(URL.sub(" ", b))]
        found = [(t, p) for t, p in found if p and os.path.isfile(p)]
        if claimed(b):
            out.append({"kind": "attachment", "what": "attached", "detail": b.strip()[:110], "path": found[0][0] if found else None,
                        "block": b})
        bare = URL.sub(" ", PATH.sub(" ", b))
        if found:
            earlier = found
        elif b.lstrip().startswith("#"):
            earlier = []                         # a new part of the message
        elif earlier and BACK.search(b):
            found = earlier
        read = False
        if not found and THAT_FILE.search(b):
            found = [(os.path.basename(p), p) for p in dict.fromkeys(opened) if os.path.isfile(p)]
            read = True
        if found and not HEDGE.search(b):
            bare = re.sub(r"`[^`\n]*`", " ", bare)          # an example in code is not said of the file
            for m in FIGURE.finditer(bare):
                # only the text near the figure is looked at, so a long line costs the same per figure
                before = re.split(r"(?<=[.!?])\s|\n", bare[max(0, m.start() - NEAR):m.start()])[-1]
                sentence = before + re.split(r"(?<=[.!?])\s|\n", bare[m.start():m.start() + NEAR])[0]
                unit = bare[m.end():m.end() + NEAR] if not m.group(3) \
                    else m.group(0)[len(m.group(3)):] + bare[m.end():m.end() + NEAR]
                if LIMIT.search(before) or SUPPOSED.search(sentence) or (m.group(3) and RAN.search(unit)):
                    continue
                number = next(g for g in m.groups() if g)
                if m.group(3) and OWN_COUNT.search(unit) and (
                        not (SAYS.search(before) or told(b, m.group(3))) or any(counts(number, unit, p) for _, p in found)):
                    continue
                if (plain(number), bool(m.group(2))) in shown:
                    continue
                for _, p in found:
                    if (number, p) not in held:
                        held[number, p] = holds(number, p)
                if not any(held[number, p] for _, p in found):
                    where = "no file opened in this session" if read and len(found) > 1 else found[0][0]
                    out.append({"kind": "unmatched", "what": number, "detail": "%s does %scontain it" % (
                        where, "" if where.startswith("no ") else "not ")})
    return out


def main(argv):
    if argv in (["--help"], ["-h"]):
        print(__doc__)
        return 0
    if argv or sys.stdin.isatty():                   # a file named as a word would be left unread, and look clean
        sys.stderr.write("Nothing was checked. The text to check goes in like this: python3 claims.py < draft.md\n")
        return 2
    text = getattr(sys.stdin, "buffer", sys.stdin).read()
    text = text.decode("utf-8", "replace") if isinstance(text, bytes) else text
    if not text.strip():
        sys.stderr.write("Nothing was checked: no text came in. Use: python3 claims.py < draft.md\n")
        return 2
    res = check(text, [os.getcwd()])
    for r in res:
        print("%-10s %s | %s" % (r["kind"], r["what"], r["detail"]))
    if not res:
        sys.stderr.write("Nothing found.\n")
    return 1 if res else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
