"""Update an extracted release from this project's public GitHub Releases."""
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import flow_ext as flow
from flow_reports import REPO

ASSET = "flow-local-bridge.zip"
LIMIT = 32 * 1024 * 1024
RESTART = "Reconnect long-running MCP clients to use new tools. Extension v0.11+ reloads when idle. Older versions need one manual reload and a Flow tab refresh."


def version():
    if flow.RELEASE.is_file():
        return json.loads(flow.RELEASE.read_bytes())["tag"]
    base = "v" + json.loads((flow.EXT / "manifest.json").read_bytes())["version"]
    if flow.GIT_RELEASE.is_file():
        tag = flow.GIT_RELEASE.read_text().strip()
        if tag.startswith(base + "+build."):
            return tag
    return base


def order(tag):
    if not isinstance(tag, str):
        raise ValueError("Missing release tag")
    match = re.fullmatch(r"v([0-9]+)\.([0-9]+)\.([0-9]+)(?:\+build\.([0-9]+))?", tag)
    if not match:
        raise ValueError("Unexpected release tag")
    return tuple(map(int, match.groups("0")))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stamp(root, tag):
    """Called only by release packaging, after the public files have been staged."""
    files = {p.relative_to(root).as_posix(): digest(p.read_bytes())
             for p in root.rglob("*") if p.is_file() and p.name != flow.RELEASE.name}
    (root / flow.RELEASE.name).write_text(json.dumps({"tag": tag, "files": files}, sort_keys=True), encoding="utf-8")


def fetch(url, limit):
    with urllib.request.urlopen(url, timeout=10) as response:
        data = response.read(limit + 1)
        if not response.url.startswith("https://") or len(data) > limit:
            raise ValueError("Unexpected release response")
        return data


def unpack(data, expected, tag):
    if "sha256:" + digest(data) != expected:
        raise ValueError("GitHub release checksum mismatch")
    files = {}
    seen = set()
    prefix = "flow-local-bridge/"
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(i.file_size for i in archive.infolist()) > LIMIT:
                raise ValueError("Release exceeds unpacked size limit")
            for entry in archive.infolist():
                if entry.is_dir():
                    continue
                name = entry.filename.removeprefix(prefix)
                if (name == entry.filename or name.lower() in seen or stat.S_ISLNK(entry.external_attr >> 16)
                        or not re.fullmatch(r"[a-zA-Z0-9_./-]+", name)
                        or any(part in ("", ".", "..") for part in name.split("/"))):
                    raise ValueError("Invalid release path")
                seen.add(name.lower())
                files[name] = archive.read(entry)
        meta = json.loads(files.pop(flow.RELEASE.name))
        if meta != {"tag": tag, "files": {n: digest(b) for n, b in files.items()}}:
            raise ValueError("Release inventory mismatch")
        if order(tag)[:3] != order("v" + json.loads(files["extension/manifest.json"])["version"])[:3]:
            raise ValueError("Extension version mismatch")
        return files
    except (zipfile.BadZipFile, KeyError, RuntimeError) as exc:
        raise ValueError("Incomplete release package") from exc


def idle():
    # The lock blocks new submissions. The health read synchronizes with any enqueue in progress.
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{flow.PORT}/api/health", timeout=2) as response:
            state = json.load(response)
        if state["active"] or any(tab.get("busy") for tabs in state["tabs"].values() for tab in tabs):
            return False
    except urllib.error.URLError as exc:
        if not isinstance(exc.reason, ConnectionRefusedError):
            raise
    if flow.QUEUE_FILE.exists():
        jobs = json.loads(flow.QUEUE_FILE.read_bytes())["jobs"]
        if any(j["status"] in ("queued", "running", "submitted") or flow.awaiting(j, time.time())
               for j in jobs.values()):
            return False
    return True


def update_checkout(files, tag):
    def git(*args):
        result = subprocess.run(["git", *args], cwd=flow.HERE.parent, capture_output=True)
        if result.returncode:
            raise ValueError(f"Git {args[0]} failed. Check the checkout and network before retrying.")
        return result.stdout

    if git("branch", "--show-current").strip() != b"main" or git("status", "--porcelain"):
        raise ValueError("Updates require a clean main branch. Save local changes first.")
    git("fetch", "--no-tags", f"https://github.com/{REPO}.git", f"refs/tags/{tag}")
    commit = git("rev-parse", "FETCH_HEAD^{commit}").decode().strip()
    if git("show", f"{commit}:flow-local-bridge/extension/manifest.json") != files["extension/manifest.json"]:
        raise ValueError("Git tag does not match the verified release manifest.")
    git("merge-base", "--is-ancestor", "HEAD", commit)
    git("merge", "--ff-only", "--no-overwrite-ignore", commit)
    flow.GIT_RELEASE.write_text(tag)


def install(files, current, tag):
    root = flow.HERE
    checkout = (root.parent / ".git").exists()
    if (root / ".git").exists() or (checkout and (root.name != "flow-local-bridge" or flow.RELEASE.exists())):
        raise ValueError("Cannot update an extracted installation inside Git.")
    if not checkout and not flow.RELEASE.is_file():
        raise ValueError("Update requires an extracted release or the bridge source checkout.")
    flow.UPDATE_LOCK.parent.mkdir(exist_ok=True)
    if flow.UPDATE_LOCK.parent.resolve() != flow.UPDATE_LOCK.parent:
        raise ValueError("The update folder cannot be a symbolic link")
    try:
        flow.UPDATE_LOCK.mkdir()
    except FileExistsError:
        raise ValueError("Update already in progress or interrupted. Check .flow/updating before retrying.") from None
    cleanup = True
    try:
        if not idle():
            raise ValueError("Jobs are active. Finish them before updating.")
        if checkout:
            if version() != current or order(tag) <= order(current):
                raise ValueError("Checkout changed. Check again.")
            return update_checkout(files, tag)
        old = json.loads(flow.RELEASE.read_bytes())
        if old["tag"] != current or order(tag) <= order(current):
            raise ValueError("Installation changed. Check again.")
        hashes = {name: digest(data) for name, data in files.items()}
        if not {"flow_ext.py", "flow_mcp.py", "flow", "flow.cmd", "Start.command", "Start.cmd",
                "extension/manifest.json", "flow_update.py", "flow_cli.py", "flow_reports.py", "flow_setup.py"} <= files.keys():
            raise ValueError("Missing required bridge files")
        # Only replace managed files that still match the previously installed release.
        changes = []
        for name in sorted(old["files"].keys() | files.keys()):
            path = root / name
            if (path.resolve() != path or not path.is_relative_to(root) or ".." in path.parts
                    or not re.fullmatch(r"flow|test_extension[.]cjs|[a-zA-Z0-9_-]+[.](?:py|md|pdf|cmd|command)|"
                                        r"(?:extension|examples|menubar|[.]agents/skills|[.]claude/skills)/[a-zA-Z0-9_./-]+", name)):
                raise ValueError("Unsafe release destination")
            if old["files"].get(name) == hashes.get(name) and path.is_file():
                continue
            if path.exists() and digest(path.read_bytes()) != old["files"].get(name):
                raise ValueError(f"Local changes in {name}. Back up your edits before updating.")
            changes.append(name)
        files[flow.RELEASE.name] = json.dumps({"tag": tag, "files": hashes}, sort_keys=True).encode()
        changes.append(flow.RELEASE.name)  # commit marker last
        staged = flow.UPDATE_LOCK / "new"
        backup = flow.UPDATE_LOCK / "old"
        staged.mkdir()
        backup.mkdir()
        for name in changes:
            if name in files:
                tmp = staged / name
                tmp.parent.mkdir(parents=True, exist_ok=True)
                tmp.write_bytes(files[name])
                if name in ("flow", "Start.command", "flow_ext.py", "verify_clips.py", "menubar/flow.10s.py"):
                    tmp.chmod(0o755)
        applied = []
        try:
            for name in changes:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                if path.exists():
                    (backup / name).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(path, backup / name)
                if name in files:
                    os.replace(staged / name, path)
                else:
                    path.unlink(missing_ok=True)
                applied.append(name)
        except BaseException:
            cleanup = False  # Leave backups in place if a restore also fails.
            for name in reversed(applied):
                if (backup / name).exists():
                    os.replace(backup / name, root / name)
                else:
                    (root / name).unlink(missing_ok=True)
            cleanup = True
            raise
    finally:
        if cleanup:
            shutil.rmtree(flow.UPDATE_LOCK)


def update(check=False, auto=None):
    disabled = flow.HERE / ".flow" / "no-auto-update"
    current = version()
    if auto is not None:
        if not flow.RELEASE.is_file():
            raise ValueError("Automatic updates require an extracted release.")
        disabled.parent.mkdir(exist_ok=True)
        if auto == "off":
            disabled.touch()
        else:
            disabled.unlink(missing_ok=True)
        return {"version": current, "auto": auto}
    release = json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/latest", 1024 * 1024))
    if not isinstance(release, dict) or not isinstance(release.get("assets"), list):
        raise ValueError("Unexpected GitHub release metadata")
    if release.get("draft") or release.get("prerelease"):
        raise ValueError("Expected a published stable release")
    tag = release.get("tag_name")
    available = order(tag) > order(current)
    result = {"version": current, "latest": tag, "available": available,
              "auto": bool(flow.RELEASE.is_file() and not disabled.exists())}
    if check or not available:
        return result
    asset = next((a for a in release["assets"] if a["name"] == ASSET), None)
    if not asset or not asset.get("digest") or asset["size"] > LIMIT:
        raise ValueError("No verified bridge ZIP in this release")
    url = f"https://github.com/{REPO}/releases/download/{urllib.parse.quote(tag)}/{ASSET}"
    files = unpack(fetch(url, LIMIT), asset["digest"], tag)
    install(files, current, tag)
    return {"version": tag, "previous": current, "updated": True, "next": RESTART}


def on_start():
    folder = flow.HERE / ".flow"
    if (not flow.RELEASE.is_file() or (folder / "no-auto-update").exists()
            or os.environ.get("UV_OFFLINE") == "1"):
        return False
    try:
        last = folder / "update-check"
        if last.exists() and time.time() - last.stat().st_mtime < 86400:
            return False
        if flow.UPDATE_LOCK.exists() or not idle():
            return False
        folder.mkdir(exist_ok=True)
        result = update()
        last.touch()
        if result.get("updated"):
            print("Installed", result["version"], RESTART, file=sys.stderr, flush=True)
            return True
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        flow.reports.record("update")
        print("Automatic update skipped:", exc, file=sys.stderr)
    return False


def watch():
    """Run on the queue's own thread so GitHub never delays polling or job handling."""
    time.sleep(5)
    while not on_start():
        time.sleep(900)
