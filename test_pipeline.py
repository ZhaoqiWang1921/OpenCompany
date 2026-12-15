import threading
import unittest

from pipeline import Job, Output, Role, run


class PipelineTest(unittest.TestCase):
    def test_100_roles_and_handoff(self):
        roles = {str(i): Role(f"Employee {i}", "mock", 15) for i in range(100)}
        jobs = [Job(i, i, "Draft") for i in roles] + [Job("merge", "0", "Merge", tuple(roles))]
        def provider(role, job, previous):
            return Output(str(len(previous)) if job.id == "merge" else job.id, 5)
        result = run(roles, list(reversed(jobs)), provider, token_budget=600, workers=16)
        self.assertEqual(result["jobs"]["merge"]["text"], "100")
        self.assertEqual(result["tokens_used_or_held"], 505)

    def test_budget_and_dependency(self):
        result = run({"a": Role("A", "mock", 50)}, [Job("a", "a", "x"), Job("b", "a", "y", ("a",))],
                     lambda *_: self.fail("No provider call"), token_budget=20)
        self.assertEqual([x["status"] for x in result["jobs"].values()], ["budget_blocked", "dependency_failed"])

    def test_cycle_calls_nothing(self):
        with self.assertRaisesRegex(ValueError, "Cycle"):
            run({"a": Role("A", "mock", 10)}, [Job("ok", "a", "x"), Job("cycle", "a", "x", ("cycle",))],
                lambda *_: self.fail("No provider call"), token_budget=100)

    def test_parallel_reservations(self):
        gates = threading.Barrier(2, timeout=5)
        roles = {c: Role(c, "mock", 50) for c in "abc"}
        result = run(roles, [Job(c, c, "x") for c in roles],
                     lambda *_: (gates.wait(), Output("ok", 50))[1], token_budget=100, workers=3)
        self.assertEqual(result["jobs"]["c"]["status"], "budget_blocked")
        self.assertEqual(result["tokens_used_or_held"], 100)


if __name__ == "__main__":
    unittest.main()
