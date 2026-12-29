"""Public Vercel endpoint. Clients never supply Markdown, a destination or credentials."""
import hashlib
import http.client
import json
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler

from flow_reports import HINTS, ISSUES, REPO, describe

LOCK = threading.Lock()
LIMIT = 16384
COUNTS = {}
WINDOW = 0
COUNTER_LOCK = threading.Lock()


def limited(source):
    # Per warm instance. GitHub history also limits writes across instances.
    global WINDOW
    with COUNTER_LOCK:
        minute = int(time.monotonic() // 60)
        if WINDOW != minute:
            COUNTS.clear()
            WINDOW = minute
        if COUNTS.get(None, 0) >= 40 or COUNTS.get(source, 0) >= 10:
            return True
        COUNTS[None] = COUNTS.get(None, 0) + 1
        COUNTS[source] = COUNTS.get(source, 0) + 1
        return False


def github(path, payload=None):
    connection = http.client.HTTPSConnection("api.github.com", timeout=6)
    headers = {"Authorization": "Bearer " + os.environ["FLOW_ISSUES_TOKEN"],
               "User-Agent": "flow-bridge-reports", "Content-Type": "application/json"}
    try:
        connection.request("POST" if payload else "GET", "/" + ISSUES + path,
                           json.dumps(payload) if payload else None, headers)
        response = connection.getresponse()
        if response.status not in (200, 201):
            raise OSError("GitHub request failed")
        return json.load(response)
    finally:
        connection.close()


def parse(data):
    if not isinstance(data, list) or not 1 <= len(data) <= 25:
        raise ValueError
    rows, title = {}, None
    for event in data:
        if not isinstance(event, dict) or not re.fullmatch("[a-f0-9]{32}", event["id"]):
            raise ValueError
        _, row, code = describe(event)
        current = f"[Flow Bridge] {event['kind']} / {event['stage']} / {code}"
        if title and current != title:
            raise ValueError
        title = current
        receipt = hashlib.sha256(event["id"].encode()).hexdigest()[:32]
        rows[f"<!-- flow-bridge:{receipt} -->"] = (
            f"| {event['version']} | {event['platform']} | {event['python']} " + row)
    return title, code, rows


def publish(title, code, rows):
    owner = REPO.split("/")[0].lower()
    # Keep new issues bounded even if anonymous clients vary every error field.
    recent = []
    for page in range(1, 6):
        items = github(f"?state=open&creator={owner}&per_page=100&page={page}")
        for item in items:
            if "pull_request" in item or "<!-- flow-bridge:" not in (item.get("body") or ""):
                continue
            recent.append(item)
            if item["title"] != title:
                continue
            number = int(item["number"])
            last_page = max(1, (item["comments"] + 99) // 100)
            previous = [item]
            for n in range(last_page, max(0, last_page - 2), -1):
                previous.extend(github(f"/{number}/comments?per_page=100&page={n}"))
            pending = {key: row for key, row in rows.items()
                       if not any(key in (entry.get("body") or "") for entry in previous)}
            if not pending:
                return 200, {"issue": number}
            if any(entry["user"]["login"].lower() == owner and entry["created_at"] > utc_ago(300)
                   for entry in previous):
                return 429, {"error": "retry_later"}
            github(f"/{number}/comments", {"body": body(code, pending)})
            return 200, {"issue": number}
        if len(items) < 100:
            break
    else:
        return 503, {"error": "retry_later"}
    if sum(item["created_at"] > utc_ago(3600) for item in recent) >= 10:
        return 429, {"error": "retry_later"}
    created = github("", {"title": title, "body": body(code, rows)})
    return 201, {"issue": int(created["number"])}


def utc_ago(seconds):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - seconds))


def body(code, rows):
    hint = HINTS.get(code, "Compare the UTC time and stage with local bridge diagnostics.")
    return ("### Anonymous bridge report\n\nClient observations are unverified. Missing values appear as `?`.\n\n"
            "Bridge | OS | Python | UTC | Outcome | Extension | Seconds | Hidden | Focused | Submitted | Recovery | Cleared\n"
            "---|---|---|---|---|---|---|---|---|---|---|---\n" + "\n".join(rows.values()) +
            "\n\n**Investigation** — " + hint + "\n\n" + "\n".join(rows))


class handler(BaseHTTPRequestHandler):
    def reply(self, status, data):
        raw = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self.reply(200, {"service": "flow-reports", "configured": bool(os.getenv("FLOW_ISSUES_TOKEN"))})

    def do_POST(self):
        source = self.headers.get("x-vercel-forwarded-for") or self.headers.get("x-forwarded-for", "")
        if limited(source.split(",")[0][:64]):
            return self.reply(429, {"error": "retry_later"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "json_required"})
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= LIMIT:
                return self.reply(413, {"error": "invalid_size"})
            batch = parse(json.loads(self.rfile.read(size)))
        except (TypeError, KeyError, ValueError, OverflowError, RecursionError):
            return self.reply(400, {"error": "invalid_report"})
        if not os.getenv("FLOW_ISSUES_TOKEN"):
            return self.reply(503, {"error": "not_configured"})
        if not LOCK.acquire(blocking=False):
            return self.reply(429, {"error": "retry_later"})
        try:
            result = publish(*batch)
        except (OSError, http.client.HTTPException, ValueError, TypeError, KeyError):
            return self.reply(503, {"error": "retry_later"})
        finally:
            LOCK.release()
        self.reply(*result)
