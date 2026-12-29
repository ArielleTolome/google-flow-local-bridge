"""Optional public GitHub bug reports for the queue worker and Vercel relay."""
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
import urllib.error
import urllib.request
from pathlib import Path

REPO = "ArielleTolome/google-flow-local-bridge"
ROOT = Path(__file__).resolve().parent / ".flow" / "issues"
ISSUES = f"repos/{REPO}/issues"
RELAY = "https://flow-bridge-reports.vercel.app/api/report"
VERSION = json.loads((Path(__file__).parent / "extension/manifest.json").read_bytes())["version"]
CHECK_ERRORS = ("job_changed", "project_changed", "interrupted", "prompt_changed", "frame_changed",
                "button_missing", "button_disabled", "focus_changed", "occluded", "offscreen", "debugger", "submission")
DETAILS = (("generate button changed", "legacy_generate_check"), ("unfinished prompt", "draft"),
           ("credit", "quote"), ("download", "download"), ("declined", "declined"),
           ("frame", "frame"), ("model", "model"), ("debugger", "debugger"),
           ("no finished media", "no_match"), ("history panel", "history"), ("aspect", "aspect"),
           ("prompt", "prompt"), ("resolution", "resolution"), ("settings", "settings"),
           ("timed out", "timeout"))
SYSTEM_ERRORS = ("tab_disconnected", "tab_error", "collector", "watchdog", "update", "queue", "interrupted")
LAST = {}
NEXT_SEND = {}
HINTS = {
    "occluded": "Check for a menu, tooltip or dialog covering Generate after focus and viewport changes.",
    "offscreen": "Check whether the center of Generate is outside the viewport after debugger attachment.",
    "focus_changed": "Check the active element in the composer root immediately before the click.",
    "debugger": "Check Chrome debugger access and whether DevTools is attached to the same tab.",
    "download": "Check download permissions, available disk space and the original media format.",
    "submission": "Check whether the queue recorded submission and whether a result appeared in Flow History.",
    "tab_disconnected": "Check extension heartbeats and whether Chrome suspended the project tab.",
    "update": "Check GitHub connectivity, the release checksum and any local edits to managed files.",
}


def reason(job):
    if job.get("reason") in CHECK_ERRORS:
        return job["reason"]
    detail = job["detail"].lower()
    return next((code for fragment, code in DETAILS if fragment in detail), "other")


def enabled():
    return (ROOT / "enabled").is_file()


def via_relay():
    # Preserve existing direct GitHub consent until the user opts into the relay.
    return (ROOT / "relay").is_file()


def status():
    return {"enabled": enabled(), "repository": REPO, "relay": via_relay(),
            "pending": sum(1 for _ in ROOT.glob("*.json")), **LAST}


def configure(mode):
    marker = ROOT / "enabled"
    if mode == "on":
        ROOT.mkdir(parents=True, exist_ok=True)
        (ROOT / "relay").touch()
        marker.touch()
    elif mode == "off":
        marker.unlink(missing_ok=True)
    return status()


def record(code, job=None, extension=None):
    """Persist a minimal event, never the job, raw exception, prompt or page content."""
    try:
        if not enabled():
            return
        job = job or {}
        event = {"platform": sys.platform, "python": f"{sys.version_info.major}.{sys.version_info.minor}",
                 "version": VERSION, "code": code, "time": int(time.time()),
                 "kind": job.get("spec", {}).get("kind", "bridge"), "status": job.get("status", "error"),
                 "stage": job.get("stage", "collect" if "at" in job else "queue"),
                 "submitted": "at" in job and not job.get("recover"), "recover": bool(job.get("recover"))}
        if isinstance(extension, str) and re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,5}){2}", extension):
            event["extension"] = extension
        for key in ("hidden", "focused", "cleared"):
            if type(job.get(key)) is bool:
                event[key] = job[key]
        if "started" in job:
            event["seconds"] = max(0, round(time.time() - job["started"]))
        path = ROOT / (uuid.uuid4().hex + ".tmp")
        path.write_text(json.dumps(event), encoding="utf-8")
        path.replace(path.with_suffix(".json"))
    except (OSError, ValueError, TypeError):
        LAST["error"] = "Could not save a pending report"


def github(endpoint, payload=None):
    gh = shutil.which("gh") or next((p for p in ("/opt/homebrew/bin/gh", "/usr/local/bin/gh")
                                   if Path(p).is_file()), "gh")
    args = [gh, "api", "--hostname", "github.com", endpoint]
    args += ["--paginate", "--slurp"] if payload is None else ["--method", "POST", "--input", "-"]
    result = subprocess.run(args, input=json.dumps(payload) if payload else "", capture_output=True,
                            text=True, encoding="utf-8", timeout=30, check=True,
                            env={**os.environ, "GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1"})
    data = json.loads(result.stdout)
    return [item for page in data for item in page] if payload is None else data


def describe(event):
    # Rebuild the public text from allowlisted values even if a pending file was edited.
    flags = ("hidden", "focused", "submitted", "recover", "cleared")
    if (not isinstance(event, dict) or set(event) - {"version", "extension", "code", "kind", "stage", "status", "time", "seconds",
                      "id", "platform", "python", *flags}
            or any(type(event[k]) is not bool for k in flags if k in event)
            or type(event["time"]) is not int or not 1577836800 <= event["time"] <= 4102444800
            or type(event.get("seconds", 0)) is not int or not 0 <= event.get("seconds", 0) <= 31536000
            or event.get("platform", "unknown") not in ("darwin", "linux", "win32", "unknown")
            or not re.fullmatch(r"3[.][0-9]{1,2}|unknown", event.get("python", "unknown"))):
        raise ValueError("Invalid fields")
    code, kind, stage, outcome = (event[k] for k in ("code", "kind", "stage", "status"))
    if (code not in CHECK_ERRORS + SYSTEM_ERRORS + ("other",) + tuple(c for _, c in DETAILS)
            or kind not in ("image", "video", "music", "bridge")
            or stage not in ("queue", "prepare", "confirm", "accept", "collect")
            or outcome not in ("failed", "needs_review", "error")):
        raise ValueError("Invalid report")
    version, extension = event["version"], event.get("extension", "unknown")
    if not all(re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,5}){2}|unknown", v) for v in (version, extension)):
        raise ValueError("Invalid version")
    title = f"[Flow Bridge {version}] {kind} / {stage} / {code}"
    when = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(int(event["time"])))
    flags = [str(event.get(k, "?")) for k in flags]
    seconds = str(int(event["seconds"])) if "seconds" in event else "?"
    row = " | ".join([when, outcome, extension, seconds, *flags])
    return title, f"| {row} |", code


def relay(events):
    request = urllib.request.Request(RELAY, data=json.dumps(events).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        number = json.load(response)["issue"]
    if type(number) is not int or number <= 0:
        raise ValueError("Invalid reporting response")
    return number


def deliver():
    if not enabled() or os.environ.get("UV_OFFLINE") == "1":
        return
    groups = {}
    for path in ROOT.glob("*.json"):
        try:
            if not re.fullmatch("[0-9a-f]{32}", path.stem) or path.is_symlink():
                continue
            event = json.loads(path.read_bytes())
            title, row, code = describe(event)
            if time.monotonic() >= NEXT_SEND.get(title, 0):
                groups.setdefault((title, code), []).append((path, row, event))
        except (KeyError, OSError, TypeError, ValueError, OverflowError):
            LAST["error"] = "Invalid pending report"
    if not groups:
        return
    if via_relay():
        for (title, _), events in groups.items():
            if not enabled():
                return
            batch = events[:25]
            try:
                number = relay([dict(event, id=path.stem, platform=event.get("platform", "unknown"),
                                     python=event.get("python", "unknown")) for path, _, event in batch])
            except urllib.error.HTTPError as exc:
                exc.close()
                if exc.code != 429:
                    raise
                NEXT_SEND[title] = time.monotonic() + 300
                LAST["error"] = "Reporting rate limit. Retrying in five minutes."
                continue
            LAST["last_issue"] = f"https://github.com/{REPO}/issues/{number}"
            LAST.pop("error", None)
            NEXT_SEND[title] = time.monotonic() + 300
            for path, _, _ in batch:
                path.unlink(missing_ok=True)
        return
    issues = github(ISSUES + "?state=open&per_page=100")
    for (title, code), events in groups.items():
        issue = next((i for i in issues if "pull_request" not in i and i.get("title") == title
                      and "<!-- flow-bridge:" in (i.get("body") or "")), None)
        previous = []
        if issue:
            number = int(issue["number"])
            previous = [issue, *github(f"{ISSUES}/{number}/comments?per_page=100")]
        # A timeout or restart can follow a successful POST. Check receipts before retrying.
        rows, receipts = [], []
        for path, row, _ in events[:200]:
            receipt = f"<!-- flow-bridge:{path.stem} -->"
            if any(receipt in (entry.get("body") or "") for entry in previous):
                path.unlink(missing_ok=True)
            else:
                rows.append(row)
                receipts.append(receipt)
        if not rows:
            LAST.pop("error", None)
            LAST["last_issue"] = f"https://github.com/{REPO}/issues/{number}"
            continue
        hint = HINTS.get(code, "Match the UTC timestamp and failure stage with the local diagnostics.")
        body = (f"### Automatic bug report\n\n{title} on {sys.platform}, Python {sys.version_info.major}.{sys.version_info.minor}.\n\n"
                "UTC | Outcome | Extension | Seconds | Hidden | Focused | Marked submitted | Recovery | Draft cleared\n"
                "---|---|---|---|---|---|---|---|---\n" + "\n".join(rows) +
                f"\n\n**Investigation** — {hint} For `needs_review`, check History and Downloads "
                "before retrying. A question mark means the value was unavailable.\n\n" + "\n".join(receipts))
        if not enabled():
            return
        if issue:
            github(f"{ISSUES}/{number}/comments", {"body": body})
        else:
            number = int(github(ISSUES, {"title": title, "body": body})["number"])
        LAST["last_issue"] = f"https://github.com/{REPO}/issues/{number}"
        LAST.pop("error", None)
        NEXT_SEND[title] = time.monotonic() + 300
        for path, _, _ in events[:200]:
            path.unlink(missing_ok=True)


def watch():
    while True:
        try:
            deliver()
        except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError,
                subprocess.SubprocessError):
            LAST["error"] = "Report delivery delayed. Retrying in five minutes."
            time.sleep(300)
        else:
            time.sleep(10)
