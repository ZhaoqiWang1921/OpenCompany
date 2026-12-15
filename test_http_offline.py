"""Exercise the actual HTTP handler in memory, including hosts with no TCP listener."""
import json
import unittest
from http.client import HTTPResponse
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from company_runtime import Company
from server import HOST, Handler


class RouteTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.provider = Mock(side_effect=AssertionError("Unexpected provider"))
        self.company = Company(Path(directory.name) / "test.db", self.provider, background=False)
        self.addCleanup(self.provider.assert_not_called)

    def request(self, path, data=None, origin="http://" + HOST, expected=200):
        payload = b"" if data is None else json.dumps(data).encode()
        method = "GET" if data is None else "POST"
        headers = (f"{method} {path} HTTP/1.1\r\nHost: {HOST}\r\nOrigin: {origin}\r\n"
                   f"Content-Type: application/json\r\nContent-Length: {len(payload)}\r\n\r\n")
        sent = BytesIO()
        wire = SimpleNamespace(makefile=lambda *_: BytesIO(headers.encode()+payload), sendall=sent.write)
        with patch.object(Handler, "log_message"):
            Handler(wire, ("127.0.0.1", 1234), SimpleNamespace(company=self.company))
        response = HTTPResponse(SimpleNamespace(makefile=lambda *_: BytesIO(sent.getvalue())))
        response.begin()
        self.assertEqual(response.status, expected)
        body = response.read()
        return json.loads(body) if path.startswith("/api/") else body

    def test_sample_from_home_to_history(self):
        self.assertIn(b"/live.js", self.request("/"))
        self.assertIn(b"OFFLINE DEMO", self.request("/demo"))
        self.request("/api/company/sample", {}, origin="https://untrusted.example", expected=403)
        self.request("/api/company/sample", {"key": "unneeded"}, expected=400)
        self.request("/api/company/sample", {})
        for kind, approve in (("direction", False), ("hire", True), ("acceptance", True)):
            while self.company.tick():
                pass
            state = self.request("/api/company")
            self.assertEqual(state["run"]["status"], "waiting")
            item = state["inbox"][-1]
            self.assertEqual(item["kind"], kind)
            decision = {"id": item["id"], "approve": approve, "comment": "OK"}
            self.request("/api/company/decision", decision)
            self.request("/api/company/decision", decision, expected=409)
        record, = self.request("/api/history")
        self.assertEqual(record["status"], "completed")
        archive = self.request("/api/history/" + record["id"])
        self.assertEqual(archive["run"]["spent"], 0)
        result, = (a for a in archive["artifacts"] if a["task"] == archive["run"]["accepted"])
        self.assertIn("One brief.", result["text"])
        self.assertIn("备选标题", result["text"])
        self.request("/api/history/missing", expected=404)
