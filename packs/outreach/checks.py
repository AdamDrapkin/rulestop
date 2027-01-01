"""The Outreach pack. It reads the call a send tool is about to make; it sends nothing. What it has seen
goes into .rulestop/outreach-log.tsv (time, recipient, a hash of the message), never the message itself."""
import base64, datetime, hashlib, json, os, re

import behind, beside, lib, packs, shell
from backstop import later

SENDER = ("from", "sender", "reply_to", "replyto", "inboxphonenumber")
BODY = ("subject", "body", "text", "message", "content", "html")
HOLE = later(r"\{\{[^{}]*\}\}|\{(?:first|last|full|company)?[_ ]?name\}|\{company\}"
                  r"|\[(?:(?:your|their) )?(?:(?:first|last|full|company|customer|client|contact|business)[ _])?(?:name|company)\]|\*\|\w+\|\*|\[insert\b[^\]]*\]"
                  r"|<(?:first|last|full|company)?[_ ]?(?:name|company)>|%(?:(?:first|last|full|company)[_ ]?name|company)%", re.I)


def texts(value):
    if isinstance(value, dict):
        return [t for v in value.values() for t in texts(v)]
    if isinstance(value, list):
        return [t for v in value for t in texts(v)]
    return [value] if isinstance(value, str) else []


RECIPIENT = later(r"(?i)^(to|cc|bcc)$|^(to|cc|bcc)[_-]?(emails?|address(es)?)$|^(send|mail|email)[_-]?to$|recipient|^to[_-]?(email|number|phone)|^emails?$|^e-?mail_?address|phone|^channel(_id)?$|^chat_id$")
FROM = later(r"(?i)^(from|sender|reply_?to|inbox)")
WORDS = later(r"(?i)subject|body|text|message|content|html")


def leaves(value, chain=(), numbers=False):
    """(the names it lies under, the text) for every text of a call, however deep."""
    if isinstance(value, dict):
        return [p for k, v in value.items() for p in leaves(v, chain + (str(k),), numbers)]
    if isinstance(value, list):
        return [p for v in value for p in leaves(v, chain, numbers)]
    if numbers and type(value) is int and value >= 1000000:            # a phone number may be given as a JSON number
        return [(chain, str(value))]
    return [(chain, value)] if isinstance(value, str) else []


# names whose values hold addresses or ids of the message itself or of the sender, never somebody it goes to
NOT_WHO = later(r"(?i)message_?id|in_reply_to|references|thread|user_?id|account|mailbox|signature")


COUNTED = later(r"(?i)order|ticket|invoice|amount|price|total|count|size|timestamp")


def pieces(ti):
    """Every text of a call that is nothing but an address or a number, under whatever name."""
    out = []
    for chain, text in leaves(ti, numbers=True):
        if not chain or any(FROM.match(k) or NOT_WHO.search(k) for k in chain):
            continue
        parts = re.split(r"[,;]", text)
        if all(re.fullmatch(EMAIL, w) for w in text.split()):       # addresses with only spaces between
            parts = [w for t in parts for w in t.split()]
        for t in parts:
            t = t.strip()
            if re.fullmatch(r"\d+", t) and COUNTED.search(chain[-1]):       # an order number is nobody's phone
                continue
            found = address(t)
            if re.fullmatch(EMAIL, t) or re.fullmatch(r"[^<>\n]*<\s*%s\s*>" % EMAIL, t) or number(found):
                out.append((t, found))
    return out


def words_of(ti):
    """(all the words of a call, the words the message is told by when it is sent again). Words are every text that
    holds a space, and every text below a name for words, except what names a sender or a recipient."""
    every, named = [], []
    for chain, text in leaves(ti):
        if not chain or chain[-1].lower() == "raw" or any(FROM.match(k) or RECIPIENT.search(k) for k in chain):
            continue
        under = any(WORDS.search(k) for k in chain) and not re.fullmatch(EMAIL, text.strip())
        if under or re.search(r"\s", text.strip()):
            every.append(text)
            if under:
                named.append(text)
    return "\n".join(every), "\n".join(named or every)


def raw_mail(ti):
    """(who, words) of a mail a call carries whole and base64-coded under "raw"."""
    who, out = [], []
    for chain, text in leaves(ti):
        if chain and chain[-1].lower() == "raw":
            try:
                mail = base64.urlsafe_b64decode(text.strip().replace("+", "-").replace("/", "_") + "==")
            except ValueError:
                continue
            mail = mail.decode("utf-8", "replace").replace("\r\n", "\n")
            head, _, body = mail.partition("\n\n")
            head = re.sub(r"\n[ \t]+", " ", head)
            who += [a.lower() for line in re.findall(r"(?mi)^(?:to|cc|bcc):.*$", head) for a in re.findall(EMAIL, line)]
            out += re.findall(r"(?mi)^subject:(.*)$", head) + [body]
    return who, "\n".join(out)


def recipients(ti):
    """Who it goes to: what stands under a name for a recipient, any address or number below such a name, and under
    any other name an email address or a number with "+" that stands alone."""
    out = []
    for chain, text in leaves(ti, numbers=True):
        if not chain or any(FROM.match(k) for k in chain):
            continue
        if re.fullmatch(r"(?i)channel(_id)?", chain[-1]) and re.fullmatch(SLACK, text.strip()):
            out.append("#" + text.strip().lower())                      # a Slack channel by its id, as "#name" is
        elif RECIPIENT.search(chain[-1]):
            out += [w for t in re.split(r"[,;]", text) if t.strip() for w in addresses(t)]
        elif any(RECIPIENT.search(k) for k in chain[:-1]):
            found = address(text)
            if "@" in found or found.startswith("#") or re.fullmatch(r"\d{7,}", found):
                out.append(found)
    # some fields hold no recipient
    side = {a for chain, text in leaves(ti) if chain and SIDE.search(chain[-1]) and not RECIPIENT.search(chain[-1])
            for a in map(address, re.split(r"[,;]", text))}
    out += [found for t, found in pieces(ti) if ("@" in t or t.startswith("+")) and found not in side]
    return list(dict.fromkeys(out))


def number(text):
    return text if re.fullmatch(r"\d{7,}", text) else None


def addresses(text):
    """Every address of one piece: what stands in angle brackets is where it goes, whatever the name before says."""
    angle = re.findall(r"<([^<>]*@[^<>]*)>", text)
    if angle:
        return [address(a) for a in angle]
    found = re.findall(EMAIL, text)
    return [f.lower() for f in found] if len(found) > 1 else [address(text)]


# C or G and capitals and digits; "D..." is a direct message to one person
SLACK = r"[CG](?=[A-Z0-9]*\d)[A-Z0-9]{7,}"
# a WhatsApp chat id is its phone number
CHAT = r"(?<![\w.+-])\+?(\d{7,15})(?::\d+)?@(?:c\.us|s\.whatsapp\.net)(?![\w-]|\.\w)"
SIDE = later(r"(?i)support|return[_-]?path|bounce|help|footer|unsubscribe|feedback")


def address(text):
    """An address as compared: the email inside the text, a phone number's digits, or the text itself."""
    text = re.sub(r"(?i)^\s*(?:(?:tel|sms|mms|whatsapp|viber|signal|rcs|sip|mailto):|(?:https?://)?wa\.me/)", "", text)
    chat = re.search("(?i)" + CHAT, text)
    if chat:
        return chat.group(1)
    email = re.search(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+", text)
    if email:
        return email.group(0).lower().strip("'")
    plain = re.sub(r"(?i)\s*\b(?:ext\.?|extension|x)\s*[=:.]?\s*\d{1,6}\s*$", "", text)
    if len(re.sub(r"\D", "", plain)) >= 7:
        text = plain
    digits = re.sub(r"\D", "", text)
    return digits if len(digits) >= 7 and re.fullmatch(r"[+\d\s().-]+", text.strip()) else text.strip().lower()


def box(text):
    """The mailbox: "sam+news@" is delivered to "sam@"."""
    return re.sub(r"\+[^@+]*(?=@)", "", text)


def blocked(who, listed):
    who = box(address(who))
    for entry in listed:
        if entry.startswith("@"):
            if who.endswith(entry):
                return True
        elif who == box(address(entry)):
            return True
        elif number(who) and number(address(entry)) and who[-10:] == address(entry)[-10:]:    # with or without the country
            return True
    return False


MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|"
         r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?![a-z])\.?")
DATE = later(r"(?<![\w+./-])(?:\d{4}-\d\d?-\d\d?|\d\d?([/.-])\d\d?\1(?:\d{4}|\d\d)|\d\d?/\d\d?|\d\d?:\d\d(?::\d\d)?|"
             r"(?<!\b\d\d )\d\d?(?:st|nd|rd|th)?[ -]" + MONTH + r"(?:,?[ -](?:19|20)\d\d)?|"
             + MONTH + r"(?:[ -]\d\d?(?:st|nd|rd|th)?)?,?(?:[ -](?:19|20)\d\d)?(?<=\d))(?![\w/:-]|\.\d)")
# one space, point or dash joins the groups of a number: " - " ends it
NUMBER = later(r"(?<![\w.+-])\+?\(?\d+(?:(?:\) ?| ?\(|[ .-])\(?\d+)*(?![\w])")
LISTED = later(r"(?<![^\s<>(),;:\"\[\]])[\w.+'-]+@[\w-]+(?:\.[\w-]+)+(?![^\s<>(),;:\"\[\].!?])")
DOMAIN = later(r"(?<![\w.+'-])@[\w-]+(?:\.[\w-]+)+")


def line_parts(line):
    """Who one line of the known-contacts list names. After " #" nothing is read."""
    line = re.split(r"(?:^|\s)#", line.replace("\ufeff", "").strip().lower())[0]
    line = re.sub("[\u2010-\u2015\u2212]", "-", line.replace("\u00a0", " ")).replace("\u2019", "'").strip()
    found = []

    def take(sub, text, get):
        def one_(m):
            found.append(get(m))
            return " | "
        return sub(one_, text)
    rest = take(re.compile(CHAT).sub, line, lambda m: m.group(1))
    rest = take(LISTED.sub, rest, lambda m: m.group(0).strip("'"))
    rest = take(DOMAIN.sub, rest, lambda m: m.group(0))
    rest = DATE.sub(" | ", rest)
    rest = re.sub(r"(?<=[\d)])[ ,]*(?:ext\.?|extension|x)\s*[=:.]?\s*\d{1,6}(?!\w)", " | ", rest)
    rest = re.sub(r"(\+\d{1,3}) ?\(0\)", r"\1 ", rest)
    notes = re.findall(r"[(\[][^()\[\]]*[a-z][^()\[\]]*[)\]]", rest)
    for note in notes:
        rest = rest.replace(note, " | ")
    for m in NUMBER.finditer(" ".join([rest] + notes)):
        digits = re.sub(r"\D", "", m.group(0))
        if len(digits) >= 7:
            found.append(digits)
    return found


def entries(name, every=True):
    """What the lines of a list name, or with every=False the first thing each line names."""
    out = []
    for line in lib.read(lib.home(name)).splitlines():
        out += line_parts(line) if every else line_parts(line)[:1]
    return out


def all_known(who, ti):
    """Every recipient is on the person's own list of contacts. An address under any other key counts too, so a
    stranger in a field this pack does not know keeps the opt-out check on."""
    known = entries("known-contacts.txt", every=False)     # an address in a note beside one is not known by that
    other = [address(t) for k, v in ti.items() if k not in BODY and k.lower() not in SENDER
             for t in texts(v) for t in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", t)]
    return bool(who) and all(w.startswith("#") or blocked(w, known) for w in who + other)


END_ = r"(?=[)\]]*(?:[.!?](?!\w)|\s*\Z|[ \t]*\r?\n[ \t]*\r?\n))"
STOPS = r"(?:(?:\s+to\s+stop)?" + END_ + r"|\s+(?:writing|emailing|messaging|contacting|at\s+any\s+time)(?!\w))"


def says_stop(body, words):
    """True when the words hold one of the ways out, from the start of a word, quotes aside."""
    plain = re.sub("[\"'*\u2018\u2019\u201c\u201d]", "", body.lower())
    for w in (str(w).lower() for w in words if str(w).strip()):
        # "want me to stop by on Tuesday?" is a visit: "stop" counts at the end of its sentence or before these
        after = STOPS if re.search(r"(?<!\w)stop$", w) else ""
        if re.search(r"(?<!\w)(?:want|like) me to stop$", w):      # asked as a question it is no way out
            after += r"(?![^.!?]*\?)"
        if re.search(r"(?<!\w)" + re.escape(w).replace("\\ ", r"\s+") + after, plain):
            return True
    return False


def one(who):
    """One person as the twice check knows them: the mailbox, or a number's last ten digits."""
    return who[-10:] if number(who) else box(who)


def history():
    return [p for p in (line.split("\t") for line in lib.read(lib.shared("outreach-log.tsv")).split("\n")) if len(p) == 3]


MAILERS = ("mail", "mailx", "s-nail", "sendmail", "msmtp", "mutt", "neomutt", "swaks")


EMAIL = r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"


UNSEEN = "(a recipient the command does not show)"


def file_text(path, cwd):
    full = shell.abspath(path, cwd)
    try:
        return lib.read(full) if os.path.isfile(full) and os.path.getsize(full) < 200000 else ""
    except (OSError, ValueError):
        return ""


LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


def python_mail(code):
    """(who, words) of the mail that Python code sends with smtplib, from the text written in it, or None."""
    if "smtplib" not in code:
        return None
    import ast    # here: slow to load, and few commands need it
    try:
        nodes = list(ast.walk(ast.parse(code)))
    except (SyntaxError, ValueError, RecursionError):
        return None
    imported = [a.name for n in nodes if isinstance(n, ast.Import) for a in n.names] + [
        n.module for n in nodes if isinstance(n, ast.ImportFrom)]
    calls = [n for n in nodes if isinstance(n, ast.Call)]

    def called(n):
        return getattr(n.func, "attr", getattr(n.func, "id", ""))
    if "smtplib" not in imported or not {"sendmail", "send_message"} & set(map(called, calls)):
        return None
    hosts = [n.args[0].value for n in calls if called(n) in ("SMTP", "SMTP_SSL", "LMTP") and n.args
             and isinstance(n.args[0], ast.Constant)]
    if hosts and all(h in LOCAL_HOSTS for h in hosts):     # a try, not a send
        return None
    set_to, froms, tos, filled = {}, [], [], []
    for n in nodes:
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    set_to[t.id] = n.value
                key = isinstance(t, ast.Subscript) and getattr(getattr(t.slice, "value", t.slice), "value",
                                                              getattr(t.slice, "value", None))
                if str(key).lower() in ("from", "reply-to", "sender"):
                    froms.append(n.value)
                elif str(key).lower() in ("to", "cc", "bcc"):
                    tos.append(n.value)
        elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod):
            filled.append(n.left)
    for n in calls:
        name = called(n)
        if name == "sendmail":
            froms += n.args[:1]
            tos += n.args[1:2]
        elif name == "send_message":
            froms += n.args[1:2]
            tos += n.args[2:3]
        elif name == "login":
            froms += n.args[:1]
        elif name == "format":
            filled.append(getattr(n.func, "value", None))
        froms += [k.value for k in n.keywords if k.arg == "from_addr"]
        tos += [k.value for k in n.keywords if k.arg == "to_addrs"]

    def found(values):
        out = []
        for v in values:
            v = set_to.get(v.id, v) if isinstance(v, ast.Name) else v
            out += [address(e) for x in ast.walk(v) if isinstance(x, ast.Constant) and isinstance(x.value, str)
                    for e in re.findall(EMAIL, x.value)] if v is not None else []
        return out
    texts_ = [n.value for n in nodes if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    sender = set(found(froms)) - set(found(tos))
    who = [a for a in dict.fromkeys(address(e) for t in texts_ for e in re.findall(EMAIL, t)) if a not in sender]
    if not who:
        return None
    # a template: its blanks are meant
    filled = [set_to.get(v.id, v) if isinstance(v, ast.Name) else v for v in filled]
    blank = {v.value for v in filled if isinstance(v, ast.Constant)}
    return who, "\n".join(t for t in texts_ if re.search(r"\s", t) and t not in blank)


def mails(cmd, cwd):
    """(who, words) of each mail a shell command sends, also from a script it runs that can be opened."""
    try:
        found = list(shell.commands(cmd, cwd))
    except ValueError:
        return []
    out, piped, dry = [], "", False
    for verb, args, _, where, here, *more in found:
        # trial runs: see the two names set below
        preview, dry = dry or "--dry-run" in args, verb.startswith("python") and "--dry-run" in args and "-c" not in args
        here_dir = where or cwd
        if verb in ("echo", "printf"):
            piped = " ".join(a for a in args if a not in ("-e", "-n")).replace("\\n", "\n")
            continue
        if verb == "cat":
            piped = "\n".join(file_text(a, here_dir) for a in args if not a.startswith("-")) or str(here or "")
            continue
        words, texts_, rest = [], [], []
        if verb.rstrip("0123456789.") == "python":       # a script that is run arrives as the text of "-c"
            code = [args[k + 1] for k, a in enumerate(args[:-1]) if a == "-c"] + [str(here or "")]
            sent = None if preview else python_mail("\n".join(code).strip())
            if sent and sent not in out:
                out.append(sent)
            piped = ""
            continue
        if verb == "curl":
            for k, a in enumerate(args[:-1]):
                if a == "--mail-rcpt":
                    words.append(args[k + 1])
                elif a in ("-T", "--upload-file"):
                    texts_.append(piped if args[k + 1] in ("-", ".") else file_text(args[k + 1], here_dir))
        elif verb in MAILERS:                     # -f, -r and --from name the sender
            for k, a in enumerate(args):
                before = args[k - 1] if k else ""
                if before in ("-s", "--subject", "--body"):
                    texts_.append(a)
                elif before == "-i" and verb in ("mutt", "neomutt"):
                    texts_.append(file_text(a, here_dir))
                elif before not in ("-f", "-r", "-a", "--from", "-h"):
                    value = a.partition("=")[2] if a.startswith("--to=") else a
                    if re.search(EMAIL, value):
                        words.append(value)
                    elif not a.startswith("-"):
                        rest.append(a)            # "< file" and "<<< words" arrive as plain words
        else:
            piped = ""
            continue
        texts_ += [file_text(a, here_dir) or (a if " " in a else "") for a in rest]
        texts_ += [str(here or ""), piped if "|" in cmd or verb in shell.SHELLS else ""]
        body = "\n".join(t for t in texts_ if t)
        if verb in ("sendmail", "msmtp"):     # read the headers whatever the flags say: -t, -ti, --read-recipients
            words += re.findall(r"(?mi)^(?:to|cc|bcc):.*$", re.sub(r"\r?\n[ \t]+", " ", body))
        who = [address(t) for w in words for t in re.findall(EMAIL, w)]
        if not who and verb in MAILERS:        # "mail $(cat list)", "xargs mail": it goes to somebody unseen
            values = ("-s", "--subject", "--body", "-f", "-r", "-a", "--from", "-h")
            if more[:1] == [True] or any("$" in a or "`" in a for k, a in enumerate(args)
                                         if (args[k - 1] if k else "") not in values):
                who = [UNSEEN]
        if who:
            out.append((list(dict.fromkeys(who)), body))
        piped = ""
    return out


def fingerprint(who, body, call=None):
    """What a second pass is for: these recipients, these words and every other field of a connected tool's call."""
    what = [sorted(who), body.strip()] + ([call] if call else [])
    return hashlib.sha256(json.dumps(what, sort_keys=True).encode()).hexdigest()[:16]


def second_pass(who, body, call=None):
    """(reason, fix) while no pass is recorded for exactly this message, else None."""
    if not body.strip():
        return ("its words are not in the call, so no second pass can be tied to it.",
                "Send the words in the call itself, then have them passed.")
    mark = fingerprint(who, body, call)
    with lib.State("outreach-passed") as passed:
        if mark in passed:
            return None
    with lib.State("outreach-waiting") as waiting:
        waiting[mark] = {"to": who, "words": body, "call": call}
        for k in list(waiting)[:-20]:
            del waiting[k]
    return ("no second pass is recorded for this recipient and these words.",
            'Have somebody else read them, then they run: %s . Send the same words again.' % behind.line(PASSED, mark))


# ---------- a second reader: the note has to come from another helper than the one that sends ----------
PASSED = os.path.join(lib.PLUGIN, "packs", "outreach", "passed.py")
FILLED_IN = later(r"\$[A-Za-z_{(]|`")


def actor(d):
    """Who acts, as the tool says it: the session and, inside it, the helper. None where the tool does not say. Claude
    Code names the helper ("agent_id") in a helper's calls only, so a call of its without one is the main agent's. The
    other tools are asked through adapt.py, which hands no such name on: there, no name means that nobody said."""
    session, helper = str(d.get("session_id") or ""), str(d.get("agent_id") or "")
    if not session or not helper and (os.environ.get("RULESTOP_DOOR") or "claude") != "claude":
        return None
    return "%s/%s" % (session, helper or "main")


def whole_mark(who, body, call):
    """What a second reader's note is for: the recipients, the words, and every other field of the call."""
    return hashlib.sha256(json.dumps(["reader", sorted(who), body, call], sort_keys=True).encode()).hexdigest()[:16]


def reader_line(*words):
    return behind.line(PASSED, *words)


def helper_line():
    """Money on stop holds that helper too. It gets no way past on its own: what it reads is words the agent wrote,
    so a helper let through for them could be told anything."""
    if "money" not in packs.on() or packs.mode("money") != "block":
        return ""
    return (' With the Money pack on stop, that helper needs its own line in .rulestop/budget.json first: ask with '
            'python3 "%s" ask, or the person adds one.' % os.path.join(lib.PLUGIN, "scripts", "budget.py").replace("\\", "/"))


def second_reader(d, who, body, call):
    """(reason, fix) while no other helper has noted that it read exactly this message, else None."""
    if not body.strip():
        return ("its words are not in the call, so no reader's note can be tied to it.",
                "Send the words in the call itself, then have another helper read them.")
    mine = actor(d)
    if not mine:
        return ("this tool does not say which helper acts, so it is not known whether another one read it.",
                'The person sends it. Or they set "second_pass" instead of "second_reader" in .rulestop/packs.json, '
                "which asks for a pass and not for who gave it.")
    mark = whole_mark(who, body, call)
    with lib.State("outreach-passed") as passed:
        done = mark in passed                          # the command itself ran, and was not only asked for
    with lib.State("outreach-readers") as readers:
        by = [w for w, how in readers.get(mark, {}).items() if how == "passed"] if done else []
    if any(w != mine for w in by):
        return None
    with lib.State("outreach-waiting") as waiting:
        shown = waiting.pop(mark, {}).get("shown")     # put last, so that it is not the next to be forgotten
        waiting[mark] = {"to": who, "words": body, "by": mine, "call": call, "shown": shown}
        for k in list(waiting)[:-20]:
            del waiting[k]
    return ("the only note for it is by the helper that sends it." if by else
            "no other helper has noted that it read exactly this message.",
            "Have another helper read it. That one runs: %s and, when nothing is wrong with it, as a call of its own: %s . "
            "Then make the same call again.%s" % (reader_line("--show", mark), reader_line(mark), helper_line()))


def reader_calls(cmd, cwd):
    """(mark, is it only shown) for each time a command runs passed.py."""
    if "passed.py" not in cmd:
        return []
    try:
        found = list(shell.commands(cmd, cwd))
    except ValueError:
        return []
    out = []
    for verb, args, _, where, *_ in found:
        at = next((k for k, a in enumerate(args) if os.path.basename(a) == "passed.py"
                   and os.path.realpath(shell.abspath(a, where or cwd)) == os.path.realpath(PASSED)), None)
        if at is not None and verb.rstrip("0123456789.") in shell.INTERPRETERS:
            rest = args[at + 1:]
            out += [(a, "--show" in rest) for a in rest if re.fullmatch(r"[0-9a-f]{16}", a)]
    return out


def note_reader(d, cmd):
    """Write down which helper had a waiting message shown to it, and which one then passed it."""
    calls, who, out = reader_calls(cmd, d["cwd"]), actor(d), []
    if not calls or not who:
        return out
    with lib.State("outreach-waiting") as waiting:
        by = {mark: waiting[mark].get("by") for mark, _ in calls if mark in waiting}
        opened = {mark for mark in by if waiting[mark].get("shown")}       # the command that shows it did run
    with lib.State("outreach-readers") as readers:
        seen = {mark for mark in opened if who in readers.get(mark, {})}   # before this line: not shown inside it
        for mark, shown in calls:
            if mark not in by:
                continue
            if not shown and by[mark] == who:
                out.append(("second-reader", "Action", "the helper that wants to send this message cannot be its second "
                            "reader.", "Have another helper read it and run this line."))
            elif not shown and mark not in seen:
                out.append(("second-reader", "Action", "this helper has not had the message shown to it.",
                            "Run %s first and read it. Then run this line, as a call of its own." % reader_line("--show", mark)))
            else:
                old = readers.pop(mark, {})
                readers[mark] = dict(old, **{who: "shown" if shown and old.get(who) != "passed" else "passed"})
        for k in list(readers)[:-200]:
            del readers[k]
    return out


def unread_part(cmd, cwd):
    """What of a mail's words cannot be read from the shell command, or None. Only the plain forms are taken: words
    in the command, or in a file that can be opened, handed to the mail program by echo, printf, cat or "<"."""
    bare = cmd if "<<" in cmd else re.sub(r"""\\.|"(?:\\.|[^"\\])*"|'[^']*'""",
                                          lambda m: "''" if m.group(0)[0] == "'" else m.group(0), cmd)
    if FILLED_IN.search(bare):
        return "a variable or another command's output"
    makers = 0
    for verb, args, _, where, *_ in shell.commands(cmd, cwd):
        sends = verb in MAILERS or verb == "curl"
        files = []
        if verb == "cat":
            files = [a for a in args if not a.startswith("-")]
        elif verb == "swaks":                      # it takes a file's name for the words, and reads it itself
            if any(a.startswith("@") or b in ("--data", "-d") or b == "--body" and os.path.isfile(shell.abspath(a, where or cwd))
                   for b, a in zip([""] + args, args)):
                return "a file swaks reads"
        elif verb in MAILERS:
            files = [a for k, a in enumerate(args) if not a.startswith("-") and " " not in a and not re.search(EMAIL, a)
                     and args[k - 1 if k else 0] not in ("-s", "--subject", "--body", "-f", "-r", "-a", "--from", "-h", "-S", "-A")]
        elif verb == "curl":
            files = [args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-T", "--upload-file") and args[k + 1] not in ("-", ".")]
        elif verb not in ("", "cd", "echo", "printf"):
            return "what %s does" % verb
        shut = next((a for a in files if not file_text(a, where or cwd)), None)
        if shut:
            return "the file %s" % shut
        makers = 0 if sends else makers + (verb in ("echo", "printf", "cat"))
        if makers > 1:
            return "what several commands print together"
    return None


def pre(d, tool, ti):
    s = packs.settings("outreach")
    if tool == "Bash":
        cmd = str(ti.get("command") or "")
        out = note_reader(d, cmd) if s.get("second_reader") else []
        for who, body in mails(cmd, d["cwd"]):
            if who == [UNSEEN]:
                if s.get("second_pass") or s.get("second_reader"):
                    out.append(("second-pass", "Message", "who it goes to cannot be read from the command.",
                                "Write the address in the command."))
                continue
            out += judge(s, who, body, {}, d, call={"command": cmd})
        return out
    inner = ti.get("tools") if tool.startswith("mcp__") else None
    if isinstance(inner, list) and any(isinstance(x, dict) and x.get("tool_slug") for x in inner):
        server = tool.rsplit("__", 1)[0]                   # a connector that runs other tools for the agent
        return [found for x in inner if isinstance(x, dict) and x.get("tool_slug") and isinstance(x.get("arguments"), dict)
                for found in pre(d, server + "__" + str(x["tool_slug"]).lower(), x["arguments"])]
    name = tool.split("__")[-1].lower()
    usual = str(s.get("send_tools") or "").strip() in ("", packs.meta("outreach")["settings"]["send_tools"])    # not narrowed
    made = usual and re.fullmatch(r"(create|post)_(message|sms|email)", name)
    if not (re.search(lib.tool_pattern("outreach", s, "send_tools"), tool) or (usual and beside.sends(tool)) or made) or (
            "draft" in name and "send" not in name):
        return []
    body, told = words_of(ti)
    also, mail = raw_mail(ti)
    body, told = "\n".join(filter(None, (body, mail))), "\n".join(filter(None, (told, mail)))
    reply = "reply" in name and not re.search(r"(no|not).?reply", name)
    return judge(s, list(dict.fromkeys(recipients(ti) + also)), body, ti, d, reply=reply, told=told)


def judge(s, who, body, ti, d, reply=False, call=None, told=None):
    """The findings for one message; it is written to the log unless it was stopped."""
    lib.keep_private()
    with lib.locked("outreach-log", lib.shared):       # read and written as one step: sessions may send at once
        return judged(s, who, body, ti, d, reply, call, body if told is None else told)


def judged(s, who, body, ti, d, reply, call, told):
    own = [str(a).strip().lower() for a in s.get("own_addresses") or []]
    if who and own and all(blocked(w, own) for w in who):      # a mail to yourself
        return []
    out = []

    def found(check, reason, fix):
        out.append((check, "Message", reason, fix))
    if not reply and not all(w.startswith("#") for w in who) and body and not all_known(who, ti) \
            and not says_stop(told, s.get("opt_out_words") or []):     # not by a side field
        found("opt-out", "it gives no way to stop getting messages.",
              "Ask the person whether this is a known contact. If it is, they add the address or @domain to "
              ".rulestop/known-contacts.txt themselves. If not, add a line saying how to opt out, as 'Reply STOP to opt out.'")
    hole = HOLE.search(body)
    if hole:
        found("placeholder", "it still holds %s." % hole.group(0)[:40], "Fill it in, or take it out.")
    seen = history()
    others = [w for w in who if not (own and blocked(w, own))]      # a copy to yourself is no second send
    mark = hashlib.sha256(" ".join(told.split()).lower().encode()).hexdigest()[:16]
    again = [w for w in others if body and any(one(p[1]) == one(w) and p[2] == mark for p in seen)]
    if again:
        found("twice", "%s was already sent this message." % again[0], "Do not send it again.")
    today = datetime.date.today().isoformat()
    sent = sum(1 for p in seen if p[0].startswith(today))
    if sent + len(others) > s.get("per_day", 20):
        found("day-limit", "it goes over the limit of %d recipients a day." % s.get("per_day", 20), "Send the rest tomorrow.")
    if s.get("second_reader") and not out:         # asked last: a message with another fault is not worth a reader yet
        unread = call and unread_part(call["command"], d["cwd"])
        waiting = ("part of its words cannot be read from the command (%s)." % str(unread)[:80],
                   "Send it in a command of its own, with the words in it or in one file that it names.") if unread else second_reader(d, who, body, call or ti)
        if waiting:
            found("second-reader", *waiting)
    elif s.get("second_pass") and not out:
        waiting = second_pass(who, body, ti)
        if waiting:
            found("second-pass", *waiting)
    if not (out and packs.mode("outreach") == "block"):        # a stopped message did not go out
        lib.keep_private()
        now = datetime.datetime.now().strftime("%H:%M:%S")
        lines = ["%sT%s\t%s\t%s\n" % (today, now, re.sub(r"\s", " ", w), mark) for w in others]
        with lib.append_private(lib.shared("outreach-log.tsv")) as f:
            f.write("".join(lines))             # now, inside the lock: a second session sees it at once
        d.setdefault("went_out", []).extend(lines)    # taken back if another check stops the call
    return out


def take_back(lines):
    """Take out of the log what was written for a call that did not go out after all."""
    path = lib.shared("outreach-log.tsv")
    with lib.locked("outreach-log", lib.shared):
        with open(path, "rb") as f:
            left = f.read().splitlines(True)
        for line in lines:
            line = line.encode("utf-8")
            found = [i for i, one in enumerate(left) if one.rstrip(b"\r\n") == line.rstrip(b"\n")]
            if found:
                del left[found[-1]]
        lib.write_whole(path, b"".join(left), 0o600)
# rulestop: whole
