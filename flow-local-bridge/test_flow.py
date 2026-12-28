"""Offline checks. No browser, real queue or credits required."""
import base64
import json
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


class BridgeTest(QueueFixture):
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
