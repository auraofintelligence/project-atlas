import copy
import hashlib
import json
import unittest
from pathlib import Path

import runner

PLAN = json.loads((Path(__file__).parent / "plan.json").read_text(encoding="utf-8"))
for row in PLAN["repositories"]:
    row["expectedDescriptionHash"] = hashlib.sha256(b"Previous description").hexdigest()
    row["expectedHomepageHash"] = hashlib.sha256(b"https://previous.example/").hexdigest()


class FakeGitHub:
    def __init__(self):
        self.states = {r["name"]: {"id": r["repositoryId"], "full_name": runner.OWNER + "/" + r["name"], "private": False, "visibility": "public", "archived": False, "disabled": False, "description": "Previous description", "homepage": "https://previous.example/", "topics": list(r["existingTopics"])} for r in PLAN["repositories"]}
        self.writes = []
        self.reads = {}
        self.concurrent_topic = False

    def request(self, method, endpoint, body=None, etag=None):
        parts = endpoint.split("/")
        name = parts[3]
        current = self.states[name]
        if method == "GET":
            if endpoint.endswith("/topics"):
                return {"names": list(current["topics"])}, '"topic-version"'
            self.reads[name] = self.reads.get(name, 0) + 1
            if self.concurrent_topic and name == "Sandy-Sports-Club" and self.reads[name] == 2:
                current["topics"].append("owner-added-topic")
            return copy.deepcopy(current), None
        self.writes.append((method, endpoint, copy.deepcopy(body)))
        if method == "PATCH":
            assert set(body) <= {"description", "homepage"}
            current.update(body)
        elif method == "PUT":
            assert endpoint.endswith("/topics") and set(body) == {"names"}
            assert set(current["topics"]) <= set(body["names"])
            assert len(body["names"]) <= 20
            assert etag == '"topic-version"'
            current["topics"] = list(body["names"])
        else:
            raise AssertionError("Unexpected write method")
        return copy.deepcopy(current), None


class AboutTests(unittest.TestCase):
    def test_preview_has_no_writes(self):
        api = FakeGitHub()
        reports = runner.process(PLAN, api)
        self.assertEqual(len(reports), 22)
        self.assertEqual(api.writes, [])
        sandy = next(r for r in reports if r["repository"] == "Sandy-Sports-Club")
        self.assertTrue({"minjerribah", "north-stradbroke-island", "straddie"} <= set(sandy["addTopics"]))

    def test_apply_preserves_fresh_owner_topics(self):
        api = FakeGitHub()
        api.concurrent_topic = True
        runner.process(PLAN, api, apply=True)
        self.assertTrue({"owner-added-topic", "minjerribah", "north-stradbroke-island", "straddie"} <= set(api.states["Sandy-Sports-Club"]["topics"]))
        for row in PLAN["repositories"]:
            self.assertTrue(set(row["existingTopics"]) <= set(api.states[row["name"]]["topics"]))
        self.assertTrue(all(method in ("PATCH", "PUT") for method, _, _ in api.writes))

    def test_topic_limit_defers_new_topics_without_deletion(self):
        api = FakeGitHub()
        reports = runner.process(PLAN, api, apply=True)
        name = "redlands-mayoral-campaign"
        self.assertEqual(len(api.states[name]["topics"]), 20)
        report = next(r for r in reports if r["repository"] == name)
        self.assertEqual(len(report["deferredTopics"]), 5)
        self.assertIn("minjerribah", api.states[name]["topics"])
        self.assertIn("mayoral-campaign", api.states[name]["topics"])

    def test_ineligible_repository_stops_all_writes(self):
        for field, value in (("private", True), ("archived", True), ("disabled", True), ("visibility", "private")):
            with self.subTest(field=field):
                api = FakeGitHub()
                api.states["project-atlas"][field] = value
                with self.assertRaises(runner.Stop):
                    runner.process(PLAN, api, apply=True)
                self.assertEqual(api.writes, [])

    def test_concurrent_description_or_link_stops_all_writes(self):
        for field in ("description", "homepage"):
            with self.subTest(field=field):
                api = FakeGitHub()
                api.states["project-atlas"][field] = "Owner has newer work"
                with self.assertRaises(runner.Stop):
                    runner.process(PLAN, api, apply=True)
                self.assertEqual(api.writes, [])

    def test_repository_identity_change_stops_all_writes(self):
        api = FakeGitHub()
        api.states["project-atlas"]["id"] = 123
        with self.assertRaises(runner.Stop):
            runner.process(PLAN, api, apply=True)
        self.assertEqual(api.writes, [])

    def test_unreviewed_plan_or_extra_setting_is_rejected(self):
        for mutate in ("owner", "target", "visibility"):
            with self.subTest(mutate=mutate):
                plan = copy.deepcopy(PLAN)
                if mutate == "owner":
                    plan["owner"] = "other-owner"
                elif mutate == "target":
                    plan["repositories"][0]["name"] = "unreviewed-repository"
                else:
                    plan["repositories"][0]["visibility"] = "private"
                api = FakeGitHub()
                with self.assertRaises(runner.Stop):
                    runner.process(plan, api, apply=True)
                self.assertEqual(api.writes, [])

    def test_transport_rejects_other_methods_and_settings(self):
        api = runner.GitHub("")
        for method, endpoint, body in (("DELETE", "/repos/auraofintelligence/project-atlas", None), ("PATCH", "/repos/auraofintelligence/project-atlas", {"private": True}), ("PUT", "/repos/auraofintelligence/project-atlas", {"names": []})):
            with self.subTest(method=method):
                with self.assertRaises(runner.Stop):
                    api.request(method, endpoint, body)


if __name__ == "__main__":
    unittest.main()
