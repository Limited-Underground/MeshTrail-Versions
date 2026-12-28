import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import check

V42, V43, G3 = "firmware-heltec-v4.2", "firmware-heltec-v4.3", "gateway-thinknode-g3"


class Checks(unittest.TestCase):
    def setUp(self):
        self.now = check.entries_at(None)
        for entry in self.now.values():  # the tests do not depend on the real numbers
            entry.update(version="1.0.0", status="dev")

    def change(self, project, edit):
        after = copy.deepcopy(self.now)
        after[project]["build"] = "0" * 40
        edit(after[project])
        return after

    def refused(self, after, words):
        problems = check.compare(self.now, after)
        self.assertTrue(any(words in p for p in problems), problems)

    def accepted(self, before, after):
        self.assertEqual(check.compare(before, after), [])

    def test_a_new_build(self):
        self.accepted(self.now, self.change("server", lambda e: None))

    def test_two_projects_at_once(self):
        after = self.change("server", lambda e: None)
        after["app"]["build"] = "1" * 40
        self.refused(after, "only one project")

    def test_removed_entry(self):
        after = copy.deepcopy(self.now)
        del after["loader"]
        self.refused(after, "removed")

    def test_version(self):
        self.accepted(self.now, self.change("server", lambda e: e.update(version="1.0.0")))
        self.accepted(self.now, self.change("app", lambda e: e.update(version="1.0.1")))
        self.refused(self.change("app", lambda e: e.update(version="0.9.0")), "goes back")
        self.refused(self.change("app", lambda e: e.update(version=None)), "goes back")
        self.refused(self.change("app", lambda e: e.update(version="1.0")), "not like 1.0.0")

    def test_major_and_spare_fields(self):
        drops = lambda v: lambda e: (e.update(version=v), e["links"]["phone"].update(speaks=1, oldest=1))
        self.now["app"]["links"]["phone"] = {"speaks": 1, "oldest": 0}
        self.refused(self.change("app", drops("1.1.0")), "major number must go up")
        self.accepted(self.now, self.change("app", drops("2.0.0")))
        self.accepted(self.now, self.change("app", lambda e: e.update(extra_1="anything")))

    def test_status(self):
        self.accepted(self.now, self.change("app", lambda e: e.update(status="test")))
        self.accepted(self.now, self.change("app", lambda e: e.update(status="release")))
        self.refused(self.change("app", lambda e: e.update(status="prod")), "status must be one of")
        self.refused(self.change("app", lambda e: e.pop("status")), "status must be one of")
        self.refused(self.change("app", lambda e: e.update(version=None, status="release")), "needs a version number")

    def test_new_format_changes_all_but_no_facts(self):
        before = copy.deepcopy(self.now)
        for entry in before.values():
            entry["format"] = check.FORMAT - 1
        self.accepted(before, self.now)
        self.now, after = before, copy.deepcopy(self.now)
        after["app"]["version"] = "1.0.1"
        self.refused(after, "only one project")

    def test_older_build(self):
        self.refused(self.change("app", lambda e: e.update(date="2020-01-01T00:00:00Z")), "older")

    def test_gateway_link(self):
        after = self.change("server", lambda e: e["links"].update(gateway_link={"speaks": 2, "oldest": 2}))
        self.refused(after, "Update gateway-thinknode-g3 first")
        self.accepted(self.now, self.change("server", lambda e: (e.update(version="2.0.0"), e["links"].update(gateway_link={"speaks": 2, "oldest": 1}))))
        self.refused(self.change("server", lambda e: e["links"].pop("gateway_link")), "does not say")

    def test_phone_link_app_first(self):
        board = lambda e: (e.update(version="2.0.0"), e["links"].update(phone={"speaks": 2, "oldest": 2}))
        self.refused(self.change(V42, board), "Update app first")
        self.refused(self.change(V42, board), "Update pc-tool first")
        self.now["app"]["links"]["phone"] = {"speaks": 2, "oldest": 1}
        self.now["pc-tool"]["links"]["phone"] = {"speaks": 2, "oldest": 1}
        self.refused(self.change(V42, board), "Update windows-app first")
        self.now["windows-app"]["links"]["phone"] = {"speaks": 2, "oldest": 1}
        self.accepted(self.now, self.change(V42, board))

    def test_radio_needs_the_other_boards(self):
        newer = lambda e: e["links"]["radio"].update(pairing=5)
        self.refused(self.change(V42, newer), "gateway-thinknode-g3 must confirm")
        self.refused(self.change(V42, newer), "firmware-heltec-v4.3 must confirm")
        step = copy.deepcopy(self.now)
        for key in step:
            if key.startswith("gateway-"):
                step[key]["confirms"] = {"radio.pairing": [5]}
        self.accepted(self.now, step)
        self.now = step
        self.refused(self.change(V42, newer), "firmware-heltec-v4.3 must confirm")
        both = self.change(V42, newer)
        newer(both[V43])
        self.accepted(step, both)

    def test_one_board_on_its_own(self):
        self.accepted(self.now, self.change(V43, lambda e: e.update(version="1.0.0")))
        after = self.change(V42, lambda e: None)
        after[G3]["build"] = "1" * 40
        self.refused(after, "only one project")
        after = self.change(V42, lambda e: e.update(board="heltec-v4.3"))
        self.refused(after, "wrong file name")

    def test_feature_in_use(self):
        self.refused(self.change(V42, lambda e: e["features"].pop("5")), "app uses it")
        self.refused(self.change(V42, lambda e: e["features"].update({"5": "other"})), "app uses it")
        self.now["app"]["features"].pop("5")
        self.accepted(self.now, self.change(V42, lambda e: e["features"].pop("5")))


if __name__ == "__main__":
    unittest.main()
