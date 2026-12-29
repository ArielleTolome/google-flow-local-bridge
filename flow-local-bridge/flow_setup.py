"""Interactive setup for the release installer and 'flow setup'."""
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import flow_ext as flow


def ask(question):
    try:
        return input(question).strip().lower()
    except EOFError:
        return "q"


def open_chrome(url):
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", "-a", "Google Chrome", url], check=True)
        elif os.name == "nt":
            for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
                if key in os.environ:
                    chrome = Path(os.environ[key]) / "Google/Chrome/Application/chrome.exe"
                    if chrome.is_file():
                        subprocess.Popen([chrome, url])
                        return
            raise FileNotFoundError
        else:
            subprocess.Popen(["google-chrome", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        print(f"Open {url} in Google Chrome. If needed, install Chrome from https://www.google.com/chrome/")


def connect(client):
    # Claude refuses duplicate names. Codex and Antigravity can replace them.
    cmd = [shutil.which(client) or client, "mcp"]
    if client != "claude":
        listing = subprocess.run([*cmd, "list"], capture_output=True, text=True, timeout=20, check=True)
        if re.search(r"(?m)^\s*google-flow(?:\s|$)", listing.stdout):
            print("Keeping the existing google-flow connection.")
            return
    launcher = (["cmd.exe", "/d", "/c", str(flow.HERE / "Start.cmd")] if os.name == "nt"
                else ["/bin/sh", str(flow.HERE / "Start.command")])
    scope = ["--scope", "user"] if client == "claude" else []
    result = subprocess.run([*cmd, "add", *scope, "google-flow", "--", *launcher, "mcp"],
                            capture_output=True, text=True, timeout=30)
    if result.returncode:
        if client == "claude" and "already exists" in (result.stdout + result.stderr):
            print("Keeping the existing google-flow connection.")
            return
        raise ValueError("The client rejected the connection.")
    print(f"Connected {client}. Restart it to load the Flow tools.")


def show_folder():
    try:
        if os.name == "nt":
            os.startfile(flow.HERE)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", flow.HERE])
    except OSError:
        print("Open the folder above in your file manager.")


def install_update_command():
    windows = os.name == "nt"
    folder = flow.HERE / ".flow/bin" if windows else Path.home() / ".local/bin"
    command = folder / ("google.cmd" if windows else "google")
    existing = shutil.which("google")
    if existing and Path(existing) != command:
        print("Keeping the existing google command. Use the bridge folder's flow update instead.")
        return
    script = ('@"%~dp0..\\..\\flow.cmd" google %*\n' if windows else
              f'#!/bin/sh\nexec sh {shlex.quote(str(flow.HERE / "flow"))} google "$@"\n')
    folder.mkdir(parents=True, exist_ok=True)
    if command.is_symlink() or (command.exists() and command.read_bytes() != script.encode()):
        print(f"Keeping {command}. Run flow update inside the bridge folder.")
        return
    if not command.exists():
        with command.open("xb") as output:
            output.write(script.encode())
        command.chmod(0o755)
    if not existing and str(folder) not in os.get_exec_path():
        if windows:
            subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                            "$ErrorActionPreference='Stop'; $p=[Environment]::GetEnvironmentVariable('Path','User'); "
                            "if ($p -split ';' -notcontains $env:FLOW_BIN) { "
                            "[Environment]::SetEnvironmentVariable('Path',($p+';'+$env:FLOW_BIN).Trim(';'),'User') }"],
                           env={**os.environ, "FLOW_BIN": str(folder)}, check=True)
        else:
            shell = Path(os.environ.get("SHELL", "")).name
            profile = Path.home() / {"zsh": ".zshrc", "bash": ".bashrc"}.get(shell, ".profile")
            line = 'export PATH="$PATH:$HOME/.local/bin"'
            if not profile.exists() or line not in profile.read_text().splitlines():
                with profile.open("a") as output:
                    output.write(f"\n{line}\n")
            print(f"Added {folder} to PATH in {profile}.")
    print("In a new terminal, run google flow update or google flow update --check.")


def run():
    print(f"\nInstalled in {flow.HERE}")
    print("Checking the local queue. Setup never generates media or spends credits.")
    if not shutil.which(flow.FFMPEG):
        raise ValueError("FFmpeg is missing. Check the launcher download and run setup again.")
    health = flow.api("GET", "/api/health")
    issue = flow.setup_issue(health)
    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    if interactive or flow.RELEASE.is_file():
        try:
            install_update_command()
        except (OSError, UnicodeError, subprocess.SubprocessError) as exc:
            print(f"Could not add google flow update ({exc}). Run flow update in the bridge folder.")
    if interactive and not health["paused"] and not health["tabs"]["video"]:
        print("\n1. In Chrome, open chrome://extensions and turn on Developer mode.")
        print("   Choose Load unpacked and select the extension folder below. Review its permissions.")
        print(f"   {flow.EXT}")
        show_folder()
        open_chrome("chrome://extensions/")
        if ask("Press Enter after loading the extension, or Q to finish later. ") != "q":
            print("\n2. Sign in at https://flow.google.com/ in the same Chrome profile.")
            print("   Open one project, select All media and leave the prompt empty.")
            open_chrome(flow.DEFAULT_URLS["video"])
        else:
            interactive = False
    while interactive and issue:
        if health["tabs"]["video"] or health["paused"]:
            print(issue)
        if ask("Press Enter to check the connection, or Q to finish later. ") == "q":
            interactive = False
            break
        health = flow.read_health()
        issue = flow.setup_issue(health)
        if issue and not health["tabs"]["video"] and not health["paused"]:
            print(issue)
    if issue:
        print(f"\nInstalled. Chrome setup is still pending.\n{issue}")
        print("Run the same install command again to continue.")
    else:
        print("\nReady. One Flow project is connected.")
        if interactive and ask("Open this project in the background when an agent connects? [y/N] ") in ("y", "yes"):
            flow.api("POST", "/api/project", {"mode": "on"})
            print("Automatic project startup enabled. Keep Chrome running. Use flow project off to disable it.")
    if interactive:
        for client, name in (("claude", "Claude Code"), ("codex", "Codex"), ("antigravity", "Antigravity")):
            if shutil.which(client) and ask(f"Add Google Flow to {name} for this user across projects? [y/N] ") in ("y", "yes"):
                try:
                    connect(client)
                except (OSError, ValueError, subprocess.SubprocessError):
                    print(f"Could not connect {name}. Check its MCP settings or open the bridge folder directly.")
    print(f"\nOpen {flow.HERE} as a project in your agent to use the bundled skills.")
    print('Try asking "Is Flow ready? Do not generate anything."')
