#!/usr/bin/env python3
"""Run before your own test command: names a program that already listens on a port you list, with its folder.
It only looks: it stops nothing and starts no server.
  ports.py 3000 5173            ends with 0 when all are free, 1 when one is held
  ports.py 3000 && npm test     the tests run only when the port is free"""
_own = (__file__.replace("\\", "/").rpartition("/")[0] or ".") + "/own_code.py"
exec(compile(open(_own, "rb").read(), _own, "exec"))  # our modules: source only
import csv, glob, os, shutil, socket, subprocess, sys


def out(cmd):
    """What a program printed, "" when it is not there or took too long."""
    try:
        return subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace",
                              timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def lsof(port):
    program = shutil.which("lsof") or "/usr/sbin/lsof"
    found, pid = {}, None
    for line in out([program, "-nP", "-iTCP:%d" % port, "-sTCP:LISTEN", "-Fpc"]).split("\n"):
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("c") and pid:
            folder = [l[1:] for l in out([program, "-a", "-p", str(pid), "-d", "cwd", "-Fn"]).split("\n")
                      if l.startswith("n")]
            found[pid] = (pid, line[1:], folder[0] if folder else "")
    return list(found.values())


def proc(port):
    """Linux without lsof: the listening sockets of /proc/net, then who has one of them open."""
    sockets = set()
    for table in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with open(table) as f:
                rows = [l.split() for l in f.readlines()[1:]]
        except OSError:
            continue
        sockets |= {"socket:[%s]" % r[9] for r in rows if r[3] == "0A" and int(r[1].rsplit(":", 1)[1], 16) == port}
    found = {}
    for link in glob.glob("/proc/[0-9]*/fd/*") if sockets else []:
        pid = int(link.split("/")[2])
        try:
            if pid in found or os.readlink(link) not in sockets:
                continue
            with open("/proc/%d/comm" % pid) as f:
                name = f.read().strip()
            found[pid] = (pid, name, os.readlink("/proc/%d/cwd" % pid))
        except OSError:                             # ended meanwhile, or another user's
            continue
    return list(found.values())


def windows(port):
    """netstat and tasklist. Windows does not say a program's folder."""
    pids = set()
    for line in out(["netstat", "-ano", "-p", "TCP"]).split("\n") + out(["netstat", "-ano", "-p", "TCPv6"]).split("\n"):
        word = line.split()
        # a listener has no other end; the word for its state is in the system's language
        if len(word) == 5 and word[1].rsplit(":", 1)[-1] == str(port) and word[2].rsplit(":", 1)[-1] == "0":
            pids.add(int(word[4]))
    found = []
    for pid in sorted(pids):
        rows = list(csv.reader(out(["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"]).split("\n")))
        found.append((pid, next((r[0] for r in rows if len(r) > 1 and r[1] == str(pid)), "not named"), ""))
    return found


def holders(port):
    """[(process number, program, folder or "")]"""
    if os.name == "nt":
        return windows(port)
    return lsof(port) or (proc(port) if os.path.isdir("/proc/net") else [])


def answers(port):
    """True when something takes a connection on this computer."""
    for host in ("127.0.0.1", "::1"):
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except OSError:
            continue
    return False


def plain(words):
    """A program chooses its own name and folder: no control character of theirs reaches the screen."""
    return "".join(c for c in words if c.isprintable())


def held(port):
    """A line for each program on the port; [] when it is free."""
    lines = ["Port %d is held by %s, process %d%s." % (
        port, plain(name), pid, ", in the folder %s" % plain(folder) if folder else "")
        for pid, name, folder in holders(port)]
    if not lines and answers(port):
        lines = ["Port %d is held by a program that cannot be seen from here." % port]
    return lines


def main(argv):
    if argv in (["--help"], ["-h"]):
        print(__doc__)
        return 0
    wrong = [a for a in argv if not (a.isascii() and a.isdigit() and 0 < int(a) < 65536)]
    if wrong:
        print("%r is not a port number (1 to 65535). Nothing was looked at.\n" % wrong[0])
    if not argv or wrong:
        print(__doc__)
        return 2
    busy = []
    for port in dict.fromkeys(int(a) for a in argv):
        busy += held(port)
    for line in busy:
        print(line)
    if busy:
        print("Your tests may reach that program instead of yours. Rulestop stops nothing: if it is left over, "
              "close it yourself and run this again.")
        return 1
    print("Every listed port is free.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
# rulestop: whole
