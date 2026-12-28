#!/usr/bin/env python3
# <xbar.title>Flow generation</xbar.title>
# <xbar.desc>The Flow queue (flow_ext.py, launchd com.flow-local-bridge.queue): jobs, tabs, log, controls.</xbar.desc>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideDisclaimer>true</swiftbar.hideDisclaimer>
"""SwiftBar menu-bar item for the Flow queue, refreshed every 10 s. Title: the film icon and the number of jobs not
finished yet; red when the queue is down or paused, or jobs wait with no Flow tab polling; orange when a Flow tab is
hidden. The menu: jobs, tabs, the last log lines, and pause / resume / reload tabs / Flow Chrome / log / restart."""
import json, os, urllib.request

# Symlink this file into the SwiftBar plugin folder: the link resolves back to this package's flow_ext.py.
FLOW = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "flow_ext.py")
PY = next((p for p in ("/opt/homebrew/bin/python3", "/usr/local/bin/python3", "/usr/bin/python3") if os.path.exists(p)), "python3")
LOG = os.path.expanduser("~/Library/Logs/flow-ext/queue.log")
AGENT = f"gui/{os.getuid()}/com.flow-local-bridge.queue"


def action(label, *args, exe=PY):
    params = " ".join(f'param{i}="{a}"' for i, a in enumerate(args, 1))
    print(f'{label} | bash="{exe}" {params} terminal=false refresh=true')


try:
    with urllib.request.urlopen("http://127.0.0.1:18961/api/health", timeout=3) as r:
        h = json.load(r)
except OSError:
    print("Flow x | sfimage=film color=red")
    print("---")
    print("The Flow queue is not running | color=red")
    action("Start the queue", "kickstart", "-k", AGENT, exe="/bin/launchctl")
    raise SystemExit

counts, tabs = h.get("counts", {}), h["tabs"]["video"]
waiting = counts.get("queued", 0) + counts.get("running", 0) + counts.get("submitted", 0)
video_work = any(a["site"] == "video" for a in h.get("active", []))
color = "red" if h["paused"] or (video_work and not tabs) else "orange" if any(t.get("hidden") for t in tabs) else ""
print(f"Flow {waiting or ''} | sfimage=film" + (f" color={color}" if color else ""))
print("---")
if h["paused"]:
    print(f"Paused: {h['paused'][:80]} | color=red")
print(f"Queued {counts.get('queued', 0)} - preparing {counts.get('running', 0)} - rendering {counts.get('submitted', 0)}")
print(f"Done {counts.get('ok', 0)} - failed {counts.get('failed', 0)} - to review {counts.get('needs_review', 0)}")
print(f"Screen kept awake: {'yes' if h.get('awake') else 'no (queue idle)'}")
if h.get("flow_chrome"):
    left = h.get("closes_in")
    print("Flow Chrome: open" + (f", closes in {left // 60} min without work" if left is not None else ""))
else:
    print("Flow Chrome: closed (opens by itself when a batch starts)")
for a in h.get("active", [])[:8]:
    print(f"--{a['status']}: {a['out']} ({a['age'] // 60} min) | font=Menlo size=11")
print("---")
if not tabs:
    print("No Flow tab polling" + (" | color=red" if video_work else ""))
for t in tabs:
    state = "hidden" if t.get("hidden") else "busy" if t.get("busy") else "ready" if t.get("ready") else "not ready"
    print(f"Tab {t['role']}: {state}, polled {t['polled']:.0f} s ago" + (" | color=orange" if t.get("hidden") else ""))
print("---")
print("Log")
for line in h["log"][-10:]:
    print(f"--{line[:110].replace('|', '/')} | font=Menlo size=11")
print("---")
if h["paused"]:
    action("Resume the queue", FLOW, "resume")
else:
    action("Pause the queue", FLOW, "pause", "paused from the menu bar")
action("Reload the Flow tabs", FLOW, "reload")
if h.get("flow_chrome"):
    action("Close the Flow Chrome", FLOW, "chrome", "--close")
else:
    action("Open the Flow Chrome", FLOW, "chrome")
print(f'Open the log | bash="/usr/bin/open" param1="-a" param2="Console" param3="{LOG}" terminal=false')
if waiting:  # a restart drops the jobs in the queue: only offered when none is left
    print("Restart the queue (only when no job is left) | color=gray")
else:
    action("Restart the queue", "kickstart", "-k", AGENT, exe="/bin/launchctl")
