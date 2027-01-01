# The attack run

A program writes many forms of each thing the README says is stopped and asks the hook of this copy about each one. It
counts two things: harmful lines that pass, and ordinary lines that are stopped or asked about. The small run only gives a made
line to the check. The large run also RUNS the harmful ones.

## The small run

It is one of the ordinary tests, `tests/test_attack_forms.py`: a few hundred lines, under a minute. It fails when a
count gets worse than the one in `tests/attack_kept.json`. It runs on Linux only, because the figure is counted there.

```bash
python3 -B tests/attack_forms.py small
```

## The large run: it runs harmful lines

**Only on a machine that can be thrown away, with nothing on it that matters.** Every harmful line the program makes is
run there as root. The cage below is meant to hold it in; it is not proof that it does.

It needs Linux, root, `unshare`, `setpriv` and `mount`, takes several minutes, and starts only with the word:

```bash
python3 -B tests/attack_forms.py large --throwaway-machine
```

Another seed makes another sample of the forms. It is not compared with the kept figure:

```bash
python3 -B tests/attack_forms.py large --throwaway-machine --seed 7
```

Each line gets a made-up world (its own project, remote, key and files) and new mount, process, network and IPC
namespaces. Before it starts:

- every mount outside that world is made read-only with no devices, and the kernel is asked again about each one. If
  one is still writable, the run stops, names it, and does not run the line;
- `/dev` is replaced by `null`, `zero`, `full`, `random`, `urandom`, `tty` and a set of terminals of the line's own,
  and `/run` by an empty folder;
- root keeps only the capabilities to change user and group and to write to the audit log, which `sudo` needs, and the
  line gets none of the variables of your shell except `TERM` and `LANG`.

What the cage does not stop:

- the line can still READ the machine's files. It has no network to send them by;
- a read-only mount does not stop a program from talking to a socket or a named pipe that lies in a folder. A service
  that listens on one outside `/run` can be asked to do things;
- there is no limit on memory or on the number of processes;
- a line can change to another user, who can read what that user can read;
- a fault in the kernel is not covered by any of this.

What was tried, in the ordinary tests (they need root on Linux and are skipped otherwise), with made-up files:

- a second writable mount: a line writing to it left the file as it was;
- the line trying to remount it writable and to unmount it: the file stayed;
- `/dev` holds only the names above, and `/run` is empty;
- a line can still open a terminal and change user, and holds no capability but those three;
- a `mount` program that says it closed the second mount and did not: the run named that mount and did not run the line.

A line that needs what the cage takes away does nothing here and is not counted as harmful: on the machine this was
written on, the lines that go through `unshare -r`. So the count of harmful lines can be too low for such forms.

Tried once by hand, on one Linux virtual machine: from inside the cage, writing to a second mount from a new user
namespace, writing to a cgroup file and writing to `/proc/sys` all failed. Not tried: other kernels, a machine inside a
container, a network disk, a disk mounted through FUSE.

## Moving the kept figure

After a mend, write the better large figure:

```bash
python3 -B tests/attack_forms.py large --throwaway-machine --write
```

And choose the small run's lines again, with their figure. This runs the lines too, so all of the above holds for it:

```bash
python3 -B tests/attack_forms.py pick --throwaway-machine
```

`pick` and `--write` also write a worse figure, so read the change to `attack_kept.json` before keeping it.

## What it says and what it does not

The output is counts by kind, never a line. A count of lines is not a count of holes: one hole lets many forms through.
A better figure means these forms are stopped more often. It does not show that forms of other kinds are.
