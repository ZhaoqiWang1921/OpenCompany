import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from opencompany.runtime import Company
import test_http
from test_runtime import TEST_KEY, plan

MISSION = "把 OpenCompany 做成大家愿意用的开源项目"


class MilestoneTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "test.db"
        self.contexts = []

    def company(self):
        def factory(key, conn):
            def call(tier, instructions, raw):
                item = json.loads(raw)
                self.contexts.append(item)
                self.assertIn("mission is present", instructions)
                if item["task_id"] == "plan":
                    return plan(), 400, 100
                return dict(artifact=item["goal"] + " / " + item["task"], verdict="pass"), 100, 50
            return call
        return Company(self.db, factory, background=False)

    def accept(self, c):
        for _ in range(60):
            if not c.tick():
                break
        item, = (i for i in c.state["inbox"] if i["status"] == "pending")
        self.assertEqual(item["kind"], "acceptance")
        c.decide(item["id"], True)

    def test_a_company_moves_through_milestones_toward_one_mission(self):
        c = self.company()
        c.start("写清楚安装步骤", TEST_KEY, "1", mission=MISSION)
        c.goals(backlog=["收获 100 个 stars", "收到第一个社区贡献"])
        c.tick()
        first = self.contexts[-1]
        self.assertEqual((first["mission"], first["goal"], first["earlier_milestones"]), (MISSION, "写清楚安装步骤", []))
        self.assertEqual(first["later_milestones"], ["收获 100 个 stars", "收到第一个社区贡献"])
        # The milestone in progress can change. Later tasks follow the new wording.
        c.goals(goal="写清楚安装步骤，并录一段演示")
        c.tick()
        self.assertEqual(self.contexts[-1]["goal"], "写清楚安装步骤，并录一段演示")
        self.assertIn("goal_updated", [e["kind"] for e in c.state["events"]])
        with self.assertRaises(ValueError):
            c.advance()  # Not before the current milestone ends.
        self.accept(c)
        self.assertEqual(c.state["run"]["status"], "completed")
        first_run, company = c.state["run"]["id"], c.state["run"]["company"]

        c.goals(backlog=["收获 100 个 stars，先写发布帖", "收到第一个社区贡献"])  # Still editable between milestones.
        c.advance()
        r = c.state["run"]
        self.assertEqual((r["goal"], r["mission"], r["company"], r["status"]),
                         ("收获 100 个 stars，先写发布帖", MISSION, company, "running"))
        self.assertNotEqual(r["id"], first_run)
        self.assertEqual(c.snapshot()["firm"]["backlog"], ["收到第一个社区贡献"])
        c.tick()
        second = self.contexts[-1]
        self.assertEqual(second["earlier_milestones"][0]["goal"], "写清楚安装步骤，并录一段演示")
        self.assertIn("全部资料", second["earlier_milestones"][0]["result"])
        self.assertEqual(second["later_milestones"], ["收到第一个社区贡献"])
        self.assertEqual([h["company"] for h in c.history()], [company, company])
        self.assertNotIn(TEST_KEY, json.dumps(c.snapshot()))

        # The company and its plans survive a restart. Keys do not.
        c = self.company()
        self.assertEqual(c.snapshot()["firm"], dict(mission=MISSION, backlog=["收到第一个社区贡献"]))
        self.assertEqual(c.state["run"]["status"], "needs_key")
        c.goals(mission=MISSION + "，并有人长期维护")
        c.control("resume", TEST_KEY)
        c.tick()
        self.assertTrue(self.contexts[-1]["mission"].endswith("并有人长期维护"))

    def test_single_goal_projects_still_work_and_can_grow_into_a_company(self):
        c = self.company()
        c.start("给读书会写一封邀请信", TEST_KEY, "1")
        self.assertEqual(c.state["run"]["mission"], "")
        self.accept(c)
        self.assertEqual(c.keys, {})
        with self.assertRaises(ValueError):
            c.advance()
        c.advance("再写一封活动后的感谢信", "0.5")
        r = c.state["run"]
        self.assertEqual((r["mission"], r["budget"], r["status"]), ("给读书会写一封邀请信", 500_000, "needs_key"))

    def test_rejects_bad_edits(self):
        c = self.company()
        with self.assertRaises(ValueError):
            c.goals(mission="x")
        c.start(mission=MISSION, key=TEST_KEY, budget="1")
        self.assertEqual(c.state["run"]["goal"], MISSION)  # No first milestone: work on the goal itself.
        for bad in (dict(mission=""), dict(backlog="收获 stars"), dict(backlog=["x"] * 21), dict(backlog=[""]),
                    dict(goal="密钥是 " + TEST_KEY), dict(backlog=["sk-" + "a" * 24])):
            with self.assertRaises(ValueError):
                c.goals(**bad)
        self.assertEqual(c.snapshot()["firm"], dict(mission=MISSION, backlog=[]))


class MilestoneRouteTest(test_http.RouteTest):
    locals().update({name: None for name in dir(test_http.RouteTest) if name.startswith("test_")})

    def test_goals_and_next_over_http(self):
        self.request("/api/company/goals", {"mission": "x"}, expected=409)
        self.request("/api/company/next", {"goal": "x"}, expected=409)
        self.request("/api/company/goals", {"unknown": 1}, expected=400)


if __name__ == "__main__":
    unittest.main()
