"""A helper's start as other tools send it: each one must reach the checks as a helper's start."""
import os, sys, unittest

S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, S)
from adapters import antigravity, hermes


class HelperStarts(unittest.TestCase):
    def test_a_single_goal_given_to_hermes(self):
        got = hermes.calls("pre", {"toolName": "delegate_task", "params": {"goal": "Read the notes", "context": "c"},
                                   "cwd": "."}, ".")
        self.assertEqual([(c[0], c[1]["prompt"].split("\n")[0]) for c in got], [("Task", "Read the notes")])

    def test_a_look_at_the_helpers_starts_none(self):
        self.assertEqual(hermes.calls("pre", {"toolName": "delegate_task", "params": {"action": "list"}, "cwd": "."}, "."), [])

    def test_each_entry_of_antigravity_starts_one(self):
        d = {"toolCall": {"name": "invoke_subagent", "args": {"Subagents": [
            {"Prompt": "one", "TypeName": "research", "Role": "r"}, {"Prompt": "two", "TypeName": "x", "Role": "s"}]}}}
        got = antigravity.calls("pre", d, ".")
        self.assertEqual([(c[0], c[1]["prompt"]) for c in got], [("Task", "one"), ("Task", "two")])


if __name__ == "__main__":
    unittest.main()
