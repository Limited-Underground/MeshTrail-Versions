import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import check


class Checks(unittest.TestCase):
    def setUp(self):
        self.now = check.entries_at(None)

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

    def test_older_build(self):
        self.refused(self.change("app", lambda e: e.update(date="2020-01-01T00:00:00Z")), "older")

    def test_gateway_link(self):
        after = self.change("server", lambda e: e["links"].update(gateway_link={"speaks": 2, "oldest": 2}))
        self.refused(after, "Update gateway first")
        self.accepted(self.now, self.change("server", lambda e: e["links"].update(gateway_link={"speaks": 2, "oldest": 1})))
        self.refused(self.change("server", lambda e: e["links"].pop("gateway_link")), "does not say")

    def test_phone_link_app_first(self):
        board = lambda e: e["links"].update(phone={"speaks": 2, "oldest": 2})
        self.refused(self.change("firmware", board), "Update app first")
        self.refused(self.change("firmware", board), "Update pc-tool first")
        self.now["app"]["links"]["phone"] = {"speaks": 2, "oldest": 1}
        self.now["pc-tool"]["links"]["phone"] = {"speaks": 2, "oldest": 1}
        self.accepted(self.now, self.change("firmware", board))

    def test_radio_needs_the_other_side(self):
        newer = lambda e: e["links"]["radio"].update(pairing=5)
        self.refused(self.change("firmware", newer), "gateway must confirm")
        step = copy.deepcopy(self.now)
        step["gateway"]["confirms"] = {"radio.pairing": [5]}
        self.accepted(self.now, step)
        self.now = step
        fresh = self.change("firmware", newer)
        self.accepted(step, fresh)
        self.now = fresh
        fresh["firmware"]["confirms"] = {"radio.pairing": [5]}
        self.accepted(fresh, self.change("gateway", newer))

    def test_feature_in_use(self):
        self.refused(self.change("firmware", lambda e: e["features"].pop("5")), "app uses it")
        self.refused(self.change("firmware", lambda e: e["features"].update({"5": "other"})), "app uses it")
        self.now["app"]["features"].pop("5")
        self.accepted(self.now, self.change("firmware", lambda e: e["features"].pop("5")))


if __name__ == "__main__":
    unittest.main()
