import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from opencompany.runtime import Company
from test_runtime import GOAL, TEST_KEY, plan

POOL = [dict(platform="openai", model="gpt-5.4", key=TEST_KEY),
        dict(platform="openai", model="gpt-5.4-mini"),               # shares the OpenAI key above
        dict(platform="anthropic", model="claude-haiku-5-5", key="second-test-key")]


class ModelChoiceTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "test.db"
        self.calls = []
        self.picks = {"pr": "c1", "mk": "c2", "de": "c3", "qa": "c9", "op": None}

    def company(self):
        def factory(key, conn):
            def call(tier, instructions, raw):
                item = json.loads(raw)
                self.calls.append((item["task_id"], tier.model, key, item.get("models")))
                if item["task_id"] == "plan":
                    p = plan()
                    for a in p["agents"]:
                        if self.picks[a["id"]]:
                            a["model"] = self.picks[a["id"]]
                    return p, 400, 100
                return dict(artifact=item["task"], verdict="pass"), 100, 50
            return call
        return Company(self.db, factory, background=False)

    def test_the_planner_matches_models_to_the_work(self):
        c = self.company()
        c.start(GOAL, budget="5", connections=POOL, team_size=7)
        c.tick()
        _, model, key, offered = self.calls[0]
        self.assertEqual((model, key), ("gpt-5.4", TEST_KEY))  # The first row plans.
        self.assertEqual([(m["id"], m["name"], m["input_usd_per_million"], m["output_usd_per_million"]) for m in offered],
                         [("c1", "OpenAI gpt-5.4", 2.5, 15.0), ("c2", "OpenAI gpt-5.4-mini", 0.75, 4.5),
                          ("c3", "Anthropic claude-haiku-5-5", 0.1, 0.5)])
        team = {a["id"]: a for a in c.state["agents"]}
        self.assertEqual([team[k]["model"] for k in ("pr", "mk", "de")],
                         ["gpt-5.4", "gpt-5.4-mini", "claude-haiku-5-5"])
        self.assertTrue(all(team[k].get("pinned") for k in ("pr", "mk", "de")))
        # An unknown or missing pick is still placed on a connected model, and stays adjustable.
        self.assertIn(team["qa"]["provider"], ("c1", "c2", "c3"))
        self.assertFalse(team["qa"].get("pinned") or team["op"].get("pinned"))
        ask, = (i for i in c.state["inbox"] if i["status"] == "pending")
        self.assertEqual(ask["kind"], "team")
        self.assertIn("活动定位", ask["detail"])
        self.assertIn("gpt-5.4-mini", ask["detail"])
        c.decide(ask["id"], True)
        for _ in range(60):
            if not c.tick():
                break
        used = {task: (model, key) for task, model, key, _ in self.calls}
        self.assertEqual(used["brief"], ("gpt-5.4", TEST_KEY))
        self.assertEqual(used["copy"], ("gpt-5.4-mini", TEST_KEY))
        self.assertEqual(used["visual"], ("claude-haiku-5-5", "second-test-key"))
        self.assertEqual({a["id"]: a["model"] for a in c.state["agents"]}["pr"], "gpt-5.4")  # Finance left it.
        self.assertFalse(any(i.get("by") == "finance" and "pr" in i["detail"] for i in c.state["inbox"]))

    def test_one_model_needs_no_choice_and_a_blank_key_needs_a_sibling(self):
        c = self.company()
        c.start(GOAL, TEST_KEY, "1")
        c.tick()
        self.assertIsNone(self.calls[0][3])
        with self.assertRaises(ValueError):
            Company(Path(self.db).with_name("b.db"), background=False).start(
                GOAL, budget="1", connections=[dict(platform="openai", model="gpt-5.4"),
                                              dict(platform="anthropic", model="claude-haiku-5-5", key="second-test-key")])


if __name__ == "__main__":
    unittest.main()
