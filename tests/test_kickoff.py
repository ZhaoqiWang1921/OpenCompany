"""Use the actual scheduler with deterministic, isolated model endpoints."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from opencompany.runtime import Company
from opencompany.workflow import parse_plan
from test_runtime import GOAL, plan

ACCOUNTS = [
    {"platform": "openai", "model": "gpt-5.4", "key": "first-fake-key"},
    {"platform": "anthropic", "model": "claude-haiku-5-5", "key": "second-fake-key"},
    {"platform": "openai", "model": "gpt-5.4-mini", "key": "third-fake-key"},
]


class Kickoff(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "test.db"
        self.calls = []
        self.c = Company(self.db, self.factory, background=False)

    def factory(self, key, conn):
        def call(tier, prompt, raw):
            d = json.loads(raw)
            self.calls.append((key, tier.model, d))
            if d["task_id"] == "plan":
                return plan(), 100, 60
            result = dict(artifact="成果", memory="完成一次交接")
            if d["review"]:
                result["verdict"] = "pass"
            if d["task_id"] == "brief":
                result["action"] = dict(kind="consult", agent="de", title="版式", detail="留多宽的页边？")
            if d.get("consultation"):
                result["artifact"] = "两厘米" if d["consultation"] == "reply" else "已调整页边"
                result["action"] = dict(kind="consult", agent="mk", title="重复", detail="不要继续")
            return result, 100, 60
        return call

    def pending(self):
        for _ in range(50):
            if not self.c.tick():
                break
        item, = [i for i in self.c.state["inbox"] if i["status"] == "pending"]
        return item

    def test_multiple_keys_plan_gate_replan_and_consult(self):
        c = self.c
        c.start(GOAL, budget="2", connections=ACCOUNTS, team_size=7)
        item = self.pending()
        self.assertEqual(item["kind"], "team")
        self.assertEqual(len(c.state["agents"]), 7)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][:2], ("first-fake-key", "gpt-5.4"))
        self.assertEqual(self.calls[0][2]["worker_count"], 5)
        self.assertEqual(c.state["run"]["spent"], 1150)
        with self.assertRaises(ValueError):
            c.staff("remove", "pr")
        with self.assertRaises(ValueError):
            c.decide(item["id"], False)
        c.decide(item["id"], False, "安排编辑负责统稿")
        item = self.pending()
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.calls[1][2]["feedback"], "安排编辑负责统稿")
        self.assertEqual(len(c.state["agents"]), 7)
        c.decide(item["id"], True)
        self.assertEqual(self.pending()["kind"], "acceptance")
        self.assertEqual(self.calls[2][:2], ("second-fake-key", "claude-haiku-5-5"))
        self.assertEqual({(k,m) for k,m,_ in self.calls}, {(r["key"],r["model"]) for r in ACCOUNTS})
        self.assertEqual([d["consultation"] for _,_,d in self.calls if d.get("consultation")],
                         ["reply","apply"])
        self.assertIn("已调整页边", str(next(d for _,_,d in self.calls if d["task_id"]=="copy")["dependencies"]))
        self.assertEqual([e["kind"] for e in c.state["events"] if e["kind"] in ("question","reply","apply")],
                         ["question","reply","apply"])
        for row in ACCOUNTS:
            key = row["key"]
            self.assertNotIn(key, json.dumps(c.snapshot()))
            self.assertNotIn(key, str([d for _,_,d in self.calls]))
            self.assertNotIn(key.encode(), self.db.read_bytes())

    def test_invalid_batch_does_not_start_or_persist(self):
        for batch in ([], ACCOUNTS*3, [ACCOUNTS[0], {"platform":"openai","key":"bad"}],
                      [dict(ACCOUNTS[1], model="gpt-5.4")], [{"platform":"openai","id":"c1"}]):
            with self.assertRaises(ValueError):
                self.c.start(GOAL, budget="1", connections=batch)
        with self.assertRaises(ValueError):
            self.c.start(GOAL+ACCOUNTS[-1]["key"], budget="1", connections=ACCOUNTS)
        self.assertIsNone(self.c.snapshot()["run"])
        self.assertFalse(self.c.keys)
        self.assertFalse(self.calls)
        self.assertFalse(self.c.history())

    def test_restart_cannot_bypass_review(self):
        self.c.start(GOAL,budget="1", connections=ACCOUNTS, team_size=7)
        item = self.pending()
        self.c = Company(self.db,self.factory,background=False)
        with self.assertRaises(ValueError):
            self.c.control("resume",key=ACCOUNTS[0]["key"])
        self.c.control("resume",keys={f"c{n}":row["key"] for n,row in enumerate(ACCOUNTS,1)})
        self.assertEqual(self.pending()["id"],item["id"])
        self.assertEqual(len(self.calls),1)

    def test_exact_size(self):
        for size in (True, 3, 10, "7", 5.5):
            with self.assertRaises(ValueError):
                self.c.start(GOAL,budget="1",connections=ACCOUNTS,team_size=size)
        with self.assertRaises(ValueError):
            parse_plan(plan(),worker_count=4)
        self.c.start(GOAL,budget="1",connections=ACCOUNTS,team_size=6)
        self.c.tick()
        self.assertFalse(self.c.tick())
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.c.state["run"]["status"],"failed")
