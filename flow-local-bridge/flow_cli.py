"""Shell interface to the same tools used by MCP."""
import argparse
import json
import sys
import time
from urllib.error import HTTPError

import flow_ext as flow
import flow_reports
import flow_update


def main(argv, run_tool):
    shortcut = argv[:1] == ["google"]
    if shortcut:
        if argv[1:3] != ["flow", "update"]:
            raise ValueError("Usage: google flow update [--check | --auto on|off]")
        argv = argv[2:]
    parser = argparse.ArgumentParser(prog="google flow" if shortcut else "flow",
                                     description="Google Flow Local Bridge • results are JSON")
    parser.add_argument("--version", action="version", version=flow_update.version())
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="connect Chrome and your AI agents interactively")
    project = commands.add_parser("project", help="open a saved Flow project when an agent connects")
    project.add_argument("mode", nargs="?", default="status", metavar="on|off|status|PROJECT_URL")
    commands.add_parser("status", help="check readiness and the host credit limit")
    commands.add_parser("diagnostics", help="show a redacted local debug report")
    reports = commands.add_parser("reports", help="control automatic public GitHub bug reports")
    reports.add_argument("mode", choices=["on", "off", "status"], nargs="?", default="status")
    update = commands.add_parser("update", help="install the latest verified release when idle")
    modes = update.add_mutually_exclusive_group()
    modes.add_argument("--check", action="store_true", help="check for updates without installing")
    modes.add_argument("--auto", choices=["on", "off"], help="set automatic updates while idle")

    for command, help_text in (("image", "create a PNG"), ("video", "create an MP4"),
                               ("job", "look up an ID"), ("collect", "recover an existing result")):
        cmd = commands.add_parser(command, help=help_text, argument_default=argparse.SUPPRESS,
                                  allow_abbrev=False)
        cmd.add_argument("--json", action="store_true", help="read tool arguments from UTF-8 stdin instead of flags")
        if command == "job":
            cmd.add_argument("job_id", nargs="?")
            cmd.add_argument("--wait", action="store_true", help="poll for up to 10 minutes, without resubmitting")
            continue
        cmd.add_argument("--prompt", help="prompt text (use --json for agent input)")
        if command == "collect":
            cmd.add_argument("--kind", choices=["image", "video"])
            continue
        cmd.add_argument("--model", help="image menu name or video model ID")
        cmd.add_argument("--aspect", help="native Flow ratio, e.g. 9:16")
        cmd.add_argument("--max-credits", type=int, help="per-job cap, default 0")
        if command == "image":
            cmd.add_argument("--crop-to", help="optional local center crop, e.g. 191:100")
        else:
            cmd.add_argument("--seconds", type=int, help="required duration in seconds")
            cmd.add_argument("--resolution", choices=["360p", "720p", "1080p"], help="Omni only")
            cmd.add_argument("--first-frame-job-id", help="completed image job ID")

    args = vars(parser.parse_args(argv))
    command = args.pop("command")
    if command == "project":
        try:
            return flow.api("POST", "/api/project", args)
        except HTTPError as exc:
            with exc:
                raise ValueError(json.load(exc).get("detail", "Restart the updated queue.")) from exc
    if command == "setup":
        import flow_setup
        return flow_setup.run()
    if command == "reports":
        return flow_reports.configure(args["mode"])
    if command == "update":
        return flow_update.update(**args)
    wait = args.pop("wait", False)
    if args.pop("json", False):
        if args:
            parser.error("use --json or command arguments, not both")
        payload = sys.stdin.buffer.read().decode("utf-8-sig")
        if not payload.strip():
            parser.error("expected a JSON object on stdin")
    else:
        payload = json.dumps(args)
    deadline = time.monotonic() + 600
    while True:
        result = run_tool("flow_" + command, payload)
        if not wait or result["status"] not in ("queued", "running", "submitted") or time.monotonic() >= deadline:
            return result
        time.sleep(10)
