"""Offline tests for the public endpoint. Run in the source tree."""
import os
import tempfile
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path
from unittest.mock import patch

import flow_reports
from api import report


class RelayTest(unittest.TestCase):
    event = dict(id="a" * 32, platform="darwin", python="3.12", version="0.13.0", time=1798568183,
                 code="occluded", kind="image", status="failed", stage="confirm", hidden=True)

    def test_strict_input(self):
        for invalid in [[], [self.event] * 26, [self.event, dict(self.event, stage="accept")],
                        [dict(self.event, prompt="private")], [dict(self.event, version="@someone")],
                        [dict(self.event, python="SECRET")], [dict(self.event, seconds=True)],
                        [dict(self.event, id="../private")], [dict(self.event, hidden="true")]]:
            with self.assertRaises(ValueError):
                report.parse(invalid)

    def test_receipt_and_duplicate(self):
        batch = report.parse([self.event])
        with patch.object(report, "github", side_effect=[[], {"number": 42}]) as github:
            self.assertEqual(report.publish(*batch), (201, {"issue": 42}))
            issue = github.call_args.args[1]
        self.assertNotIn(self.event["id"], issue["body"])
        self.assertIn("occluded", issue["title"])
        issue.update(number=42, comments=0, created_at=report.utc_ago(1), user={"login": "ArielleTolome"})
        with patch.object(report, "github", side_effect=[[issue], []]) as github:
            self.assertEqual(report.publish(*batch), (200, {"issue": 42}))
            self.assertEqual(github.call_count, 2)
        repeat = report.parse([dict(self.event, id="b" * 32)])
        with patch.object(report, "github", side_effect=[[issue], []]):
            self.assertEqual(report.publish(*repeat)[0], 429)
        issue["created_at"] = report.utc_ago(360)
        with patch.object(report, "github", side_effect=[[issue], [], {}]) as github:
            self.assertEqual(report.publish(*repeat)[0], 200)
            self.assertEqual(github.call_args.args[0], "/42/comments")

    def test_account_free_http_delivery(self):
        server = HTTPServer(("127.0.0.1", 0), report.handler)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}/api/report"
        with tempfile.TemporaryDirectory() as folder, patch.multiple(
            flow_reports, ROOT=Path(folder), RELAY=url, LAST={}, NEXT_SEND={}
        ), patch.dict(os.environ, {"UV_OFFLINE": "0", "FLOW_ISSUES_TOKEN": "test-only"}), \
                patch.object(report, "github", side_effect=[[], {"number": 17}]) as github, \
                patch.object(flow_reports, "github", side_effect=AssertionError("local GitHub call")):
            flow_reports.configure("on")
            flow_reports.record("occluded", {"spec": {"kind": "image", "prompt": "SECRET"},
                                           "stage": "confirm", "status": "failed"}, "0.13.0")
            flow_reports.deliver()
            self.assertEqual(flow_reports.status()["pending"], 0)
            self.assertTrue(flow_reports.status()["last_issue"].endswith("/17"))
            self.assertNotIn("SECRET", github.call_args.args[1]["body"])

    def test_throttle(self):
        with patch("time.monotonic", return_value=60), patch.dict(report.COUNTS, clear=True):
            for _ in range(10):
                self.assertFalse(report.limited("one"))
            self.assertTrue(report.limited("one"))
            self.assertFalse(report.limited("two"))
