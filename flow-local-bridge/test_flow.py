"""Offline checks. No browser, real queue or credits required."""
import base64
import json
import os
import tempfile
import threading
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

import flow_ext as flow


class QueueFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        reports = patch.object(flow.reports, "ROOT", self.root / "issues")
        reports.start()
        self.addCleanup(reports.stop)
        server = flow.ThreadingHTTPServer(("127.0.0.1", 0), flow.Handler)
        self.addCleanup(server.server_close)
        state = dict(flow.STATE, tabs={"video": {}, "music": {}}, log=[], declines=[], paused=None)
        settings = patch.multiple(flow, PORT=server.server_port, QUEUE_FILE=self.root / "jobs.json",
                                  LOG_FILE=self.root / "log", LAST_URLS=self.root / "urls", STATE=state,
                                  ORDER=[], JOBS={}, WATCH=flow.WATCH.copy(), ensure_queue_running=lambda: False)
        settings.start()
        self.addCleanup(settings.stop)
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        self.addCleanup(server.shutdown)
        self.image = {"out": str(self.root / "test.png"), "kind": "image", "prompt": "glass pear"}
        self.tab("1", "test")

    def tab(self, tab, project):
        flow.api("POST", "/ext/state?tab=" + tab, {"grid": True, "ready": True, "project": project})


class ReportingTest(QueueFixture):
    def setUp(self):
        super().setUp()
        for replacement in (patch.dict(os.environ, {"UV_OFFLINE": "0"}),
                            patch.multiple(flow.reports, LAST={}, NEXT_SEND={})):
            replacement.start()
            self.addCleanup(replacement.stop)

    def test_relay_without_github(self):
        reports = flow.reports
        with patch.object(reports, "github") as github, patch.object(reports, "relay") as post:
            self.assertTrue(reports.configure("on")["relay"])
            reports.record("queue")
            post.side_effect = TimeoutError()
            with self.assertRaises(TimeoutError):
                reports.deliver()
            batch = post.call_args.args[0]
            self.assertEqual(len(batch[0]["id"]), 32)
            self.assertEqual(reports.status()["pending"], 1)
            post.side_effect = None
            post.return_value = 22
            reports.deliver()
            self.assertEqual(post.call_args.args[0], batch)
            self.assertTrue(reports.status()["last_issue"].endswith("/22"))
            self.assertEqual(reports.status()["pending"], 0)
            github.assert_not_called()

    def test_truncated_response_keeps_worker_and_report(self):
        reports = flow.reports
        reports.configure("on")
        reports.record("queue")
        with patch.object(reports, "relay", side_effect=reports.http.client.IncompleteRead(b"")), \
                patch.object(reports.time, "sleep", side_effect=InterruptedError) as sleep:
            with self.assertRaises(InterruptedError):
                reports.watch()
            sleep.assert_called_once_with(300)
        self.assertEqual(reports.status()["pending"], 1)

    def test_public_report_and_repeat_comment(self):
        reports = flow.reports
        with patch.object(reports, "github", return_value=[]) as github:
            reports.record("queue")
            self.assertFalse(reports.status()["pending"])
            reports.configure("on")
            (reports.ROOT / "relay").unlink()  # Existing v0.12.1 installation.
            self.tab("1", "private-project")
            jid, = flow.enqueue([self.image])
            flow.api("GET", "/ext/poll?tab=1")
            flow.api("POST", f"/ext/result/{jid}?tab=1", {
                "status": "failed", "stage": "confirm", "reason": "occluded",
                "detail": "SECRET https://private.invalid @someone", "cleared": True})
            self.assertEqual(reports.status()["pending"], 1)
            github.side_effect = [[], {"number": 7}]
            reports.deliver()
            endpoint, issue = github.call_args.args
            self.assertEqual(endpoint, reports.ISSUES)
            self.assertIn("image / confirm / occluded", issue["title"])
            self.assertIn("Draft cleared", issue["body"])
            for private in ("SECRET", "private", "@someone", jid, "glass pear", self.image["out"]):
                self.assertNotIn(private, json.dumps(issue))
            self.assertIn("/issues/7", flow.diagnostics()["github_reports"]["last_issue"])
            for _ in range(2):
                reports.record("occluded", flow.JOBS[jid])
            reports.deliver()
            self.assertEqual(reports.status()["pending"], 2)
            reports.NEXT_SEND.clear()
            github.side_effect = [[dict(issue, number=7)], [], {"id": 123}]
            reports.deliver()
            endpoint, comment = github.call_args.args
            self.assertEqual(endpoint, reports.ISSUES + "/7/comments")
            self.assertEqual(comment["body"].count("<!-- flow-bridge:"), 2)
            self.assertFalse(reports.status()["pending"])

    def test_timeout_after_post_and_restart(self):
        reports = flow.reports
        with patch.object(reports, "github", return_value=[]) as github:
            reports.configure("on")
            (reports.ROOT / "relay").unlink()  # Existing v0.12.1 installation.
            reports.record("queue")
            github.side_effect = [[], TimeoutError()]
            with self.assertRaises(TimeoutError):
                reports.deliver()
            issue = github.call_args.args[1]
            self.assertEqual(reports.status()["pending"], 1)
            github.reset_mock()
            github.side_effect = [[dict(issue, number=8)], []]
            reports.deliver()
            self.assertEqual(github.call_count, 2)
            self.assertEqual(reports.status()["pending"], 0)
            self.assertTrue(reports.status()["last_issue"].endswith("/8"))

    def test_offline_cancel_disabled_and_corrupt_file(self):
        reports = flow.reports
        with patch.object(reports, "github", return_value=[]) as github:
            reports.configure("on")
            (reports.ROOT / "relay").unlink()  # Existing v0.12.1 installation.
            flow.enqueue([self.image])
            flow.api("POST", "/api/cancel", {"outs": [self.image["out"]]})
            self.assertFalse(reports.status()["pending"])
            reports.record("update")
            github.reset_mock()
            with patch.dict(os.environ, {"UV_OFFLINE": "1"}):
                reports.deliver()
            path, = reports.ROOT.glob("*.json")
            event = json.loads(path.read_bytes())
            path.write_text(json.dumps(dict(event, code="@someone SECRET")))
            reports.deliver()
            github.assert_not_called()
            path.write_text(json.dumps(event))
            reports.configure("off")
            reports.record("queue")
            reports.deliver()
            github.assert_not_called()
            self.assertEqual(reports.status()["pending"], 1)


class BridgeTest(QueueFixture):
    def test_background_project(self):
        def start(mode):
            return flow.api("POST", "/api/project", {"mode": mode})

        self.assertFalse(start("status")["enabled"])
        self.assertTrue(start("on")["enabled"])
        start("start")
        self.assertFalse(flow.api("POST", "/ext/open", {}))  # Already open.
        flow.STATE["tabs"]["video"].clear()
        start("start")
        self.assertEqual(flow.api("POST", "/ext/open", {}), {"project": "test"})
        start("start")
        self.assertFalse(flow.api("POST", "/ext/open", {}))
        flow.api("POST", "/ext/state?tab=1", {"grid": True, "project": "test", "issue": "all_media"})
        self.assertEqual(flow.api("GET", "/ext/poll?tab=1")["cmd"], "all-media")
        self.assertIsNone(flow.api("GET", "/ext/poll?tab=1")["cmd"])
        self.tab("1", "other")
        self.assertIn("different", flow.setup_issue(flow.api("GET", "/api/health")))
        with self.assertRaisesRegex(ValueError, "saved Flow project"):
            flow.enqueue([self.image])
        self.assertFalse(start("off")["enabled"])
        self.assertIsNone(flow.setup_issue(flow.api("GET", "/api/health")))
        self.assertFalse(flow.ORDER)

    def test_project_validation_and_pause(self):
        for url in ["https://evil.example/project/p", "https://flow.google.com/project/../anything", "file:///tmp/test"]:
            with self.assertRaises(ValueError):
                flow.project_start(url)
        flow.STATE["tabs"]["video"].clear()
        flow.project_start("https://flow.google.com/project/project-1?private=omit")
        flow.project_start("start")
        self.assertNotIn("private", flow.LAST_URLS.read_text())
        flow.STATE["paused"] = "review"
        self.assertFalse(flow.api("POST", "/ext/open", {}))
        flow.STATE["paused"] = None
        flow.WATCH["launch"]["until"] = 0
        self.assertFalse(flow.api("POST", "/ext/open", {}))

    def test_mixed_concurrency_and_refill(self):
        def poll():
            self.tab("1", "test")
            return flow.api("GET", "/ext/poll?tab=1")

        def submit(jid):
            job = poll()["job"]
            self.assertEqual(job["id"], jid)
            self.assertTrue(job["paced"])
            self.assertIsNone(poll()["job"])  # One composer even with free render slots.
            flow.api("POST", f"/ext/submitted/{jid}?tab=1", {})

        videos = [dict(prompt=f"clip {i}", out=str(self.root / f"{i}.mp4"), seconds=3) for i in range(6)]
        images = [dict(self.image, prompt=f"still {i}", out=str(self.root / f"{i}.png")) for i in range(4)]
        ids = flow.enqueue(videos + images)
        with patch.object(flow, "time", wraps=flow.time) as clock:
            clock.time.return_value = 1800000000
            for jid in ids[:5]:
                submit(jid)
                clock.time.return_value += 5
                self.assertIsNone(poll()["job"])
                clock.time.return_value += 5
            for jid in ids[6:9]:
                submit(jid)  # A saturated video queue does not block images.
                clock.time.return_value += 6
            full = poll()
            self.assertIsNone(full["job"])
            self.assertEqual(len(full["want"]), 8)
            self.assertEqual(flow.diagnostics()["concurrency"]["active"], {"image": 3, "video": 5})
            flow.settle(flow.JOBS[ids[2]], "ok", "done")
            submit(ids[5])
            self.assertIsNone(poll()["job"])
            self.assertEqual(flow.JOBS[ids[9]]["status"], "queued")

    def test_image_capacity_recovery_pause_and_handoff(self):
        images = [dict(self.image, prompt=f"view {i}", out=str(self.root / f"{i}.png")) for i in range(10)]
        images[0]["recover"] = True
        ids = flow.enqueue(images)
        with patch.object(flow, "time", wraps=flow.time) as clock:
            clock.time.return_value = 1800000000
            for jid in ids[1:9]:
                self.tab("1", "test")
                self.assertEqual(flow.api("GET", "/ext/poll?tab=1")["job"]["id"], jid)
                flow.api("POST", f"/ext/submitted/{jid}?tab=1", {})
                clock.time.return_value += 6
            self.assertIsNone(flow.api("GET", "/ext/poll?tab=1")["job"])
            self.assertEqual(flow.concurrency()["active"]["image"], 8)
            flow.settle(flow.JOBS[ids[7]], "ok", "done")
            flow.STATE["tabs"]["video"].clear()
            self.tab("2", "test")
            clock.time.return_value -= 1
            self.assertIsNone(flow.api("GET", "/ext/poll?tab=2")["job"])
            clock.time.return_value += 1
            flow.api("POST", "/ext/state?tab=2", {"grid": True, "project": "test", "interruption": "rate limit"})
            self.tab("2", "test")
            self.assertIsNone(flow.api("GET", "/ext/poll?tab=2")["job"])
            flow.api("POST", "/api/resume", {})
            self.assertEqual(flow.api("GET", "/ext/poll?tab=2")["job"]["id"], ids[-1])

    def test_history_quote_equivalence(self):
        with self.assertRaisesRegex(ValueError, "duplicate active prompt"):
            flow.enqueue([dict(self.image, prompt="“Cherry”"), dict(self.image, prompt='"cherry"',
                          out=str(self.root / "other.png"))])

    def test_setup_guidance(self):
        health = flow.api("GET", "/api/health")
        self.assertIsNone(flow.setup_issue(health))
        with patch("sys.argv", ["flow_ext.py", "check"]), patch("builtins.print") as output:
            self.assertEqual(flow.main(), 0)
            output.assert_any_call("Ready. One Flow project is connected.")
            with patch("flow_ext.shutil.which", return_value=None), patch("flow_ext.api") as api:
                self.assertEqual(flow.main(), 1)
                api.assert_not_called()
        self.assertIn("paused", flow.setup_issue({**health, "paused": "verify"}))
        self.tab("2", "second")
        self.assertIn("other Flow projects", flow.setup_issue(flow.api("GET", "/api/health")))
        health["tabs"]["video"][0]["grid"] = False
        self.assertIn("All media", flow.setup_issue(health))
        health["tabs"]["video"].clear()
        self.assertIn("Load unpacked", flow.setup_issue(health))
        self.assertFalse(flow.ORDER)

    def test_background_diagnostics_and_draft(self):
        state = {"project": "private-project", "version": flow.EXT_VERSION, "ready": True,
                 "grid": True, "hidden": True, "focused": False, "url": "https://flow.google.com/private"}
        flow.api("POST", "/ext/state?tab=1", state)
        jid, = flow.enqueue([self.image])
        self.assertEqual(flow.api("GET", "/ext/poll?tab=1")["job"]["id"], jid)
        flow.api("POST", f"/ext/result/{jid}?tab=1", {"status": "failed", "detail": "private detail",
                 "stage": "confirm", "reason": "occluded", "cleared": True})
        flow.api("POST", "/ext/state?tab=1", dict(state, ready=False, issue="draft"))
        self.assertIn("Save or clear", flow.setup_issue(flow.api("GET", "/api/health")))
        report = flow.api("GET", "/api/diagnostics")
        job, = report["recent"]
        self.assertEqual(job["reason"], "occluded")
        self.assertTrue(job["hidden"] and job["cleared"])
        self.assertFalse(job["focused"])
        self.assertIn("elapsed_s", job)
        self.assertEqual(report["counts"]["failed"], 1)
        self.assertNotIn("marked_submitted", job)
        for value in ("private", "glass pear", self.image["out"], jid):
            self.assertNotIn(value, json.dumps(report))

    def test_background_wake_does_not_request_foreground_on_mac(self):
        with patch("sys.platform", "darwin"), patch.object(flow, "PROFILE", self.root), \
                patch.object(flow, "cdp_get", return_value=[]), patch("subprocess.run") as launch:
            flow.wake_tabs("music", background=True)
            self.assertIn("-gna", launch.call_args.args[0])

    def test_reload_only_when_idle(self):
        def state(version, busy=False):
            return flow.api("POST", "/ext/state?tab=1", {"version": version, "busy": busy,
                            "grid": True, "ready": not busy, "project": "test"})
        self.assertFalse(state(flow.EXT_VERSION))
        self.assertFalse(state("0.1.0", True))
        self.assertEqual(state("0.1.0"), {"reload": flow.EXT_VERSION})
        flow.enqueue([self.image])
        self.assertFalse(state("0.1.0"))

    def test_starter_jobs(self):
        def example(kind):
            path = flow.HERE / "examples" / f"{kind}.json"
            job, = json.loads(path.read_text(encoding="utf-8"))
            return {**job, "kind": kind, "out": str(self.root / job["out"])}
        image = flow.make_job(example("image"), "test")
        self.assertEqual(image["spec"]["max_credits"], 0)
        video = example("video")
        frame = self.root / video["first_frame"]
        self.assertEqual(str(frame), image["out"])
        frame.parent.mkdir()
        frame.write_bytes(b"\x89PNG\r\n\x1a\n")
        job = flow.make_job({**video, "first_frame": str(frame)}, "test")
        self.assertEqual(job["spec"]["max_credits"], 3)
        self.assertEqual(job["spec"]["resolution"], "360p")

    def test_image_options(self):
        for invalid in ({"model": ""}, {"model": 3}, {"crop_to": "0:1"}, {"crop_to": "1:1,negate"}):
            with self.assertRaises(ValueError):
                flow.make_job({**self.image, **invalid}, "test")
        spec = dict(self.image, model="Nano Banana 2.1", aspect="4:5")
        with patch.object(flow, "api", return_value={}) as old:
            with self.assertRaisesRegex(ValueError, "Restart"):
                flow.post_jobs([spec])
            old.assert_called_once_with("GET", "/api/health")
        jid, = flow.enqueue([spec])
        self.assertIsNone(flow.api("GET", "/ext/poll?tab=1")["job"])
        self.assertEqual(flow.JOBS[jid]["status"], "failed")

    def test_center_crop(self):
        import struct
        import subprocess
        src = self.root / "source.png"
        subprocess.run([flow.FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=red:s=600x400",
                        "-frames:v", "1", "-update", "1", str(src)], check=True)
        job = flow.make_job({**self.image, "crop_to": "382:200"}, "test")
        flow.save_result(job, {"download": str(src)})
        self.assertEqual(struct.unpack(">II", Path(job["out"]).read_bytes()[16:24]), (573, 300))
        self.assertEqual(struct.unpack(">II", src.read_bytes()[16:24]), (600, 400))

    def test_atomic_validation(self):
        for invalid in ({"prompt": " "}, {"max_credits": -1}, {"max_credits": True}, {"kind": "other"},
                        {"out": str(self.root / "other.png"), "prompt": " GLASS   PEAR "}):
            with self.assertRaises(urllib.error.HTTPError) as error:
                flow.api("POST", "/api/jobs", {"jobs": [self.image, {**self.image, **invalid}]})
            error.exception.close()
            self.assertFalse(flow.ORDER)

    def test_project_binding_pause_and_cancel(self):
        self.tab("2", "unrelated")
        with self.assertRaises(ValueError):
            flow.enqueue([self.image])
        del flow.STATE["tabs"]["video"]["2"]
        jid, = flow.enqueue([self.image])
        self.tab("2", "unrelated")
        self.assertIsNone(flow.api("GET", "/ext/poll?tab=2")["job"])
        job = flow.api("GET", "/ext/poll?tab=1")["job"]
        self.assertEqual((job["kind"], job["max_credits"]), ("image", 0))
        flow.api("POST", "/api/pause", {})
        with self.assertRaises(urllib.error.HTTPError) as error:
            flow.api("POST", f"/ext/submitted/{jid}?tab=1", {})
        error.exception.close()
        flow.api("POST", "/api/resume", {})
        flow.api("POST", "/api/cancel", {"outs": [self.image["out"]]})
        with self.assertRaises(urllib.error.HTTPError) as error:
            flow.api("POST", f"/ext/submitted/{jid}?tab=1", {})
        error.exception.close()

    def test_persistence_and_collection(self):
        jid, = flow.enqueue([self.image])
        flow.api("GET", "/ext/poll?tab=1")
        flow.api("POST", f"/ext/submitted/{jid}?tab=1", {})
        self.assertEqual(json.loads(flow.QUEUE_FILE.read_text())["jobs"][jid]["status"], "submitted")
        self.assertEqual(flow.api("GET", "/ext/poll?tab=1")["want"][0]["kind"], "image")
        flow.api("POST", f"/ext/result/{jid}?tab=1", {"status": "ok", "data": base64.b64encode(b"bad").decode()})
        self.assertEqual(flow.JOBS[jid]["status"], "needs_review")
        self.assertFalse(Path(self.image["out"]).exists())

    def test_video_validation_and_changed_frame(self):
        video = {"out": str(self.root / "clip.mp4"), "prompt": "sailboat", "seconds": 3}
        self.assertNotIn("frame", flow.make_job(video, "test"))
        self.assertEqual(flow.make_job(video, "test")["spec"]["resolution"], "360p")
        for res in ("720p", "1080p"):
            job = flow.make_job({**video, "resolution": res}, "test")
            self.assertEqual(job["spec"]["resolution"], res)
        for seconds in (2, 16, 3.5, True):
            with self.assertRaises(ValueError):
                flow.make_job({**video, "seconds": seconds}, "test")
        frame = self.root / "start.png"
        frame.write_bytes(b"\x89PNG\r\n\x1a\n")
        jid, = flow.enqueue([{**video, "first_frame": str(frame)}])
        flow.api("GET", "/ext/poll?tab=1")
        frame.write_bytes(b"changed")
        with self.assertRaises(urllib.error.HTTPError) as error:
            flow.api("GET", "/ext/frame/" + jid)
        error.exception.close()
        self.assertEqual(error.exception.code, 409)

    def test_restart_does_not_repeat_submission(self):
        jid, = flow.enqueue([self.image])
        flow.api("GET", "/ext/poll?tab=1")
        flow.load_queue()
        poll = flow.api("GET", "/ext/poll?tab=1")
        self.assertIsNone(poll["job"])
        self.assertEqual(poll["want"][0]["id"], jid)

    def test_web_origin_rejected(self):
        url = f"http://127.0.0.1:{flow.PORT}/api/jobs"
        request = flow.urllib.request.Request(url, b'{}', {"Content-Type": "application/json", "Origin": "https://example.org"})
        with self.assertRaises(urllib.error.HTTPError) as error:
            flow.urllib.request.urlopen(request)
        error.exception.close()
        self.assertEqual(error.exception.code, 403)

    def test_no_overwrite(self):
        src, dst = self.root / "source", self.root / "target"
        src.write_bytes(b"new")
        dst.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            flow.save_media(src, dst)
        self.assertEqual(dst.read_bytes(), b"keep")
        self.assertTrue(src.exists())


if __name__ == "__main__":
    unittest.main()
