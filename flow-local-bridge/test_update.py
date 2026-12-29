"""Release upgrades in a temporary installation, with no outside network."""
import io
import json
import os
import subprocess
import zipfile
from unittest.mock import patch

import flow_ext as flow
import flow_update as updates
from test_flow import QueueFixture


class UpdateTest(QueueFixture):
    def setUp(self):
        super().setUp()
        self.install = self.root.resolve() / "Flow Test"
        self.install.mkdir()
        marker = self.install / flow.RELEASE.name
        self.old = "v0.10.0+build.9"
        self.new = "v0.10.0+build.10"
        self.files = {key: b"initial" for key in ("Start.command", "Start.cmd", "flow", "flow.cmd",
                      "flow_ext.py", "flow_mcp.py", "flow_update.py", "flow_cli.py", "flow_reports.py", "flow_setup.py", "test_extension.cjs")}
        self.files["extension/manifest.json"] = b'{"version":"0.10.0"}'
        for name, data in self.files.items():
            target = self.install / name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(data)
        updates.stamp(self.install, self.old)
        config = patch.multiple(flow, HERE=self.install, RELEASE=marker, STARTED_RELEASE=marker.read_bytes(),
                                UPDATE_LOCK=self.install / ".flow" / "updating")
        config.start()
        self.addCleanup(config.stop)
        self.files.update({"flow": b"new", "flow_cli.py": b"updated"})
        (self.install / ".flow").mkdir()

    def package(self):
        contents = io.BytesIO()
        meta = {"tag": self.new, "files": {k: updates.digest(v) for k, v in self.files.items()}}
        with zipfile.ZipFile(contents, "w") as archive:
            for name, data in self.files.items():
                archive.writestr("flow-local-bridge/" + name, data)
            archive.writestr("flow-local-bridge/" + flow.RELEASE.name, json.dumps(meta))
        data = contents.getvalue()
        release = {"tag_name": self.new, "assets": [{"name": updates.ASSET, "size": len(data),
                                                     "digest": "sha256:" + updates.digest(data)}]}
        return json.dumps(release).encode(), data

    def test_check_install_no_downgrade(self):
        metadata, data = self.package()
        media = self.install / "shots"
        media.mkdir()
        (media / "private.png").write_bytes(b"keep")
        with patch.object(updates, "fetch", side_effect=[metadata, metadata, data, metadata]):
            self.assertTrue(updates.update(check=True)["available"])
            self.assertEqual(updates.version(), self.old)
            self.assertTrue(updates.update()["updated"])
            self.assertFalse(updates.update()["available"])
        self.assertEqual(updates.version(), self.new)
        self.assertEqual((self.install / "flow").read_bytes(), b"new")
        self.assertEqual((media / "private.png").read_bytes(), b"keep")
        self.assertTrue(flow.release_changed())
        with self.assertRaisesRegex(ValueError, "update in progress"):
            flow.enqueue([self.image])
        self.assertLess(updates.order(self.old), updates.order("v0.11.0"))

    def test_corrupt_or_unsafe_package(self):
        with self.assertRaisesRegex(ValueError, "checksum"):
            updates.unpack(b"bad", "sha256:x", self.new)
        self.files["../escape"] = b"x"
        _, data = self.package()
        with self.assertRaisesRegex(ValueError, "path"):
            updates.unpack(data, "sha256:" + updates.digest(data), self.new)
        self.assertFalse((self.root / "escape").exists())

    def test_checkout_fast_forward(self):
        repo = self.root.resolve() / "repo"
        root = repo / "flow-local-bridge"
        folder = root / ".flow"
        folder.mkdir(parents=True)
        manifest = root / "extension/manifest.json"
        manifest.parent.mkdir()

        def git(*args):
            subprocess.run(["git", *args], cwd=repo, capture_output=True, check=True)

        git("init", "-b", "main")
        git("config", "user.name", "Test")
        git("config", "user.email", "test@example.invalid")
        git("config", "commit.gpgsign", "false")
        git("config", f"url.{repo.as_uri()}.insteadOf", f"https://github.com/{updates.REPO}.git")
        (repo / ".gitignore").write_text(".flow/\n")
        manifest.write_bytes(self.files["extension/manifest.json"])
        git("add", ".")
        git("commit", "-m", "initial")
        git("checkout", "-b", "release")
        (root / "new").write_text("installed")
        git("add", ".")
        git("commit", "-m", "release")
        git("tag", self.new)
        git("checkout", "main")
        with patch.multiple(flow, HERE=root, EXT=manifest.parent, RELEASE=root / "bridge-release.json",
                            UPDATE_LOCK=folder / "updating", GIT_RELEASE=folder / "git-release",
                            STARTED_GIT_RELEASE=None, STARTED_RELEASE=None):
            current = updates.version()
            edited = b'{"version":"0.10.0","name":"local edit"}'
            manifest.write_bytes(edited)
            with self.assertRaisesRegex(ValueError, "clean main"):
                updates.install(self.files, current, self.new)
            self.assertEqual(manifest.read_bytes(), edited)
            manifest.write_bytes(self.files["extension/manifest.json"])
            updates.install(self.files, current, self.new)
            self.assertTrue(flow.release_changed())
            self.assertTrue((root / "new").is_file())
            self.assertEqual(updates.version(), self.new)

    def test_busy_and_local_changes(self):
        flow.UPDATE_LOCK.mkdir()
        with self.assertRaisesRegex(ValueError, "update in progress"):
            flow.enqueue([self.image])
        flow.UPDATE_LOCK.rmdir()
        jid, = flow.enqueue([self.image])
        with self.assertRaisesRegex(ValueError, "Jobs are active"):
            updates.install(self.files, self.old, self.new)
        flow.settle(flow.JOBS[jid], "ok", "")
        flow.save_queue()
        (self.install / "flow").write_bytes(b"local")
        with self.assertRaisesRegex(ValueError, "Local changes"):
            updates.install(self.files, self.old, self.new)
        self.assertEqual((self.install / "flow").read_bytes(), b"local")

    def test_rollback(self):
        replace = os.replace
        def interrupt(src, dst):
            if dst.name == "flow_cli.py":
                raise PermissionError("file busy")
            replace(src, dst)
        with patch.object(os, "replace", interrupt), self.assertRaises(PermissionError):
            updates.install(self.files, self.old, self.new)
        self.assertEqual((self.install / "flow").read_bytes(), b"initial")
        self.assertEqual(updates.version(), self.old)
        self.assertFalse(flow.UPDATE_LOCK.exists())

    def test_background_retries_when_idle(self):
        metadata, data = self.package()
        with patch.dict(os.environ, {"UV_OFFLINE": "0"}), patch.object(updates, "fetch", side_effect=[metadata, data]), \
                patch.object(updates, "idle", side_effect=[False, True, True]), \
                patch("flow_update.time.sleep") as sleep, patch("builtins.print"):
            updates.watch()
            self.assertEqual([c.args[0] for c in sleep.call_args_list], [5, 900])
            self.assertEqual(updates.version(), self.new)
            self.assertFalse(updates.on_start())

    def test_automatic_and_offline(self):
        metadata, data = self.package()
        with patch.dict(os.environ, {"UV_OFFLINE": "0"}), patch.object(updates, "fetch", side_effect=[metadata, data]) as fetch:
            updates.update(auto="off")
            self.assertFalse(updates.on_start())
            updates.update(auto="on")
            with patch.dict(os.environ, {"UV_OFFLINE": "1"}):
                self.assertFalse(updates.on_start())
            fetch.assert_not_called()
            with patch("builtins.print"):
                self.assertTrue(updates.on_start())
            self.assertFalse(updates.on_start())
            self.assertEqual(fetch.call_count, 2)
