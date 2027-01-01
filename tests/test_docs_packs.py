"""docs/install.md says how to switch a pack on from a terminal and how to set it to stop, and its lines do that."""
import os, re, subprocess, unittest

from test_claims import Base, ROOT


def section():
    with open(os.path.join(ROOT, "docs", "install.md"), encoding="utf-8") as f:
        found = re.search(r"(?ms)^## Switch a pack on\n(.*?)(?=^## |\Z)", f.read())
    return found.group(1) if found else ""


def lines():
    return [x.split("#")[0].strip() for block in re.findall(r"(?ms)^```sh\n(.*?)^```", section()) for x in block.splitlines()
            if x.startswith("python3 ")]


class Packs(Base):
    def run_line(self, line):
        r = subprocess.run(line, shell=True, cwd=self.p, env=dict(self.env, R=ROOT), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, line + "\n" + r.stdout + r.stderr)
        return r.stdout

    def money(self):
        return re.search(r"money +\[([^\]]*)\]", self.run_py("setup.py", "--packs").stdout).group(1)

    def test_the_printed_lines_switch_on_set_to_stop_warn_and_off(self):
        said = lines()
        self.assertEqual([x.split('setup.py" ')[1] for x in said],
                         ["--packs", "--pack money", "--pack money --mode stop", "--pack money --mode warn", "--pack-off money"])
        for line, state in zip(said, (None, "on, warns", "on, stops", "on, warns", "off")):
            self.run_line(line)
            if state:
                self.assertEqual(self.money(), state, line)


if __name__ == "__main__":
    unittest.main()
