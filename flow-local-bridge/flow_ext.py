#!/usr/bin/env python3
"""Flow Local Bridge. Open one signed-in Flow project in All media, with the unpacked extension enabled.

  python3 flow_ext.py check                 check this Chrome profile and local tools without generating
  python3 flow_ext.py health                start the local queue if needed and show tab readiness
  python3 flow_ext.py image --jobs JOBS     [{"prompt":"...", "out":"photo.png", "max_credits":0}]
  python3 flow_ext.py video --jobs JOBS     [{"prompt":"...", "seconds":3, "first_frame":"photo.png",
                                             "out":"clip.mp4", "aspect":"16:9", "max_credits":9}]
  python3 flow_ext.py collect --jobs JOBS   recover existing media by prompt without generating
  python3 flow_ext.py music --jobs JOBS     [{"lyrics":"...", "sound":"...", "out":"song"}]
  python3 flow_ext.py pause | resume | cancel FILE...
  python3 flow_ext.py probe [--site music] [--settings | --quotes | --click NAME | --tiles | --tile TITLE |
                                             --song TITLE | --songdom]
  python3 flow_ext.py grab [--prompt] TEXT --out clip.mp4
  python3 flow_ext.py serve                 run the loopback queue in the foreground
  python3 flow_ext.py setup                 install the optional dedicated Flow Chrome profile and macOS agent
  python3 flow_ext.py chrome [URL] | --close
  python3 flow_ext.py reload [--site music] reload dedicated Chrome tabs

See README.md for account setup, options and recovery. Do not resubmit a needs_review job without checking Flow.
"""
import base64, hashlib, json, os, shutil, socket, subprocess, sys, threading, time, urllib.error, urllib.parse
import urllib.request, uuid, re, tempfile, plistlib, math
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import flow_reports as reports

PORT = 18961
OMNI_DEFAULT_RESOLUTION = "360p"
# Local scheduling limits. Flow can throttle earlier, especially on zero-credit models.
MAX_RENDERING = 8
MAX_VIDEOS = 5
MIN_GAP = 6
VIDEO_GAP = 10
PROMPT_QUOTES = str.maketrans("“”„«»‘’", '"'*5 + "'"*2)
PENDING_MAX = 30 * 60  # a submitted clip no finished video matched in this long is reported needs_review ...
LATE_MAX = 3 * 3600  # ... and still saved to its out if its video turns up this long after its Generate
RECOVER_MAX = 10 * 60  # `collect`: how long the collector looks for an already-made video
TAB_LIVE = 60  # a tab that has not polled or sent its heartbeat for this long is gone (its role passes on)
TAB_GONE = 5 * 60  # ... and its half-prepared job goes back in line (a throttled tab can be a minute late)
COLLECT_CMDS = ("tiles", "tile:", "grab:", "grabp:")  # probe commands the collecting tab answers
HERE = Path(__file__).resolve().parent
EXT = HERE / "extension"
EXT_VERSION = reports.VERSION
RELEASE = HERE / "bridge-release.json"
UPDATE_LOCK = HERE / ".flow" / "updating"
STARTED_RELEASE = RELEASE.read_bytes() if RELEASE.is_file() else None
GIT_RELEASE = HERE / ".flow" / "git-release"
STARTED_GIT_RELEASE = GIT_RELEASE.read_bytes() if GIT_RELEASE.is_file() else None
LOCK = threading.Lock()
JOBS, ORDER = {}, []
SITES = ("video", "music")  # flow.google.com (Flow video) and www.flowmusic.app (Flow Music); a tab polls as its site
STATE = {"paused": None, "tabs": {s: {} for s in SITES},  # site -> tab id -> its last state, "seen", "first"
         "probe_wanted": {s: None for s in SITES}, "probe": None, "log": [], "declines": []}
CDP_PORT = 9333  # the Flow Chrome's DevTools port: the watchdog opens, reloads and closes it through it
PROFILE = Path.home() / ".flow-chrome"  # the Flow Chrome's own profile (signed in, the extension loaded once)
CHROME = "/Applications/Google Chrome.app"
CHROME_FLAGS = ("--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows",
                "--disable-renderer-backgrounding", "--no-first-run", "--no-default-browser-check")
LOG_FILE = (Path.home() / "Library/Logs/flow-ext/queue.log"
            if sys.platform == "darwin" else PROFILE / "queue.log")
DEAD_RELOAD_GAP = 180  # the watchdog reloads a site's silent tabs at most this often
SITE_HOSTS = {"video": "flow.google.com", "music": "www.flowmusic.app"}
IDLE_CLOSE = 30 * 60  # the watchdog closes the Flow Chrome after this long without work
LAST_URLS = HERE / "last_urls.json"  # the last Flow project / Flow Music page per site: where the Flow Chrome opens
QUEUE_FILE = HERE / "queue_state.json"  # the jobs, saved every 5 s: a restart of the queue picks them up again
DEFAULT_URLS = {"video": "https://flow.google.com/", "music": "https://www.flowmusic.app/"}
WATCH = {"caffeinate": None, "reloaded": {s: 0.0 for s in SITES}, "busy_at": time.time(), "chrome_since": None}


def query(path, key, default):
    return urllib.parse.parse_qs(urllib.parse.urlparse(path).query).get(key, [default])[0]


def site_of(path):
    site = query(path, "site", "video")
    return site if site in SITES else "video"


def live_tabs(site):
    """(tab id, state) of the tabs polling now, the first opened first."""
    now = time.time()
    return sorted(((t, s) for t, s in STATE["tabs"][site].items() if now - s["seen"] < TAB_LIVE),
                  key=lambda x: x[1]["first"])


def role_of(site, tab):
    """generator / collector when two Flow project tabs poll, both when one does, spare for a third."""
    project = STATE["tabs"][site].get(tab, {}).get("project")
    tabs = [t for t, s in live_tabs(site) if s.get("project") == project and (s.get("grid") or s.get("busy"))]
    if site == "music" or len(tabs) < 2 or tab not in tabs:
        return "both"
    return {tabs[0]: "generator", tabs[1]: "collector"}.get(tab, "spare")


def awaiting(job, now):
    """A video job whose clip has been asked for and not saved yet: the collector looks for it."""
    if job["site"] != "video":
        return False
    if job["status"] == "submitted":
        return True
    return job["status"] == "needs_review" and job.get("late") and now - job["at"] < LATE_MAX \
        and not Path(job["out"]).exists()


def note(msg):
    """A log line: the last 200 in health, all of them in LOG_FILE."""
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    STATE["log"] = (STATE["log"] + [line])[-200:]
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d')} {line}\n")
    except OSError:
        pass


def settle(job, status, detail):
    job["finished"] = time.time()
    job["status"], job["detail"] = status, detail
    note(f"job {job['id'][:8]}: {status} {detail[:100]}")
    if status in ("failed", "needs_review") and detail != "cancelled by hand":
        tab = STATE["tabs"][job["site"]].get(job.get("tab"), {})
        reports.record(reports.reason(job), job, tab.get("version"))


def sweep(now):
    """Declined generations given to the oldest waiting clips (by elimination, as the tab did), clips waited for
    too long reported (needs_review, still collected for LATE_MAX), and a clip whose preparing tab is gone (closed,
    reloaded, dead) put back in line: it never reached Generate, as the tab reports that at once."""
    for site in SITES:
        tabs = STATE["tabs"][site]
        for job in [JOBS[i] for i in ORDER if JOBS[i]["site"] == site and JOBS[i]["status"] == "running"]:
            tab = tabs.get(job.get("tab"), {})
            if now - tab.get("seen", 0) > TAB_GONE or (
                not tab.get("busy") and now - job.get("started", now) > TAB_LIVE
            ):
                reports.record("tab_disconnected", extension=tab.get("version"))
                job["status"] = "queued"
                note(f"job {job['id'][:8]}: its tab is gone before Generate; queued again")
    made = [JOBS[i] for i in ORDER if JOBS[i]["site"] == "video" and JOBS[i]["status"] == "submitted"
            and not JOBS[i].get("recover")]
    if not made:
        STATE["declines"].clear()
    while STATE["declines"] and made and len(STATE["declines"]) >= len(made):
        settle(made.pop(0), "failed", "Flow declined this generation: " + STATE["declines"].pop(0))
    for job in [JOBS[i] for i in ORDER if JOBS[i]["site"] == "video" and JOBS[i]["status"] == "submitted"]:
        if job.get("recover"):
            if now - job["at"] > RECOVER_MAX:
                settle(job, "needs_review", "no finished media in this project matched the prompt")
        elif now - job["at"] > PENDING_MAX:
            if STATE["declines"]:
                settle(job, "failed", "Flow declined this generation: " + STATE["declines"].pop(0))
            else:
                job["late"] = True
                settle(job, "needs_review", f"no finished media in {PENDING_MAX // 60} min; it is still saved to this "
                                            f"file if Flow finishes it within {LATE_MAX // 3600} h of its Generate")


TAB_ISSUES = {
    "all_media": "Select All media in the Flow sidebar, then check again.",
    "draft": "Save or clear the existing Flow prompt and attached media, then check again.",
    "composer_missing": "Open All media and wait for the Flow prompt and Generate button.",
    "occluded": "Close the menu or dialog covering Generate in Flow.",
    "offscreen": "Resize the Flow window so Generate fits in the viewport.",
}


def job_counts():
    return {status: sum(j["status"] == status for j in JOBS.values())
            for status in ("queued", "running", "submitted", "ok", "failed", "needs_review")}


def concurrency():
    active = {"image": 0, "video": 0}
    for j in JOBS.values():
        if j["site"] == "video" and not j.get("recover") and j["status"] in ("running", "submitted"):
            active[j["spec"]["kind"]] += 1
    return {"active": active, "total_limit": MAX_RENDERING, "video_limit": MAX_VIDEOS,
            "min_gap_s": MIN_GAP, "video_gap_s": VIDEO_GAP}


def next_job(mine, site, project, now):
    # One composer at a time. While waiting for a slot the same tab can collect completed jobs.
    if any(j["status"] == "running" for j in mine):
        return None
    queued = (j for j in mine if j["status"] == "queued" and j.get("project") == project)
    if site == "music":
        return None if any(j["status"] == "submitted" for j in mine) else next(queued, None)
    active = concurrency()["active"]
    if sum(active.values()) >= MAX_RENDERING:
        return None
    video_full = active["video"] >= MAX_VIDEOS
    # Persisted submission times cover restarts, tab handoffs and already finished jobs.
    for j in mine:
        if "at" not in j or j.get("recover"):
            continue
        age = now - j["at"]
        if age < MIN_GAP:
            return None
        if j["spec"]["kind"] == "video" and age < VIDEO_GAP:
            video_full = True
    return next((j for j in queued if not video_full or j["spec"]["kind"] == "image"), None)


def diagnostics():
    """Allowlisted support snapshot. Never export arbitrary page text, paths, prompts or raw log lines."""
    now = time.time()
    tabs = []
    for site in SITES:
        for tab, state in live_tabs(site):
            version = str(state.get("version", ""))
            tabs.append({"site": site, "role": role_of(site, tab), "polled_s": round(now - state["seen"], 1),
                         "extension": version if re.fullmatch(r"\d{1,5}\.\d{1,5}\.\d{1,5}", version) else None,
                         "issue": state.get("issue"),
                         **{k: bool(state.get(k)) for k in ("grid", "busy", "ready", "hidden", "focused", "interruption")}})
    recent = []
    for jid in reversed(ORDER[-25:]):
        job = JOBS[jid]
        item = {"id": jid[:8], "kind": job["spec"]["kind"], "status": job["status"]}
        for key in ("hidden", "focused", "stage", "reason", "cleared"):
            if key in job:
                item[key] = job[key]
        if "started" in job:
            item["started_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(job["started"]))
            if "finished" in job or job["status"] in ("running", "submitted"):
                item["elapsed_s"] = round(job.get("finished", now) - job["started"], 1)
        if "at" in job:
            item["recover" if job.get("recover") else "marked_submitted"] = True
        if job["status"] in ("failed", "needs_review") and "reason" not in item:
            item["reason"] = reports.reason(job)
        recent.append(item)
    last_check = HERE / ".flow" / "update-check"
    return {"bridge": EXT_VERSION, "platform": sys.platform, "paused": bool(STATE["paused"]),
            "project_startup": bool(project_id(last_url("startup"))), "opening_project": bool(pending_project()),
            "github_reports": reports.status(),
            "auto_update": STARTED_RELEASE is not None and not (HERE / ".flow" / "no-auto-update").exists()
                           and os.environ.get("UV_OFFLINE") != "1",
            "last_check_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(last_check.stat().st_mtime))
                              if last_check.is_file() else None,
            "captured_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
            "tabs": tabs, "recent": recent, "counts": job_counts(), "concurrency": concurrency()}


def public(job):
    return {k: job[k] for k in ("id", "out", "status", "detail")}


def cdp_send(ws_url, method):
    """One DevTools command to a page over its WebSocket (a minimal client: the upgrade, one masked text frame)."""
    u = urllib.parse.urlparse(ws_url)
    with socket.create_connection((u.hostname, u.port), timeout=5) as s:
        key = base64.b64encode(os.urandom(16)).decode()
        s.sendall(f"GET {u.path} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\nUpgrade: websocket\r\n"
                  f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        if b" 101 " not in s.recv(4096).split(b"\r\n", 1)[0]:
            raise OSError("DevTools refused the WebSocket")
        payload, mask = json.dumps({"id": 1, "method": method}).encode(), os.urandom(4)
        n = len(payload)
        head = bytes([0x81, 0x80 | n]) if n < 126 else bytes([0x81, 0x80 | 126]) + n.to_bytes(2, "big")
        s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))
        s.recv(4096)  # the command's reply


def cdp_get(path):
    with urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}{path}", timeout=3) as r:
        return json.load(r)


def chrome_running():
    try:
        cdp_get("/json/version")
        return True
    except OSError:
        return False


def last_url(site):
    try:
        return json.loads(LAST_URLS.read_text()).get(site) or DEFAULT_URLS.get(site)
    except (OSError, ValueError, AttributeError):
        return DEFAULT_URLS.get(site)


def remember_url(site, url):
    try:
        urls = json.loads(LAST_URLS.read_text())
    except (OSError, ValueError):
        urls = {}
    if not isinstance(urls, dict):
        urls = {}
    if urls.get(site) != url:
        tmp = LAST_URLS.with_suffix(".tmp")
        tmp.write_text(json.dumps({**urls, site: url}, indent=1) + "\n")
        tmp.replace(LAST_URLS)


def project_id(url):
    if isinstance(url, str):
        match = re.fullmatch(r"https://flow\.google\.com/project/([\w-]{1,128})/?(?:[?#].*)?", url, re.ASCII)
        if match:
            return match[1]


def project_start(mode):
    """The configured project stays pinned even when a different project is visited."""
    project = project_id(last_url("startup"))
    if mode == "off":
        remember_url("startup", None)
        WATCH.pop("launch", None)
        return {"enabled": False}
    if mode not in ("start", "status"):
        if mode == "on":
            projects = {t["project"] for _, t in live_tabs("video") if t.get("project")}
            if len(projects) > 1:
                raise ValueError("Open only one project or supply the exact project URL.")
            mode = DEFAULT_URLS["video"] + "project/" + projects.pop() if projects else last_url("video")
        project = project_id(mode)
        if not project:
            raise ValueError("Open a Flow project first or supply its https://flow.google.com/project/... URL.")
        remember_url("startup", DEFAULT_URLS["video"] + "project/" + project)
        WATCH.pop("launch", None)
    if project and mode == "start" and not STATE["paused"]:
        current = WATCH.get("launch", {})
        if current.get("project") != project or current["until"] < time.monotonic():
            WATCH["launch"] = {"project": project, "until": time.monotonic() + 120}
    return {"enabled": bool(project)}


def pending_project():
    launch = WATCH.get("launch")
    if launch and not STATE["paused"] and launch["until"] >= time.monotonic():
        return launch["project"]


def _find_chrome_win_or_linux():
    if os.name == "nt":
        for cand in (
            shutil.which("chrome"),
            os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
        ):
            if cand and Path(cand).is_file():
                return str(cand)
        raise FileNotFoundError("Google Chrome not found; install Google Chrome first")
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    raise FileNotFoundError("Google Chrome not found")


def open_site(site, url=None, background=False):
    """Open the site's windows in the Flow Chrome (its own profile, throttling off, DevTools on CDP_PORT), starting it
    when it is not running: two for video (generator, collector), one for music. The URL opened."""
    url = url or last_url(site)
    PROFILE.mkdir(parents=True, exist_ok=True)
    if sys.platform == "darwin":
        args = ["open", "-gna" if background else "-na", CHROME, "--args", f"--user-data-dir={PROFILE}", f"--remote-debugging-port={CDP_PORT}",
                *CHROME_FLAGS, "--new-window", url]
        for n in range(2 if site == "video" else 1):
            if n:
                time.sleep(4)  # the second window goes to the instance the first started
            subprocess.run(args, check=True)
    else:
        exe = _find_chrome_win_or_linux()
        args = [exe, f"--user-data-dir={PROFILE}", f"--remote-debugging-port={CDP_PORT}",
                *CHROME_FLAGS, "--new-window", url]
        if background:
            args.insert(-1, "--start-minimized")
        for n in range(2 if site == "video" else 1):
            if n:
                time.sleep(4)
            subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return url


def close_chrome():
    """Quit the Flow Chrome the way its own Quit does: its profile (sign-in, the extension) is kept."""
    cdp_send(cdp_get("/json/version")["webSocketDebuggerUrl"], "Browser.close")


def wake_tabs(site, background=False):
    """Bring a site's silent tabs back: reload them in the Flow Chrome, or open them there (starting it) when it has
    none. The result as one line."""
    host = SITE_HOSTS[site]
    try:
        pages = [t for t in cdp_get("/json/list")
                 if t.get("type") == "page" and urllib.parse.urlparse(t.get("url", "")).hostname == host]
    except OSError:
        return f"started the Flow Chrome on {open_site(site, background=background)}"
    if not pages:
        return f"opened {open_site(site, background=background)} in the Flow Chrome"
    for t in pages:
        cdp_send(t["webSocketDebuggerUrl"], "Page.reload")
    return (f"reloaded {len(pages)} {site} tab(s) in the Flow Chrome (if they stay silent: is the Flow Chrome "
            f"signed in, with the extension loaded?)")


FFMPEG = (shutil.which("ffmpeg")
          or ("/opt/homebrew/bin/ffmpeg" if Path("/opt/homebrew/bin/ffmpeg").is_file()
              else "/usr/local/bin/ffmpeg" if Path("/usr/local/bin/ffmpeg").is_file() else "ffmpeg"))
try:
    from imageio_ffmpeg import get_ffmpeg_exe
    BUNDLED_FFMPEG = get_ffmpeg_exe()
except (ImportError, RuntimeError):
    BUNDLED_FFMPEG = FFMPEG  # Standalone CLI with system FFmpeg.
if FFMPEG == "ffmpeg":
    FFMPEG = BUNDLED_FFMPEG
MATCH_OK = 0.85  # a clip's opening frame must match its start image at least this well (right clips: 0.93-1.00)
PRINTS = {}  # start image -> (mtime, print): start images do not change while their jobs wait


def frame_print(path, video):
    """A 24x42 grey thumbnail of an image or of a video's opening frame, brightness and contrast normalised: two
    prints' dot product is their match, 1.0 identical. None when ffmpeg cannot read the file."""
    w, h = 24, 42
    r = subprocess.run([FFMPEG, "-v", "error", *(["-ss", "0.05"] if video else []), "-i", str(path), "-frames:v", "1",
                        "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},format=gray",
                        "-f", "rawvideo", "-"], capture_output=True)
    if len(r.stdout) < w * h:
        return None
    v = list(r.stdout[:w * h])
    mean = sum(v) / len(v)
    v = [x - mean for x in v]
    norm = sum(x * x for x in v) ** .5 or 1
    return [x / norm for x in v]


def check_clip(job, clip):
    """Whose clip is this download? A Flow clip opens on its start image: the clip's opening frame against the start
    images of this job and of every other video job still waiting. (the job it is, its match, this job's match), or
    None when it cannot be told (no start image, unreadable files)."""
    shot = frame_print(clip, True)
    if shot is None:
        raise ValueError("cannot decode the downloaded video")
    if not job.get("frame"):
        return None
    rivals = [j for j in (JOBS[i] for i in ORDER) if j is not job and j["site"] == "video"
              and j.get("project") == job.get("project") and awaiting(j, time.time()) and j.get("frame")]
    scores = []
    for j in [job, *rivals]:
        path = j["frame"]
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            continue
        if PRINTS.get(path, (None,))[0] != mtime:
            PRINTS[path] = (mtime, frame_print(path, False))
        start = PRINTS[path][1]
        if start is not None:
            scores.append((sum(a * b for a, b in zip(shot, start)), j))
    if not scores or scores[0][1] is not job:
        raise ValueError("cannot verify the original start frame")
    best, owner = max(scores, key=lambda s: s[0])
    return owner, best, scores[0][0]


def save_queue():
    """Write the jobs (and pause, declines) to QUEUE_FILE when they changed; the caller holds LOCK."""
    keep = [i for i in ORDER[:-1000] if JOBS[i]["status"] in ("queued", "running", "submitted")
            or awaiting(JOBS[i], time.time())] + ORDER[-1000:]
    text = json.dumps({"jobs": {i: JOBS[i] for i in keep}, "order": keep,
                       "paused": STATE["paused"], "declines": STATE["declines"]}, ensure_ascii=False)
    if text != WATCH.get("saved"):
        tmp = QUEUE_FILE.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(QUEUE_FILE)
        WATCH["saved"] = text


def load_queue():
    """The jobs of the last run. A job a tab was preparing may have reached Generate: it is waited for as
    submitted (the collector matches its video by prompt), never queued again (that could pay for it twice)."""
    try:
        saved = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return
    JOBS.update(saved["jobs"])
    ORDER[:] = saved["order"]
    STATE["paused"], STATE["declines"] = saved.get("paused"), saved.get("declines", [])
    resumed = [j for j in JOBS.values() if j["status"] == "running"]
    for job in resumed:
        job["status"], job["at"] = "submitted", time.time()
    for job in JOBS.values():
        if job["status"] in ("queued", "submitted") and (
            (job["site"] == "video" and not job.get("project")) or
            (job["site"] == "music" and job["status"] == "submitted")
        ):
            settle(job, "needs_review", "check Flow before retrying this job from an earlier session")
    live = sum(j["status"] in ("queued", "submitted") for j in JOBS.values())
    note(f"picked up {live} unfinished job(s) from the last run" + (f" ({len(resumed)} being prepared at the "
                                                                    f"restart: waited for as submitted)" if resumed else ""))


def watchdog():
    """Keep the system awake during jobs. Recover silent dedicated tabs and close idle Flow Chrome."""
    while True:
        time.sleep(5)
        now = time.time()
        with LOCK:
            busy = {s: any(JOBS[i]["site"] == s and JOBS[i]["status"] in ("queued", "running", "submitted")
                           for i in ORDER) for s in SITES}
            dedicated = (PROFILE / "Local State").is_file()
            silent = [s for s in SITES if dedicated and busy[s] and not STATE["paused"] and not live_tabs(s)
                      and now - WATCH["reloaded"][s] > DEAD_RELOAD_GAP]
            for s in silent:
                WATCH["reloaded"][s] = now
            sweep(now)
            save_queue()
            if any(busy.values()) or any(awaiting(JOBS[i], now) for i in ORDER) or STATE["paused"] or \
                    any(t.get("busy") for s in SITES for _, t in live_tabs(s)):
                WATCH["busy_at"] = now
        awake = WATCH["caffeinate"]
        caff_bin = shutil.which("caffeinate") if sys.platform == "darwin" else None
        if caff_bin and any(busy.values()) and (awake is None or awake.poll() is not None):
            WATCH["caffeinate"] = subprocess.Popen([caff_bin, "-i", "-w", str(os.getpid())])
        elif not any(busy.values()) and awake is not None:
            awake.terminate()
            awake.wait(timeout=5)
            WATCH["caffeinate"] = None
        running = dedicated and chrome_running()
        WATCH["chrome_since"] = (WATCH["chrome_since"] or now) if running else None
        for s in silent:
            try:
                msg = wake_tabs(s, background=True)
            except (OSError, subprocess.CalledProcessError) as e:
                reports.record("watchdog")
                msg = f"could not open or reload them: {e}"
            with LOCK:
                note(f"watchdog: no {s} tab polling with work queued; {msg}")
        if running and not silent and now - max(WATCH["busy_at"], WATCH["chrome_since"]) > IDLE_CLOSE:
            try:
                close_chrome()
                msg = f"closed the Flow Chrome after {IDLE_CLOSE // 60} min without work"
            except OSError as e:
                reports.record("watchdog")
                msg = f"could not close the Flow Chrome: {e}"
            WATCH["chrome_since"] = None
            with LOCK:
                note(f"watchdog: {msg}")


def image_format(path):
    with path.open("rb") as f:
        head = f.read(12)
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if head.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if head[:4] == b"RIFF" and head[8:] == b"WEBP":
        return ".webp"
    raise ValueError(f"{path.name} is not a PNG, JPEG or WebP image")


def save_media(src, dst, image=False, crop_to=None):
    """Publish a complete file exclusively. Leave the Chrome download intact on failure."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent) as folder:
        tmp = Path(folder) / dst.name
        if image and image_format(src) == dst.suffix.lower().replace(".jpeg", ".jpg") and not crop_to:
            if frame_print(src, False) is None:
                raise ValueError("could not decode the downloaded image")
            shutil.copyfile(src, tmp)
        elif image:
            filters = []
            if crop_to:
                w, h = map(int, crop_to.split(":"))
                divisor = math.gcd(w, h)
                w, h = w // divisor, h // divisor
                scale = f"floor(min(iw/{w},ih/{h}))"
                filters = ["-vf", f"format=rgba,crop='{w}*{scale}':'{h}*{scale}':exact=1,setsar=1"]
            # Some system FFmpeg builds can read WebP but cannot encode it.
            encoder = BUNDLED_FFMPEG if dst.suffix.lower() == ".webp" else FFMPEG
            result = subprocess.run([encoder, "-v", "error", "-xerror", "-i", str(src), "-frames:v", "1",
                                     *filters, "-update", "1", str(tmp)], capture_output=True)
            if result.returncode or not tmp.exists():
                if b"Encoder not found" in result.stderr:
                    raise ValueError(f"FFmpeg cannot encode {dst.suffix}. Recover from History as PNG.")
                if crop_to:
                    raise ValueError(f"could not crop to {crop_to} at source size. Recover the original from Flow History")
                raise ValueError("could not decode or convert the downloaded image")
        else:
            shutil.copyfile(src, tmp)
        os.link(tmp, dst)


def save_result(job, data):
    if job["site"] == "music":
        saved = []
        for n, src in enumerate(map(Path, data["downloads"]), 1):
            if src.stat().st_size < 20000 or src.suffix.lower() != ".wav":
                raise ValueError(f"invalid song download: {src.name}")
            dst = Path(f"{job['out']}_{n}.wav")
            save_media(src, dst)
            saved.append(str(dst))
        if not saved:
            raise ValueError("no songs downloaded")
        return "ok", " | ".join(saved)

    with tempfile.TemporaryDirectory() as folder:
        if "data" in data:
            src = Path(folder) / "original"
            src.write_bytes(base64.b64decode(data["data"], validate=True))
        else:
            src = Path(data["download"])
        if job["spec"]["kind"] == "image":
            save_media(src, job["out"], image=True, crop_to=job.get("crop_to"))
            return "ok", ""
        with src.open("rb") as f:
            if f.read(8)[4:] != b"ftyp":
                raise ValueError("the download is not an MP4")
        verdict = check_clip(job, src)
        if verdict:
            owner, best, own = verdict
            if best < MATCH_OK:
                aside = Path(job["out"]).with_suffix(".unverified.mp4")
                save_media(src, aside)
                return "needs_review", f"start image mismatch ({own:.2f}), kept aside as {aside.name}"
            if owner is not job:
                save_media(src, owner["out"])
                settle(owner, "ok", f"start image match {best:.2f}")
                return "needs_review", f"clip matched another job and was saved as {Path(owner['out']).name}"
        save_media(src, job["out"])
        return "ok", f"start image match {own:.2f}" if verdict else ""


def make_job(spec, project):
    if not isinstance(spec, dict):
        raise ValueError("each job must be a JSON object")

    def required(key):
        v = spec.get(key)
        if not isinstance(v, str) or not v.strip() or "\0" in v:
            raise ValueError(f"missing or invalid {key}")
        return v.strip()

    kind = spec.get("kind", "video")
    out = Path(required("out"))
    if not out.is_absolute() or out.exists() or out.is_symlink():
        raise ValueError("out must be an unused absolute path")
    parent = next((d for d in out.parents if d.exists()), None)
    if not parent or not parent.is_dir() or not os.access(parent, os.W_OK):
        raise ValueError("output folder is not writable")
    job = {"id": uuid.uuid4().hex, "site": "music" if kind == "music" else "video", "out": str(out),
           "status": "queued", "detail": ""}
    if kind == "music":
        job["spec"] = {"kind": kind, "lyrics": required("lyrics"), "sound": required("sound")}
        return job
    if kind not in ("image", "video"):
        raise ValueError("unknown job kind")
    if out.suffix.lower() not in ((".png", ".jpg", ".jpeg", ".webp") if kind == "image" else (".mp4",)):
        raise ValueError("use an image extension for images and .mp4 for videos")
    job["project"] = project
    settings = job["spec"] = {"kind": kind, "prompt": required("prompt")}
    if kind == "video" and "first_frame" in spec:
        frame = Path(required("first_frame"))
        if not frame.is_absolute() or not frame.is_file() or frame.stat().st_size > 20 * 1024 * 1024:
            raise ValueError("first_frame must be an absolute path to an image up to 20 MiB")
        ext = image_format(frame)
        job["frame"] = str(frame)
        settings["frame_name"] = hashlib.sha256(frame.read_bytes()).hexdigest() + ext
    if spec.get("recover"):
        job.update(status="submitted", at=time.time(), recover=True)
        return job
    credits = spec.get("max_credits", 0 if kind == "image" else 20)
    if type(credits) is not int or credits < 0:
        raise ValueError("max_credits must be a nonnegative integer")
    aspect = spec.get("aspect", "16:9" if kind == "image" else "9:16")
    if not isinstance(aspect, str) or not re.fullmatch(r"[1-9]\d?:[1-9]\d?", aspect):
        raise ValueError("invalid aspect ratio")
    settings.update(max_credits=credits, aspect=aspect)
    if kind == "image" and "model" in spec:
        model = required("model")
        if len(model) > 100 or not model.isprintable() or not any(c.isalnum() for c in model):
            raise ValueError("use the image model name shown in Flow")
        settings["model"] = model
    if "crop_to" in spec:
        if kind != "image" or not re.fullmatch(r"[1-9][0-9]{0,3}:[1-9][0-9]{0,3}", required("crop_to")):
            raise ValueError("crop_to needs an image and a width:height ratio such as 191:100")
        job["crop_to"] = required("crop_to")
    if kind == "video":
        model = spec.get("model", "omni-1.2-flash")
        seconds = spec.get("seconds")
        if model == "veo-3.1-lite-low":
            if type(seconds) is not int or seconds not in (4, 6, 8) or spec.get("resolution", "auto") != "auto":
                raise ValueError("Veo 3.1 Lite needs 4, 6 or 8 seconds and automatic resolution")
            if aspect not in ("9:16", "16:9"):
                raise ValueError("Veo requires portrait or landscape")
            settings.update(model=model, seconds=seconds, resolution="auto")
            return job
        if model != "omni-1.2-flash":
            raise ValueError("unsupported video model")
        res = spec.get("resolution", OMNI_DEFAULT_RESOLUTION)
        if type(seconds) is not int or not 3 <= seconds <= 15 or res not in ("360p", "720p", "1080p"):
            raise ValueError("expected 3–15 whole seconds and 360p, 720p or 1080p resolution")
        settings.update(seconds=seconds, resolution=res)
    return job


def release_changed():
    if STARTED_RELEASE is not None:
        return RELEASE.read_bytes() != STARTED_RELEASE
    return GIT_RELEASE.is_file() and GIT_RELEASE.read_bytes() != STARTED_GIT_RELEASE


def enqueue(specs):
    if UPDATE_LOCK.exists() or release_changed():
        raise ValueError("Bridge update in progress. Run Start again when it finishes.")
    if not isinstance(specs, list) or not specs:
        raise ValueError("jobs must be a nonempty array")
    projects = {s["project"] for _, s in live_tabs("video") if s.get("project") and (s.get("grid") or s.get("busy"))}
    project = next(iter(projects)) if len(projects) == 1 else None
    jobs = [make_job(spec, project) for spec in specs]
    if any(j["site"] == "video" for j in jobs):
        pinned = project_id(last_url("startup"))
        if pinned and pinned != project:
            raise ValueError("Open the saved Flow project or run flow project off before switching.")
        if any(j["site"] == "video" and j.get("project") != project and
               (j["status"] in ("queued", "running") or awaiting(j, time.time())) for j in JOBS.values()):
            raise ValueError("finish or cancel jobs in the previous project before switching")
        if not project or not any(s.get("ready") or s.get("busy") for _, s in live_tabs("video")
                                  if s.get("project") == project):
            raise ValueError("Open All media in exactly one signed-in Flow project, finish onboarding and reload the tab.")
        if not shutil.which(FFMPEG):
            raise ValueError("install ffmpeg before generating media")
    prompts, outs = set(), set()
    active = [j for j in JOBS.values() if j["status"] in ("queued", "running", "submitted") or awaiting(j, time.time())]
    for j in active + jobs:
        if j["out"] in outs:
            raise ValueError("duplicate output path")
        outs.add(j["out"])
        if j["site"] == "video":
            # Use the same quote and whitespace normalization as the History collector.
            key = " ".join(j["spec"]["prompt"].lower().split()).translate(PROMPT_QUOTES)
            if key in prompts:
                raise ValueError("duplicate active prompt")
            prompts.add(key)
    ids = [j["id"] for j in jobs]
    JOBS.update(zip(ids, jobs))
    ORDER.extend(ids)
    try:
        save_queue()
    except OSError:
        del ORDER[-len(ids):]
        for jid in ids:
            del JOBS[jid]
        raise
    return ids


class QueueServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            reports.record("queue")
        super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, obj, code=200, raw=None, ctype="application/json"):
        body = raw if raw is not None else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        origin = self.headers.get("Origin")
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}" or (
            origin and not (self.path.startswith("/ext/") and re.fullmatch(r"chrome-extension://[a-p]{32}", origin))
        ) or (self.command == "POST" and self.headers.get_content_type() != "application/json"):
            self.reply({"detail": "local JSON clients and the Chrome extension only"}, 403)
            return False
        return True

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        limit = 56 if self.path.startswith("/ext/result/") else 4
        if not 0 <= n <= limit * 1024 * 1024:
            raise ValueError("invalid body length")
        data = json.loads(self.rfile.read(n)) if n else {}
        if not isinstance(data, dict) and not (self.path == "/ext/probe" and isinstance(data, list)):
            raise ValueError("expected a JSON object")
        return data

    def do_GET(self):
        if not self.allowed():
            return
        p = urllib.parse.urlparse(self.path).path
        with LOCK:
            if p == "/ext/poll":
                site, tab, now = site_of(self.path), query(self.path, "tab", "0"), time.time()
                sweep(now)
                role = role_of(site, tab)
                state = STATE["tabs"][site].get(tab, {})
                project = state.get("project")
                if site == "video" and not state.get("grid"):
                    return self.reply({})
                cmd = STATE["probe_wanted"][site]
                if cmd and role in ("both", "collector" if cmd.startswith(COLLECT_CMDS) else "generator"):
                    STATE["probe_wanted"][site] = None
                else:
                    cmd = None
                if (site == "video" and project and project == pending_project() and not cmd and
                        not state.get("busy") and not state.get("interruption")):
                    if state.get("issue") == "all_media" and not WATCH["launch"].get("clicked"):
                        cmd = "all-media"
                        WATCH["launch"]["clicked"] = True
                    elif state.get("ready"):
                        WATCH.pop("launch", None)
                job = None
                mine = [JOBS[i] for i in ORDER if JOBS[i]["site"] == site]
                if not cmd and role in ("both", "generator") and not STATE["paused"] and state.get("ready"):
                    job = next_job(mine, site, project, now)
                    if job and job["spec"]["kind"] == "image" and job["spec"].get("model") and not state.get("imageModel"):
                        settle(job, "failed", "Reload the updated extension and refresh Flow to choose an image model.")
                        save_queue()
                        job = None
                    if job:
                        job.update(status="running", tab=tab, started=now,
                                   hidden=state.get("hidden") is True, focused=state.get("focused") is True)
                        save_queue()
                want = [{"id": j["id"], "kind": j["spec"]["kind"], "prompt": j["spec"]["prompt"], "age": round(now - j["at"]),
                         "deep": bool(j.get("late") or j.get("recover"))}
                        for j in mine if awaiting(j, now) and j.get("project") == project] if role in ("both", "collector") else []
                return self.reply({"cmd": cmd, "role": role, "want": want,
                                   "job": job and {"id": job["id"], "project": project, "paced": True, **job["spec"]}})
            if p.startswith("/ext/frame/"):
                job = JOBS.get(p.rsplit("/", 1)[1])
                if not job:
                    return self.reply({"detail": "unknown job"}, 404)
                if not job.get("frame") or job["status"] != "running":
                    return self.reply({"detail": "no active frame"}, 409)
                try:
                    raw = Path(job["frame"]).read_bytes()
                except OSError as e:
                    return self.reply({"detail": str(e)}, 400)
                if not job["spec"]["frame_name"].startswith(hashlib.sha256(raw).hexdigest()):
                    return self.reply({"detail": "first_frame changed after queueing"}, 409)
                return self.reply(None, raw=raw, ctype="application/octet-stream")
            if p == "/api/diagnostics":
                return self.reply(diagnostics())
            if p == "/api/health":
                now = time.time()
                pinned = project_id(last_url("startup"))
                keys = ("url", "version", "project", "grid", "ready", "busy", "hidden", "focused", "issue", "interruption")
                tabs = {s: [{"tab": t, "role": role_of(s, t), "polled": round(now - st["seen"], 1),
                             **{k: st.get(k) for k in keys}} for t, st in live_tabs(s)] for s in SITES}
                active = [JOBS[i] for i in ORDER if JOBS[i]["status"] in ("queued", "running", "submitted")]
                return self.reply({"extension": {s: bool(tabs[s]) for s in SITES}, "tabs": tabs, "image_options": True,
                                   "paused": STATE["paused"], "awake": WATCH["caffeinate"] is not None,
                                   "flow_chrome": WATCH["chrome_since"] is not None,
                                   "closes_in": round(max(0.0, IDLE_CLOSE - (now - max(WATCH["busy_at"],
                                                                                      WATCH["chrome_since"]))))
                                   if WATCH["chrome_since"] else None,
                                   "counts": job_counts(), "concurrency": concurrency(),
                                   "opening_project": bool(pending_project()),
                                   "different_project": bool(pinned and any(t["project"] and t["project"] != pinned
                                                                           for t in tabs["video"])),
                                   "active": [{"status": j["status"], "site": j["site"], "out": Path(j["out"]).name,
                                               "age": round(now - j.get("at", now))} for j in active],
                                   "jobs": [public(JOBS[i]) for i in ORDER if JOBS[i]["status"] not in ("ok",)][-10:],
                                   "log": STATE["log"][-15:]})
            if p.startswith("/api/jobs/"):
                job = JOBS.get(p.rsplit("/", 1)[1])
                return self.reply(public(job) if job else {"detail": "unknown job"}, 200 if job else 404)
            if p == "/api/probe":
                return self.reply({"probe": STATE["probe"]})
        self.reply({"detail": "not found"}, 404)

    def do_POST(self):
        if not self.allowed():
            return
        try:
            p, data = urllib.parse.urlparse(self.path).path, self.body()
        except ValueError as e:
            return self.reply({"detail": str(e)}, 400)
        if p == "/api/reload":  # outside the lock: the reload waits on Chrome
            site = data.get("site") if data.get("site") in SITES else "video"
            msg = wake_tabs(site)
            with LOCK:
                note(f"reload by hand: {msg}")
            return self.reply({"detail": msg})
        with LOCK:
            if p == "/api/project":
                try:
                    return self.reply(project_start(data.get("mode")))
                except ValueError as exc:
                    return self.reply({"detail": str(exc)}, 400)
            if p == "/ext/open":
                project = pending_project()
                if (not project or WATCH["launch"].get("claimed") or
                        any(t.get("project") or t.get("interruption") for _, t in live_tabs("video"))):
                    return self.reply({})
                WATCH["launch"]["claimed"] = True
                return self.reply({"project": project})
            if p == "/ext/state":
                site, tab, now = site_of(self.path), query(self.path, "tab", "0"), time.time()
                tabs = STATE["tabs"][site]
                if data.get("project") is not None and (
                    not isinstance(data["project"], str) or not re.fullmatch(r"[\w-]+", data["project"])
                ):
                    return self.reply({"detail": "invalid project id"}, 400)
                if data.get("url") and not str(data["url"]).startswith(f"https://{SITE_HOSTS[site]}/"):
                    return self.reply({"detail": "invalid site URL"}, 400)
                if not isinstance(data.get("issue"), str) or data["issue"] not in TAB_ISSUES:
                    data.pop("issue", None)
                tabs[tab] = {**data, "seen": now, "first": tabs.get(tab, {}).get("first", now)}
                if data.get("interruption") and any(j["site"] == site and j["status"] in ("queued", "running", "submitted")
                                                    and j.get("project") == data.get("project") for j in JOBS.values()):
                    if not STATE["paused"] and not data.get("busy"):
                        reports.record("interrupted", extension=data.get("version"))
                    STATE["paused"] = str(data["interruption"])[:300]
                # where the Flow Chrome opens next time: the project itself, not an open clip in it
                url = f"https://{SITE_HOSTS[site]}/project/{data['project']}" if site == "video" and \
                    data.get("project") else data.get("url") if site == "music" else None
                if url and STATE.get("url_" + site) != url:
                    STATE["url_" + site] = url
                    remember_url(site, url)
                for gone in [t for t, s in tabs.items() if now - s["seen"] > 3600]:
                    del tabs[gone]
                version = data.get("version")
                if (version and version != EXT_VERSION and not UPDATE_LOCK.exists() and not release_changed()
                        and not any(t.get("busy") for s in SITES for _, t in live_tabs(s))
                        and not any(j["status"] in ("queued", "running", "submitted") or awaiting(j, now)
                                    for j in JOBS.values())):
                    return self.reply({"reload": EXT_VERSION})
                return self.reply({})
            if p == "/ext/log":
                message = str(data.get("msg", ""))
                if message.startswith("Flow tab: "):
                    reports.record("tab_error")
                elif message.startswith("collector: ") and message.endswith("(try 3)"):
                    reports.record("collector")
                note(message)
                return self.reply({})
            if p == "/ext/probe":
                STATE["probe"] = data
                return self.reply({})
            if p.startswith("/ext/submitted/"):
                job = JOBS.get(p.rsplit("/", 1)[1])
                tab = query(self.path, "tab", "0")
                if not job or job["status"] != "running" or job["tab"] != tab or STATE["paused"] or (
                    job["site"] == "video" and STATE["tabs"]["video"].get(tab, {}).get("project") != job["project"]
                ):
                    return self.reply({"detail": "job cancelled, reassigned or paused"}, 409)
                if Path(job["out"]).exists():
                    return self.reply({"detail": "output appeared during preparation"}, 409)
                job["status"], job["at"] = "submitted", time.time()
                save_queue()
                return self.reply({})
            if p == "/ext/declined":  # a tile with Retry: given to a waiting clip by sweep()
                project = STATE["tabs"]["video"].get(query(self.path, "tab", "0"), {}).get("project")
                if project and any(j.get("project") == project and j["status"] == "submitted" and
                                   not j.get("recover") for j in JOBS.values()):
                    STATE["declines"].append(str(data.get("text", ""))[:200])
                return self.reply({})
            if p.startswith("/ext/result/"):
                job = JOBS.get(p.rsplit("/", 1)[1])
                if not job:
                    return self.reply({"detail": "unknown job"}, 404)
                tab = query(self.path, "tab", "0")
                if job["site"] == "video" and STATE["tabs"]["video"].get(tab, {}).get("project") != job["project"]:
                    return self.reply({"detail": "different Flow project"}, 409)
                if job["status"] not in ("running", "submitted") and not awaiting(job, time.time()):
                    note(f"job {job['id'][:8]}: ignored result for an inactive job")
                    return self.reply({})
                status, detail = data.get("status"), str(data.get("detail") or "")[:400]
                if status == "ok":
                    try:
                        status, detail = save_result(job, data)
                    except (KeyError, TypeError, OSError, ValueError) as e:
                        status, detail = "needs_review", f"download not saved: {e}"
                elif job["status"] == "submitted":
                    status = "needs_review"
                else:
                    status = "failed"
                if data.get("stage") in ("prepare", "confirm", "accept"):
                    job["stage"] = data["stage"]
                    job["cleared"] = data.get("cleared") is True
                    if data.get("reason") in reports.CHECK_ERRORS:
                        job["reason"] = data["reason"]
                if data.get("pause"):
                    STATE["paused"] = detail or "Flow interrupted the job"
                settle(job, status, detail)
                save_queue()
                return self.reply({})
            if p == "/api/jobs":
                try:
                    return self.reply({"ids": enqueue(data.get("jobs"))})
                except (OSError, ValueError) as e:
                    return self.reply({"detail": str(e)}, 400)
            if p == "/api/probe":
                site = data.get("site", "video")
                STATE["probe_wanted"][site if site in SITES else "video"], STATE["probe"] = data.get("cmd", "probe"), None
                return self.reply({})
            if p == "/api/resume":
                STATE["paused"] = None
                save_queue()
                note("queue resumed")
                return self.reply({})
            if p == "/api/pause":
                STATE["paused"] = str(data.get("reason") or "paused by hand")
                save_queue()
                note(f"queue paused: {STATE['paused']}")
                return self.reply({})
            if p == "/api/cancel":
                targets = data.get("outs", [])
                if not isinstance(targets, list) or not all(isinstance(n, str) for n in targets):
                    return self.reply({"detail": "expected a list of output paths"}, 400)
                hit = [JOBS[i] for i in ORDER if (JOBS[i]["out"] in targets or Path(JOBS[i]["out"]).name in targets)
                       and JOBS[i]["status"] in ("queued", "running", "submitted", "needs_review")]
                for job in hit:
                    settle(job, "failed", "cancelled by hand")
                save_queue()
                return self.reply({"cancelled": [Path(j["out"]).name for j in hit]})
        self.reply({"detail": "not found"}, 404)


def ensure_queue_running():
    """Start `flow_ext.py serve` detached in the background when 127.0.0.1:PORT is not serving yet."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/health", timeout=1.5) as r:
            json.load(r)
            return True
    except OSError:
        pass
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    log_fh = LOG_FILE.open("a", encoding="utf-8")
    kwargs = {"stdout": log_fh, "stderr": log_fh, "stdin": subprocess.DEVNULL}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0x00000008) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200
        )
    else:
        kwargs["start_new_session"] = True
    with log_fh:
        subprocess.Popen([sys.executable, str(HERE / "flow_ext.py"), "serve"], **kwargs)
    for _ in range(25):
        time.sleep(0.2)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/health", timeout=1.5) as r:
                json.load(r)
                return True
        except OSError:
            continue
    return False


def setup_flow():
    """One-time laptop setup: install launchd auto-start on macOS (unless already present), start the local queue,
    create queue_state.json, open Flow Chrome, and print the unpacked extension path."""
    if sys.platform == "darwin":
        agents_dir = Path.home() / "Library" / "LaunchAgents"
        plist = agents_dir / "com.flow-local-bridge.queue.plist"
        if not plist.exists():
            agents_dir.mkdir(parents=True, exist_ok=True)
            LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
            plist.write_bytes(plistlib.dumps({
                "Label": "com.flow-local-bridge.queue",
                "ProgramArguments": [str(Path(sys.executable).resolve()), str(HERE / "flow_ext.py"), "serve"],
                "RunAtLoad": True, "KeepAlive": True,
                "StandardOutPath": str(LOG_FILE), "StandardErrorPath": str(LOG_FILE),
            }))
            result = subprocess.run(["launchctl", "load", "-w", str(plist)], capture_output=True, text=True)
            if result.returncode:
                print(f"Could not enable launch at login: {result.stderr.strip()}", file=sys.stderr)

    ok = ensure_queue_running()
    if not ok:
        print(f"ERROR could not start local Flow queue on 127.0.0.1:{PORT}", file=sys.stderr)
        return 1

    url = open_site("video")
    print(f"OK    Flow queue running on 127.0.0.1:{PORT}")
    print(f"OK    Opened Flow Chrome on {url} (profile: {PROFILE})")
    print("\nComplete these 2 one-time steps in the Flow Chrome window that just opened:")
    print("  1. Sign in at https://flow.google.com/ and open All media in one project. Finish onboarding.")
    print("  2. Open chrome://extensions -> turn ON 'Developer mode' (top-right) -> click 'Load unpacked' -> select:")
    print(f"     {EXT}")
    print("\nReload the project and run `python3 flow_ext.py health`. Check tabs.video for ready: true.")
    return 0


def api(method, path, body=None):
    data_bytes = None if body is None else json.dumps(body).encode()
    for attempt in range(2):
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", method=method,
                                     data=data_bytes, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.load(r)
        except urllib.error.HTTPError:
            raise
        except OSError as e:
            retry = method == "GET" or isinstance(getattr(e, "reason", e), ConnectionRefusedError)
            if attempt == 0 and retry and ensure_queue_running():
                continue
            raise


def post_jobs(jobs):
    # Old queues ignore image model and crop fields. Never let that spend credits.
    if any(j.get("kind") == "image" and ("model" in j or "crop_to" in j) for j in jobs):
        if not api("GET", "/api/health").get("image_options"):
            raise ValueError("Restart the updated queue before requesting an image model or crop.")
    return api("POST", "/api/jobs", {"jobs": jobs})


def run_jobs(jobs_file, kind):
    """`image`/`video`/`music`: queue the jobs whose out is missing and wait; `collect`: look for their finished videos."""
    jobs = json.loads(Path(jobs_file).read_text(encoding="utf-8"))
    if not isinstance(jobs, list) or not jobs or not all(
        isinstance(j, dict) and isinstance(j.get("out"), str) and j["out"].strip() for j in jobs
    ):
        raise ValueError("expected a JSON array of jobs with output paths")
    todo = []
    for j in jobs:
        j = {**j, "out": str(Path(j["out"]).expanduser().absolute())}
        if isinstance(j.get("first_frame"), str) and j["first_frame"].strip():
            j["first_frame"] = str(Path(j["first_frame"]).expanduser().absolute())
        out = Path(j["out"])
        if out.is_dir():
            raise ValueError("out must be a file path")
        done = any(out.parent.glob(out.name + "_1.*")) if kind == "music" else out.exists()
        if done:
            print(json.dumps({"out": j["out"], "status": "skipped"}), flush=True)
        else:
            if kind == "collect":
                media = "video" if Path(j["out"]).suffix.lower() == ".mp4" else "image"
                todo.append({**j, "kind": media, "recover": True})
            else:
                todo.append({**j, "kind": kind, "recover": False})
    if not todo:
        return 0
    if kind != "music":
        for _ in range(8):
            if api("GET", "/api/health")["tabs"]["video"]:
                break
            time.sleep(0.5)
    try:
        ids = post_jobs(todo)["ids"]
    except urllib.error.HTTPError as e:  # e.g. two video jobs with one prompt
        with e:
            print(json.dumps({"refused": json.load(e).get("detail")}, ensure_ascii=False), flush=True)
        return 2
    bad, pending = 0, list(ids)
    while pending:
        time.sleep(3)
        for jid in list(pending):
            job = api("GET", f"/api/jobs/{jid}")
            if job["status"] in ("ok", "failed", "needs_review"):
                print(json.dumps({"out": job["out"], "status": job["status"], "detail": job["detail"]},
                                 ensure_ascii=False), flush=True)
                bad += job["status"] != "ok"
                pending.remove(jid)
        health = api("GET", "/api/health")
        if health["paused"]:
            print(json.dumps({"stopped": True, "detail": health["paused"]}, ensure_ascii=False), flush=True)
            return 1
    return 1 if bad else 0


def ask(cmd_name, site, seconds):
    """Send one probe command to a site's tab; its answer, or None after `seconds`."""
    api("POST", "/api/probe", {"cmd": cmd_name, "site": site})
    for _ in range(seconds):
        time.sleep(1)
        probe = api("GET", "/api/probe")["probe"]
        if probe is not None:
            return probe
    return None


def grab(title, out, by_prompt=False):
    """Download one finished video tile, by its title in the project (Flow names each one; `probe --tiles` lists them)
    or by a phrase of the prompt it was made with, and save it as `out`: a video the queue could not match to its job
    is recovered without generating it again."""
    if out.exists():
        print(json.dumps({"out": str(out), "status": "skipped"}), flush=True)
        return 0
    probe = ask(("grabp:" if by_prompt else "grab:") + title, "video", 600)
    if not probe or not probe.get("path"):
        print(json.dumps({"out": str(out), "status": "failed",
                          "detail": (probe or {}).get("error", "no answer from the Flow tab")}, ensure_ascii=False))
        return 1
    src = Path(probe["path"])
    with src.open("rb") as f:
        header = f.read(8)
    if header[4:8] != b"ftyp":
        print(json.dumps({"out": str(out), "status": "failed", "detail": f"{src.name} is not an MP4"}))
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    save_media(src, out)
    print(json.dumps({"out": str(out), "status": "ok", "title": probe.get("title", title)}, ensure_ascii=False), flush=True)
    return 0


def read_health(any_site=False):
    health = api("GET", "/api/health")
    for _ in range(8):
        if health["tabs"]["video"] or (any_site and any(health["extension"].values())):
            break
        time.sleep(0.5)
        health = api("GET", "/api/health")
    return health


def setup_issue(health, *, allow_queue=False):
    """Return the next setup step, or None when the current project is ready."""
    if health["paused"]:
        return f"Queue paused ({health['paused']}). Review pending jobs and follow Recovery in README.md."
    tabs = health["tabs"]["video"]
    if health.get("different_project"):
        return "A different Flow project is open. Close it or run flow project off to switch."
    if health.get("opening_project") and not any(t.get("project") for t in tabs):
        for tab in tabs:
            if tab.get("interruption"):
                return tab["interruption"]
        return "Waiting for the saved Flow project. Keep Chrome running with the extension enabled and check again in 30 seconds."
    if not tabs:
        return (f"No Flow tab connected.\n1. Open chrome://extensions in your Flow profile.\n"
                f"2. Turn on Developer mode. Click Load unpacked and select:\n{EXT}\n"
                "3. Open or reload https://flow.google.com/ and select All media in one project.\n"
                "4. Open the bridge folder in your agent and ask: Is Flow ready?")
    projects = {t["project"] for t in tabs if t.get("project") and (t.get("grid") or t.get("busy"))}
    if len(projects) > 1:
        return "Close other Flow projects, wait up to 60 seconds and check again."
    if not projects:
        return "Open a project in Flow, select All media in the sidebar and check again."
    project = next(iter(projects))
    for t in tabs:
        if t.get("project") == project and t.get("role") in ("generator", "both"):
            if t.get("interruption"):
                return t["interruption"]
            if t.get("busy"):
                if allow_queue and any(j["site"] == "video" for j in health.get("active", [])):
                    return None
                return "The bridge is already working. Wait for it to finish and check again."
            if t.get("issue") in TAB_ISSUES:
                return TAB_ISSUES[t["issue"]]
            if t.get("grid") and t.get("ready"):
                return None
    return "Finish sign-in and onboarding, close any open editor and refresh All media."


def main():
    cmd = sys.argv[1:2] and sys.argv[1]
    if cmd == "serve":
        if os.name != "nt":
            os.umask(0o077)
        server = QueueServer(("127.0.0.1", PORT), Handler)
        original_hook = threading.excepthook

        def thread_error(args):
            if args.thread.name != "github-reports":
                reports.record("queue")
            original_hook(args)

        threading.excepthook = thread_error
        threading.Thread(target=reports.watch, name="github-reports", daemon=True).start()
        threading.Thread(target=watchdog, daemon=True).start()
        with LOCK:
            note(f"queue serving on 127.0.0.1:{PORT}")
            try:
                load_queue()
            except (OSError, ValueError, TypeError, KeyError):
                reports.record("queue")
                raise
        if STARTED_RELEASE is not None:
            import flow_update
            threading.Thread(target=flow_update.watch, daemon=True).start()
        # Close the socket before starting the updated queue on the same loopback port.
        server.timeout = 1
        with server:
            while True:
                server.handle_request()
                if release_changed() and not UPDATE_LOCK.exists():
                    with LOCK:
                        if not any(j["status"] in ("queued", "running", "submitted") or awaiting(j, time.time())
                                   for j in JOBS.values()):
                            break
        os.execv(sys.executable, [sys.executable, str(HERE / "flow_ext.py"), "serve"])
    elif cmd == "setup":
        return setup_flow()
    elif cmd in ("health", "check"):
        if cmd == "check":
            if sys.version_info < (3, 9):
                print("Install Python 3.9 or newer from https://www.python.org/downloads/.")
                return 1
            if not shutil.which(FFMPEG):
                print("Install FFmpeg, reopen your terminal and check that ffmpeg -version works.")
                return 1
        try:
            health = read_health(any_site=cmd == "health")
        except (OSError, ValueError) as e:
            print(f"Could not reach the local queue on port {PORT}. Check {LOG_FILE}. {e}", file=sys.stderr)
            return 1
        if cmd == "check":
            issue = setup_issue(health)
            if issue:
                print(issue)
                return 1
            print("Ready. One Flow project is connected.")
            print('No job was submitted. Open the bridge folder in your agent and ask "Is Flow ready?"')
        else:
            print(json.dumps(health, ensure_ascii=False, indent=1))
    elif cmd == "resume":
        api("POST", "/api/resume")
        print("resumed")
    elif cmd == "pause":
        api("POST", "/api/pause", {"reason": " ".join(sys.argv[2:]) or "paused by hand"})
        print("paused: no new Generate until `resume`")
    elif cmd == "cancel":
        outs = [str(Path(n).expanduser().absolute()) if Path(n).name != n else n for n in sys.argv[2:]]
        print(api("POST", "/api/cancel", {"outs": outs})["cancelled"])
    elif cmd == "reload":
        print(api("POST", "/api/reload", {"site": sys.argv[sys.argv.index("--site") + 1]
                                          if "--site" in sys.argv else "video"})["detail"])
    elif cmd == "chrome" and sys.argv[2:3] == ["--close"]:
        close_chrome()
        print("Flow Chrome closed")
    elif cmd == "chrome":
        url = open_site("video", sys.argv[2] if len(sys.argv) > 2 else None)
        print(f"Flow Chrome on {url} (profile {PROFILE}, DevTools 127.0.0.1:{CDP_PORT})")
    elif cmd == "probe":
        cmd_name = "probe-settings" if "--settings" in sys.argv else "quotes" if "--quotes" in sys.argv else \
            "click:" + sys.argv[sys.argv.index("--click") + 1] if "--click" in sys.argv else \
            "song:" + sys.argv[sys.argv.index("--song") + 1] if "--song" in sys.argv else \
            "tile:" + sys.argv[sys.argv.index("--tile") + 1] if "--tile" in sys.argv else \
            "songdom" if "--songdom" in sys.argv else "tiles" if "--tiles" in sys.argv else "probe"
        site = sys.argv[sys.argv.index("--site") + 1] if "--site" in sys.argv else "video"
        probe = ask(cmd_name, site, 60)
        if probe is None:
            print(f"no probe: is the extension loaded and a {site} tab open?")
            return 1
        print(json.dumps(probe, ensure_ascii=False, indent=0))
    elif cmd == "grab" and sys.argv[2:3] == ["--prompt"] and len(sys.argv) > 5 and sys.argv[4] == "--out":
        return grab(sys.argv[3], Path(sys.argv[5]), by_prompt=True)
    elif cmd == "grab" and len(sys.argv) > 4 and sys.argv[3] == "--out":
        return grab(sys.argv[2], Path(sys.argv[4]))
    elif cmd in ("video", "image", "music", "collect") and sys.argv[2:3] == ["--jobs"] and len(sys.argv) > 3:
        try:
            return run_jobs(sys.argv[3], cmd)
        except (OSError, ValueError) as e:
            print(json.dumps({"refused": str(e)}))
            return 2
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
