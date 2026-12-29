"""Optional MCP integration tests using the offline queue fixture."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from mcp import Client, StdioServerParameters

import flow_ext as flow
import flow_mcp as bridge
import flow_cli
import flow_setup
from test_flow import QueueFixture


class AgentTest(QueueFixture):
    def setUp(self):
        super().setUp()
        settings = patch.multiple(bridge, OUTPUT=self.root.resolve() / "output", LIMIT=0)
        settings.start()
        self.addCleanup(settings.stop)

    def test_skill_commands(self):
        self.assertTrue(bridge.run_tool("flow_status", "")["ready"])
        request = json.dumps({"prompt": "O'Brien’s café", "aspect": "9:16"})
        result = bridge.run_tool("flow_image", request)
        job = bridge.run_tool("flow_job", json.dumps({"job_id": result["job_id"]}))
        self.assertEqual(job["status"], "queued")
        self.assertEqual(flow.JOBS[job["id"]]["spec"]["prompt"], "O'Brien’s café")
        with self.assertRaises(ValueError):
            bridge.run_tool("flow_image", "[]")
        refused = subprocess.run([sys.executable, bridge.__file__, "flow_video"],
                                 input='{"prompt":"test","seconds":3,"max_credits":1}',
                                 env={**os.environ, "FLOW_MCP_MAX_CREDITS": "0"}, text=True, capture_output=True)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("host limit", refused.stderr)
        self.assertNotIn("Traceback", refused.stderr)

    def test_queue_while_composer_busy(self):
        first = bridge.flow_image("first")
        flow.api("GET", "/ext/poll?tab=1")
        flow.api("POST", "/ext/state?tab=1", {"project": "test", "grid": True, "busy": True})
        self.assertEqual(bridge.flow_status()["concurrency"]["active"]["image"], 1)
        second = bridge.flow_video("second", 3)
        self.assertEqual(flow.ORDER, [first["job_id"], second["job_id"]])
        flow.api("POST", "/api/pause", {})
        with self.assertRaisesRegex(bridge.ToolError, "paused"):
            bridge.flow_image("third")
        self.assertEqual(len(flow.ORDER), 2)

    def test_flow_cli(self):
        def run(*args):
            return flow_cli.main(args, bridge.run_tool)
        self.assertTrue(run("status")["ready"])
        self.assertEqual(run("diagnostics")["bridge"], flow.EXT_VERSION)
        with self.assertRaisesRegex(bridge.ToolError, "host limit"):
            run("video", "--prompt", "refuse", "--seconds", "3", "--max-credits", "1")
        self.assertFalse(flow.ORDER)
        image = run("image", "--prompt", "O'Brien’s café", "--model", "Nano Banana 3", "--aspect", "4:5")
        jid = image["job_id"]
        self.assertEqual(run("job", jid)["status"], "queued")
        self.assertEqual(flow.JOBS[jid]["spec"]["model"], "Nano Banana 3")
        with patch("flow_cli.time.sleep", side_effect=lambda _: flow.settle(flow.JOBS[jid], "ok", "")):
            self.assertEqual(run("job", jid, "--wait")["status"], "ok")
        with patch("sys.stdin") as stdin:
            stdin.buffer.read.return_value = b'{"prompt":"ice & milk","seconds":3}'
            video = run("video", "--json")
        self.assertEqual(flow.JOBS[video["job_id"]]["spec"]["max_credits"], 0)
        old = run("collect", "--kind", "image", "--prompt", "already made")
        self.assertEqual(flow.JOBS[old["job_id"]]["status"], "submitted")

    def test_guided_setup(self):
        ready = flow.api("GET", "/api/health")
        missing = dict(ready, tabs={"video": []})
        with patch("sys.stdin.isatty", return_value=True), patch("sys.stdout.isatty", return_value=True), \
                patch.object(flow, "api", return_value=missing), patch.object(flow, "read_health", return_value=ready), \
                patch.object(flow_setup, "open_chrome") as chrome, patch.object(flow_setup, "show_folder") as folder, \
                patch("shutil.which", return_value="installed"), patch.object(flow_setup, "connect") as connect, \
                patch("builtins.input", side_effect=["", "", "y", "y", "", "n"]), patch("builtins.print") as output:
            flow_cli.main(["setup"], bridge.run_tool)
            self.assertEqual([c.args[0] for c in chrome.call_args_list], ["chrome://extensions/", "https://flow.google.com/"])
            folder.assert_called_once()
            flow.api.assert_called_with("POST", "/api/project", {"mode": "on"})
            connect.assert_called_once_with("claude")
            self.assertIn("Ready. One Flow project", str(output.call_args_list))
            self.assertFalse(flow.ORDER)

    def test_setup_preserves_existing_agent(self):
        with patch("subprocess.run") as run, patch("shutil.which", return_value="antigravity"):
            run.return_value.stdout = "NAME COMMAND\ngoogle-flow  existing\n"
            flow_setup.connect("antigravity")
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0], ["antigravity", "mcp", "list"])

    def test_update_command(self):
        with patch("flow_update.update", return_value={"available": False}) as update:
            flow_cli.main(["google", "flow", "update", "--check"], bridge.run_tool)
            update.assert_called_once_with(check=True, auto=None)
            with self.assertRaisesRegex(ValueError, "Usage"):
                flow_cli.main(["google", "image"], bridge.run_tool)
        root = self.root / "Flow Bridge"
        root.mkdir()
        windows = os.name == "nt"
        folder = root / (".flow/bin" if windows else ".local/bin")
        script = root / ("flow.cmd" if windows else "flow")
        script.write_text("@echo %*\n" if windows else 'echo "$@"\n')
        with patch.object(flow, "HERE", root), patch.object(Path, "home", return_value=root), \
                patch.dict(os.environ, PATH=str(folder) + os.pathsep + os.environ["PATH"]):
            with patch("shutil.which", return_value=None):
                flow_setup.install_update_command()
            command = Path(shutil.which("google"))
            self.assertEqual(command.parent, folder)
            args = [str(command), "flow", "update", "--auto", "off"]
            self.assertEqual(subprocess.check_output(args, cwd=self.root, text=True).strip(), "google flow update --auto off")
            command.write_text("keep")
            flow_setup.install_update_command()
            self.assertEqual(command.read_text(), "keep")

    def test_protocol(self):
        async def run():
            # The child must use the fixture queue even if the real user has startup enabled.
            launch = ("import flow_ext as flow, runpy; "
                      f"flow.PORT = {flow.PORT}; flow.LAST_URLS = flow.Path({str(flow.LAST_URLS)!r}); "
                      "runpy.run_module('flow_mcp', run_name='__main__')")
            params = StdioServerParameters(command=sys.executable, args=["-c", launch], cwd=str(flow.HERE),
                                           env={"FLOW_MCP_MAX_CREDITS": "0"})
            async with Client(params, mode="legacy") as client:
                tools = await client.list_tools()
                self.assertEqual({t.name for t in tools.tools},
                                 {"flow_status", "flow_diagnostics", "flow_job", "flow_image", "flow_video", "flow_collect"})
                result = await client.call_tool("flow_video", {"prompt": "x", "seconds": 3, "max_credits": 9})
                self.assertTrue(result.is_error)
                self.assertIn("host limit", result.content[0].text)
            async with Client(bridge.server) as client:
                for bad in (True, -1, 0.1):
                    result = await client.call_tool("flow_image", {"prompt": "blue canoe", "max_credits": bad})
                    self.assertTrue(result.is_error)
                self.assertFalse(flow.ORDER)
                result = await client.call_tool("flow_image", {"prompt": "blue canoe"})
                self.assertFalse(result.is_error)
                jid = result.structured_content["job_id"]
                polled = flow.api("GET", "/ext/poll?tab=1")["job"]
                self.assertEqual((polled["id"], polled["max_credits"]), (jid, 0))
                status = await client.call_tool("flow_job", {"job_id": jid})
                self.assertEqual(status.structured_content["status"], "running")
        asyncio.run(run())

    def test_image_model(self):
        flow.api("POST", "/ext/state?tab=1", {"ready": True, "grid": True, "project": "test", "imageModel": True})
        spec = dict(prompt="ice coffee", model="Nano Banana 3", aspect="21:9")
        result = bridge.run_tool("flow_image", json.dumps({**spec, "crop_to": "191:100"}))
        job = flow.api("GET", "/ext/poll?tab=1")["job"]
        for key, value in spec.items():
            self.assertEqual(job[key], value)
        self.assertEqual(flow.JOBS[result["job_id"]]["crop_to"], "191:100")
        self.assertNotIn("crop_to", job)

    def test_webp_with_bundled_encoder(self):
        src, dst = self.root / "source.png", self.root / "crop.webp"
        subprocess.run([flow.BUNDLED_FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=blue:s=64x64",
                        "-frames:v", "1", "-update", "1", str(src)], check=True)
        with patch.object(flow, "FFMPEG", "no-system-encoder"):
            flow.save_media(src, dst, image=True, crop_to="4:5")
        self.assertEqual(flow.image_format(dst), ".webp")

    def test_veo(self):
        spec = dict(prompt="portrait", seconds=8, aspect="9:16", model="veo-3.1-lite-low")
        for bad in ({"seconds": 5}, {"resolution": "720p"}, {"aspect": "1:1"}, {"model": "veo"}):
            with self.assertRaises((ValueError, bridge.ToolError)):
                bridge.run_tool("flow_video", json.dumps({**spec, **bad}))
        self.assertFalse(flow.ORDER)
        bridge.run_tool("flow_video", json.dumps(spec))
        job = flow.api("GET", "/ext/poll?tab=1")["job"]
        for key, value in {**spec, "max_credits": 0, "resolution": "auto"}.items():
            self.assertEqual(job[key], value)

    def test_image_to_video(self):
        image = bridge.flow_image("paper boat")
        jid = image["job_id"]
        self.assertEqual(bridge.flow_job(jid)["status"], "queued")
        self.assertEqual(flow.JOBS[jid]["spec"]["max_credits"], 0)
        with self.assertRaises(bridge.ToolError):
            bridge.flow_video("rocking", 3, jid)
        frame = Path(image["out"])
        frame.parent.mkdir()
        frame.write_bytes(b"\x89PNG\r\n\x1a\n")
        flow.settle(flow.JOBS[jid], "ok", "")
        with patch.object(bridge, "LIMIT", 9):
            video = bridge.flow_video("rocking", 3, jid, max_credits=9)
        job = flow.JOBS[video["job_id"]]
        self.assertEqual(job["frame"], str(frame))
        self.assertEqual(job["spec"]["max_credits"], 9)
        self.assertEqual(job["spec"]["resolution"], "360p")
        hd = bridge.flow_video("explicit HD", 3, resolution="720p")
        self.assertEqual(flow.JOBS[hd["job_id"]]["spec"]["resolution"], "720p")
        self.assertEqual(Path(job["out"]).parent, bridge.OUTPUT)

    def test_recovery_and_boundaries(self):
        recovered = bridge.flow_collect("video", "existing clip")
        self.assertEqual(bridge.flow_job(recovered["job_id"])["status"], "submitted")
        self.assertIsNone(flow.api("GET", "/ext/poll?tab=1")["job"])
        with self.assertRaisesRegex(bridge.ToolError, "duplicate active prompt"):
            bridge.flow_video("existing clip", 3)
        normal, = flow.enqueue([self.image])
        for jid in (normal, "../health", "f" * 32):
            with self.assertRaises(bridge.ToolError):
                bridge.flow_job(jid)
        flow.api("POST", "/api/pause", {})
        with self.assertRaisesRegex(bridge.ToolError, "paused"):
            bridge.flow_image("never sent")
        self.assertEqual(len(flow.ORDER), 2)
