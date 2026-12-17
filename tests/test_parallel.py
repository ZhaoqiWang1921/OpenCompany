"""Exercise the actual dispatcher against controlled, overlapping model calls."""
import json
import threading
import unittest
from tempfile import TemporaryDirectory

from opencompany.runtime import Company
from test_runtime import GOAL, TEST_KEY, plan


class ParallelTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.release = {k: threading.Event() for k in ("copy", "visual")}
        self.started = {k: threading.Event() for k in self.release}
        self.overrun = False
        self.c = Company(tmp.name + "/db", lambda *_: self.provide)
        self.addCleanup(self.release_all)
        self.c.start(GOAL, TEST_KEY, "2", team_size=7)
        self.wait_for(lambda: self.pending("team"))
        self.assertEqual(len(self.c.snapshot()["ledger"]), 1)
        self.c.decide(self.pending("team")["id"], True)
        for started in self.started.values():
            self.assertTrue(started.wait(3), "both departments should start before either returns")

    def release_all(self):
        for event in self.release.values():
            event.set()

    def pending(self, kind):
        return next((i for i in self.c.state["inbox"]
                     if i["kind"] == kind and i["status"] == "pending"), None)

    def wait_for(self, condition):
        with self.c.cv:
            self.assertTrue(self.c.cv.wait_for(condition, 4), self.c.state["run"])

    def provide(self, tier, prompt, context):
        data = json.loads(context)
        key = data["task_id"]
        if key == "plan":
            return plan(), 30, 20
        result = dict(artifact=key, verdict="pass")
        if key in self.started:
            self.started[key].set()
            if not self.release[key].wait(8):
                raise TimeoutError
            if key == "visual" and self.overrun:
                return result, 30, tier.output + 1
            result["action"] = dict(kind="design" if key == "visual" else "direction",
                                    title=key, detail="tradeoffs", instruction="alternative")
        return result, 30, 20

    def test_decide_out_of_order_and_only_unblock_one_branch(self):
        c = self.c
        state = c.snapshot()
        self.assertEqual(state["run"]["status"], "running")
        self.assertEqual(state["run"]["held"], sum(e["reservation"] for e in state["ledger"]
                                                   if e["status"] == "reserved"))
        self.release["visual"].set()
        self.wait_for(lambda: self.pending("design"))
        self.release["copy"].set()
        self.wait_for(lambda: self.pending("direction"))
        self.assertEqual(c.find("review")["status"], "queued")
        c.decide(self.pending("direction")["id"], False)
        self.wait_for(lambda: c.find("review")["status"] == "done")
        self.assertEqual(c.find("deliver")["status"], "queued")
        c.decide(self.pending("design")["id"], True)
        self.wait_for(lambda: self.pending("acceptance"))
        c.decide(self.pending("acceptance")["id"], True)
        self.assertEqual(c.snapshot()["run"]["status"], "completed")
        self.assertEqual(c.snapshot()["run"]["held"], 0)

    def test_stop_waits_for_every_charge_before_new_project(self):
        c = self.c
        c.control("stop")
        self.release["visual"].set()
        self.wait_for(lambda: c.find("visual")["status"] == "cancelled")
        self.assertTrue(c.snapshot()["run"]["stopping"])
        with self.assertRaises(ValueError):
            c.start(GOAL, TEST_KEY, "2")
        self.release["copy"].set()
        self.wait_for(lambda: c.state["run"]["status"] == "stopped")
        state = c.snapshot()
        self.assertFalse(any(i["status"] == "pending" for i in state["inbox"]))
        self.assertEqual(state["run"]["held"], 0)
        self.assertEqual(state["run"]["spent"], sum(e["cost"] for e in state["ledger"]))

    def test_one_job_per_agent_and_bounded_dispatch(self):
        c = self.c
        with c.cv:
            c.add_task("same", "mk", "same", ["brief"])
            c.add_task("parallel", "pr", "parallel", ["brief"])
            c.add_task("queued", "qa", "queued", ["brief"])
            third = c.prepare()
            self.assertEqual(third[0]["agent"], "pr")
            self.assertIsNone(c.prepare())
            c.control("stop")
        c.execute(third)
        self.release_all()
        self.wait_for(lambda: c.state["run"]["status"] == "stopped")

    def test_wait_for_reservations_before_asking_for_money(self):
        c = self.c
        with c.cv:
            r = c.state["run"]
            r["budget"] = r["spent"] + r["held"]
            extra = c.add_task("follow up", "pr", "notes", ["brief"])
            self.assertIsNone(c.prepare())
            self.assertFalse(self.pending("budget"))
            self.assertEqual(extra["status"], "queued")
        self.release_all()
        self.wait_for(lambda: extra["status"] == "done")
        self.wait_for(lambda: c.state["run"]["held"] == 0)
        self.assertFalse(self.pending("budget"))
        c.control("stop")

    def test_overrun_blocks_new_calls_and_drains_other_owners(self):
        c = self.c
        self.overrun = True
        self.release["visual"].set()
        self.wait_for(lambda: c.state["run"].get("halted"))
        self.assertTrue(c.snapshot()["run"]["stopping"])
        self.assertGreater(c.snapshot()["run"]["held"], 0)
        self.release["copy"].set()
        self.wait_for(lambda: c.state["run"]["status"] == "failed")
        state = c.snapshot()
        self.assertTrue(state["run"]["halted"])
        self.assertEqual(state["run"]["held"], 0)
        self.assertEqual(len(state["ledger"]), 4)
        self.assertFalse(any(i["status"] == "pending" for i in state["inbox"]))
