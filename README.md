# Google Flow Local Bridge

**Plan a UGC ad with your AI agent.** Give Claude Code, Codex or another MCP client a creative brief. Compare vertical reference frames, choose an opening and turn the selected image into a motion test. The bridge uses the Google Flow account signed in to Chrome and saves the results on your computer.

**[Download the latest ZIP](https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest/download/flow-local-bridge.zip)** · [Installation](#installation) · [Connect an agent](#mcp-for-agents) · [Releases](https://github.com/ArielleTolome/google-flow-local-bridge/releases) · [Report a problem](https://github.com/ArielleTolome/google-flow-local-bridge/issues)

## For creative strategists

[![One UGC ad, three hooks. Compare the creator, pour and product shots in the creative strategy video.](https://raw.githubusercontent.com/ArielleTolome/google-flow-local-bridge/main/assets/strategist.jpg)](https://github.com/ArielleTolome/google-flow-local-bridge/releases/download/v0.5.0%2Bbuild.5/creative-strategy.mp4)

**[Get the video · 1:41](https://github.com/ArielleTolome/google-flow-local-bridge/releases/download/v0.5.0%2Bbuild.5/creative-strategy.mp4)** · [English captions](https://github.com/ArielleTolome/google-flow-local-bridge/releases/download/v0.5.0%2Bbuild.5/creative-strategy.en.srt) · **[Open the copyable starter brief](https://github.com/ArielleTolome/google-flow-local-bridge/blob/main/flow-local-bridge/examples/creative-brief.md)**

Which first shot would you test for a cold brew ad? The walkthrough shows how to brief your agent, compare a creator selfie with a coffee pour and a bottle shot, then give a creator a timed shot list. The three AI reference frames came from Google Flow through this bridge. The video demonstrates how to plan a motion test. It includes ElevenLabs narration and captions.

| Jump to | What you’ll do |
|---|---|
| 0:13 | Define the audience, message and one variable to change. |
| 0:23 | Check your Flow connection and ask your agent for three vertical stills. |
| 0:51 | Compare the hooks with the sound off. |
| 1:06 | Give the selected image job ID to your agent and review the video budget. |
| 1:17 | Hand off the shot list and plan a test of the first three seconds. |

**Try it with your own product.** Open `examples/creative-brief.md` in the ZIP, swap in your product and audience, and paste the first prompt into a connected agent. It requests three stills with a zero-credit cap and stops before video. Keep the image job IDs so you can reuse the selected frame. Positive video quotes require an explicit per-call limit and a sufficient host limit.

## First-time setup

[Download the installation video · 1:14](https://github.com/ArielleTolome/google-flow-local-bridge/releases/download/v0.4.0/flow-setup.mp4) · [Setup captions](https://github.com/ArielleTolome/google-flow-local-bridge/releases/download/v0.4.0/flow-setup.en.srt)

The setup video covers Chrome at **0:18**, the connection check at **0:35** and the terminal at **0:48**. The local Python queue also works directly from a terminal without an agent or a Google API key.

| Try it in stages | What happens | Credit limit |
|---|---|---|
| [Check your setup](#installation) | Confirms one project is ready. Submits no job. | Free |
| [Make the image](#first-image) | Saves a paper sailboat to `shots/boat.png` | 0 quoted credits |
| [Animate it](#optional-video) | Uploads that image and saves a three-second 720p clip to `shots/boat.mp4` | Up to 9 quoted credits |

## Installation

### 1. Check your account and tools

Open [Google Flow](https://flow.google.com/) in [Chrome](https://www.google.com/chrome/) on a desktop computer. Check the account in **Flow itself**, especially if you have several Google accounts in Chrome. For Google AI Ultra, use the profile with that subscription. You should be able to open a project and see English controls.

You'll need [Python 3.9 or newer](https://www.python.org/downloads/) and [FFmpeg](https://ffmpeg.org/download.html). The core CLI uses Python's standard library. Skip anything you already have.

| System | Install missing tools | Confirm the commands work |
|---|---|---|
| macOS with [Homebrew](https://brew.sh/) | `brew install python ffmpeg` | `python3 --version` and `ffmpeg -version` |
| Windows with [WinGet](https://learn.microsoft.com/windows/package-manager/winget/) | Run `winget install -e --id Python.Python.3.13` then `winget install -e --id Gyan.FFmpeg` | `py -3 --version` and `ffmpeg -version` |
| Ubuntu or Debian | `sudo apt update && sudo apt install python3 ffmpeg` | `python3 --version` and `ffmpeg -version` |

Reopen your terminal after installing. If Windows recognizes `python` but lacks `py`, use `python` in place of `py -3` throughout this guide.

### 2. Extract the download

[Download the latest ZIP](https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest/download/flow-local-bridge.zip) and extract it somewhere permanent and writable. Choose **Extract All** on Windows or double-click the ZIP on macOS. Keep the folder in place while the extension is installed.

Open the folder containing these files. If you cloned the repository, first run `cd flow-local-bridge`.

```text
flow-local-bridge/
├── extension/          ← select this folder in Chrome
│   └── manifest.json
├── examples/
│   ├── image.json
│   └── video.json
├── flow_ext.py         ← run commands from this folder
├── Start.command       ← macOS
└── Start.cmd           ← Windows
```

### 3. Load the extension in Chrome

1. In the same Chrome profile, type `chrome://extensions` in the address bar.
2. Turn on **Developer mode** and click **Load unpacked**.
3. Select the **extension** folder containing `manifest.json`. Choosing the outer folder causes a missing manifest error.
4. Review Chrome's permissions. Check that **Flow Local Bridge** is enabled.

**Permission scope.** Chrome grants broad debugger and download access. The bridge uses the debugger to click Generate on the requesting Flow tab after checking the job, prompt and focused button. It then detaches. You may see a debugging banner. The extension can observe browser downloads, runs on Flow and Flow Music, and communicates with `127.0.0.1:18961`. Keep DevTools closed on the Flow tab. Use a trusted computer and keep that port local. The queue trusts local processes and extensions.

### 4. Prepare one project

Open [Flow](https://flow.google.com/), create or open **one project** and select **All media** in its sidebar. A new project may start in Chats. Complete any welcome screens, refresh the tab and leave the prompt empty. Keep the tab visible and avoid editing the prompt during a job.

### 5. Check the connection

Double-click **Start.command** on Mac or **Start.cmd** on Windows. You can close the launcher after reading the result. The local queue starts in the background. You can skip the optional `setup` command when using an existing Chrome profile.

If the launcher is blocked or you're on Linux, run the command below. Review downloaded code before running it. Leave operating system security protections enabled.

<details>
<summary>How to open a terminal in the right folder</summary>

- **Mac** — In Finder, right-click the folder containing `flow_ext.py` and choose **Services → New Terminal at Folder**. Or type `cd ` in Terminal, drag the folder into the window and press Return.
- **Windows** — Open the folder in File Explorer, type `cmd` in its address bar and press Enter.
- **Linux** — Right-click inside the folder and choose **Open in Terminal**, or use `cd` to enter it.

</details>

**Mac / Linux**

```sh
python3 flow_ext.py check
```

**Windows**

```bat
py -3 flow_ext.py check
```

Look for **Ready. One Flow project is connected.** If you see another message, follow its instructions and check again. This verifies local tools and the connection. Flow checks model access and the credit quote during generation.

## First image

Choose **one** of the following methods. Both run the same included example, `examples/image.json`. It requests a single 16:9 image using the image model selected in Flow. A positive or unreadable quote stops submission.

### Claude Code, Codex or another local assistant

For direct tool calls, follow [MCP for agents](#mcp-for-agents). For the CLI, open the folder containing `flow_ext.py` in an assistant with permission to run local commands. Paste this request.

> Run the bridge's check command. If one project is ready, run the image command with --jobs examples/image.json. Keep max_credits at 0. Show me the result and shots/boat.png. If anything fails or the result is uncertain, stop and tell me what happened. Do not retry or run the video.

The assistant needs local shell access. A chat window without that access can help write a job file for you to run. Keep your Google password and session cookies in Chrome.

### Terminal

**Mac / Linux**

```sh
python3 flow_ext.py image --jobs examples/image.json
```

**Windows**

```bat
py -3 flow_ext.py image --jobs examples/image.json
```

Wait for `"status": "ok"`, then open **shots/boat.png**. An existing file returns `skipped`. To make a different image, copy the example and change both `prompt` and `out`. Use your copy's path after `--jobs`.

## Optional video

Review `examples/video.json` and open `shots/boat.png` first. Flow receives the prompt and the image. Only upload images you have the rights to use.

**Run this only if you accept a quote of up to 9 credits for one clip.** The example requests Omni 1.2 Flash, 16:9, 720p and three seconds. Your account must offer those settings. Keep the `max_credits` field in the file. Omitting it raises the video default to 20.

**Mac / Linux**

```sh
python3 flow_ext.py video --jobs examples/video.json
```

**Windows**

```bat
py -3 flow_ext.py video --jobs examples/video.json
```

Open **shots/boat.mp4** when the job finishes. To verify the opening frame, run `python3 verify_clips.py examples/video.json`. For text-to-video, make a copy, remove `first_frame`, and choose a new prompt and output path. Start frames can be PNG, JPEG or WebP up to 20 MiB.

## Recovery

On Windows, replace `python3` below with `py -3`.

1. If Flow shows a rights notice, sign-in check or other interruption, review it yourself. Return to **All media** and refresh the tab.
2. Run `python3 flow_ext.py health`. Check `paused`, `active`, Flow History and Downloads. Resuming can release pending jobs. Cancel unwanted pending work with `python3 flow_ext.py cancel boat.mp4` before resuming.
3. If paused, once you're ready, run `python3 flow_ext.py resume`. Allow any active jobs to finish.
4. If the result exists in Flow but the file is missing and the job is no longer active, use `python3 flow_ext.py collect --jobs examples/video.json` or `python3 flow_ext.py collect --jobs examples/image.json`. This looks for existing results without generating again. If the queue still tracks the prompt, wait for collection or review its status.
5. Only submit again after confirming the original job never reached Flow. Stopping the terminal does not cancel queued jobs or reverse charges.

## Account compatibility

Live runs on macOS with an English-language Google AI Ultra account produced square and portrait images and a three-second 720p video from a start frame. Recovery returned a byte-identical MP4. Text-to-video was checked through the credit limit step. Other plans, platforms and languages may have different controls or model access. This independent project depends on the Flow website, which can change.

Use one Chrome profile and one project at a time. To switch accounts, finish outstanding work, close the old Flow tabs, open the new project and run `check`. Old tabs expire after 60 seconds. A second window on the same project can collect results in parallel. Review job files from others before running them because they specify upload paths, destinations and credit limits.

## MCP for agents

The optional Model Context Protocol (MCP) server turns the extension into five tools. It follows the same submit-and-poll pattern as [UseAPI's Flow jobs](https://useapi.net/docs/api-google-flow-v1/get-google-flow-jobs), with its own tool names and response format. Your Chrome profile runs the jobs. There's no UseAPI subscription, hosted media URL or account pool.

```text
Claude Code / Codex / desktop client
  → MCP over standard input and output (local or through SSH)
  → local queue on the Chrome computer
  → unpacked extension → signed-in Flow project
  → shots/mcp/ on the Chrome computer
```

### Connect a local agent

1. Complete [Installation](#installation) through **Ready**. Keep Chrome open on **All media**.
2. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) on that computer. Only the MCP adapter needs it for the commands below. It reads the Python and SDK requirements from `flow_mcp.py`. The first run needs an internet connection.
3. Open a terminal in the folder containing `flow_mcp.py`. Run **one** command for the client you use.

**Claude Code** (macOS or Linux, local to the current project)

```sh
claude mcp add --transport stdio google-flow -- uv run --script "$PWD/flow_mcp.py"
```

**Codex** (macOS or Linux)

```sh
codex mcp add google-flow -- uv run --script "$PWD/flow_mcp.py"
```

In PowerShell use `(Resolve-Path .\flow_mcp.py).Path` in place of `"$PWD/flow_mcp.py"`. For a different project, register from that project using the absolute path to the bridge script.

**Claude Desktop and other clients supporting stdio** — Merge this entry into your existing MCP configuration. Replace the two paths. Run `command -v uv` on Mac or Linux, or `where.exe uv` on Windows, to find the executable. JSON accepts forward slashes in Windows paths.

```json
{
  "mcpServers": {
    "google-flow": {
      "command": "/absolute/path/to/uv",
      "args": ["run", "--script", "/absolute/path/to/flow-local-bridge/flow_mcp.py"],
      "env": {"FLOW_MCP_MAX_CREDITS": "0"}
    }
  }
}
```

Restart the client or open a new session. If startup times out on the first run, run `uv run --script flow_mcp.py` once in a terminal, let the installation finish, then press Ctrl+C. A quiet process waiting for MCP input is expected. If several clients share a slow network cache, set `UV_CACHE_DIR` to a private local directory in the client environment.

### Ask the agent to test it

> Call flow_status and tell me whether the project is ready and what the credit limit is. Do not generate anything.

Then try one image if ready.

> Call flow_image once with a unique prompt for an indigo paper sailboat in a turquoise pond, aspect 16:9 and max_credits 0. Save the job_id. Poll flow_job every ten seconds until it finishes. Report the output path or any error. Never submit again automatically.

| Tool | Inputs and behavior |
|---|---|
| `flow_status` | Readiness, next setup step, host credit cap and queue counts. No job submitted. |
| `flow_image` | `prompt`, optional `aspect` (16:9) and `max_credits` (0). Saves PNG. |
| `flow_video` | `prompt`, `seconds` (3–15), optional `first_frame_job_id`, `aspect` (16:9), `resolution` (720p) and `max_credits` (0). Saves MP4. |
| `flow_job` | Pass the returned `job_id` to get status, detail and the path on the Chrome host. |
| `flow_collect` | Pass `kind` (image or video) and the original unique `prompt` to recover existing media. No Generate click. |

Submission and recovery return `job_id` and `out` immediately. The output file is ready only at `ok`. Keep polling through `queued`, `running` and `submitted`. For `failed`, `needs_review` or a lost connection, check [Recovery](#recovery) before another submission. Reconnect and poll the same ID. If Chrome asks for multiple downloads, review that permission on the Chrome computer.

**Credits and files.** Both the host and each tool call default to **0 quoted credits**. To permit a paid clip, set `FLOW_MCP_MAX_CREDITS` on the MCP process to a limit you accept, restart it and explicitly approve a call with `max_credits` at or below that limit. For example, a host limit of 9 still leaves each call at 0 unless the caller supplies a positive value. This is a per-job cap, so repeated requests can add up. Keep tool approval enabled. The host setting applies only to MCP. The CLI and local HTTP queue have separate limits.

For image-to-video, supply the completed image's job ID as `first_frame_job_id`. To use an existing Flow image, first recover it with `flow_collect`. Omit the ID for text-to-video. MCP generates filenames under `shots/mcp/` and accepts no arbitrary upload path. Agents connected to the same bridge share the active project and can request existing results by prompt. Only connect trusted agents.

### Remote access over Tailscale

Use this when the agent runs on another machine and Chrome stays on your desktop. You need a client that can launch a local stdio command and an existing, authorized SSH connection to the desktop over your tailnet. [Tailscale SSH](https://tailscale.com/docs/features/tailscale-ssh) on a supported host or regular SSH over Tailscale can carry the stream.

1. On the Chrome host, leave the project visible. Run `command -v uv` and `pwd` inside the bridge folder. Use those absolute paths below.
2. From the agent machine, verify the SSH host key and login first. Use your SSH alias or `user@tailnet-host` in place of `flow-host`. Confirm `ssh -T -o BatchMode=yes flow-host 'echo ready'` works without an interactive prompt.
3. Use this server entry **on the agent machine**. The example assumes a macOS or Linux Chrome host. Keep the single quotes around remote paths with spaces.

```json
{
  "mcpServers": {
    "google-flow": {
      "command": "ssh",
      "args": [
        "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
        "flow-host",
        "FLOW_MCP_MAX_CREDITS=0 '/absolute/path/to/uv' run --script '/absolute/path/to/flow-local-bridge/flow_mcp.py'"
      ]
    }
  }
}
```

4. Ask for `flow_status`. When a job reaches `ok`, copy the result if needed with `scp 'flow-host:/absolute/path/from/out.mp4' .` using the actual returned path.

Keep port 18961 on loopback. Never publish it or forward it to other clients. Anyone with a full SSH shell can run other commands, including the CLI. For a dedicated agent, restrict its SSH key to the fixed MCP command with forwarding disabled and limit tailnet access to the intended device. Remote clients that accept only an HTTPS MCP URL need a different transport.

### Local HTTP API

Scripts on the Chrome computer can also use the queue directly. Start it with `python3 flow_ext.py check`. This example uses Python's standard library to submit one zero-credit image and look up its job ID. Change the prompt and filename for each new request.

```python
import json
from pathlib import Path
from urllib.request import Request, urlopen

base = "http://127.0.0.1:18961/api"
job = {"kind": "image", "prompt": "A tiny blue canoe on a glacial lake at dawn",
       "max_credits": 0, "out": str(Path("shots/canoe.png").resolve())}
request = Request(base + "/jobs", json.dumps({"jobs": [job]}).encode(),
                  {"Content-Type": "application/json"})
with urlopen(request, timeout=10) as response:
    job_id = json.load(response)["ids"][0]
print(job_id)
with urlopen(f"{base}/jobs/{job_id}", timeout=10) as response:
    print(json.load(response))
```

Repeat only the GET lookup until the job finishes. For a video, set `kind` to `video`, use an absolute MP4 destination, supply `seconds` and set an explicit credit limit. The optional `first_frame` must be an absolute local path. HTTP clients can specify local paths, so keep this API private.

## Job reference

| Field | Image | Video |
|---|---|---|
| `prompt` | Required text | Required text |
| `out` | Path ending in .png, .jpg, .jpeg or .webp | Path ending in .mp4 |
| `aspect` | Defaults to `16:9` | Defaults to `9:16` |
| `max_credits` | Defaults to `0` | Defaults to `20` |
| `first_frame` | Omit | Optional local image path |
| `seconds` | Omit | Required integer from 3 to 15 |
| `resolution` | Uses Flow's image settings | Defaults to `720p`. Options depend on the model |

## How jobs behave

- Use one JSON array per command. Paths are relative to the terminal's working directory or absolute. Give each job a distinct prompt and output path. Avoid reusing prompts in the same project because the collector matches Flow History by prompt.
- Each generation selects one output and checks Flow's displayed quote. The cap applies **per job**. Ten jobs with a cap of nine each can use up to 90 quoted credits. Missing, unstable or excessive quotes stop submission. Google determines actual charges.
- The CLI writes JSON lines with `ok`, `skipped`, `failed` or `needs_review`. Exit codes are 0 for success or existing outputs, 1 for an incomplete batch and 2 for a refused request. Existing files are never overwritten. Stopping the CLI leaves queued jobs running.
- Flow's original download stays in Chrome Downloads. The bridge can transfer original media up to 40 MiB directly from the Flow tab. Larger files and fallback downloads require the queue to have read access to the download folder. Use a local filesystem that supports hard links for output.
- If submission is uncertain, **check the project before retrying**. Run `python3 flow_ext.py collect --jobs examples/video.json` or use the image job file to recover finished results without another generation. A timed-out submission may still be collected for up to three hours. Mismatched frames are saved separately with an `.unverified.mp4` suffix.
- For a sign-in, verification, rights or rate-limit notice, resolve it in Flow before resuming. If a control is missing, check the account's model access, English labels, welcome dialogs, developer mode, and whether the tab is in All media. Flow changes its UI over time.

## Troubleshooting

| Symptom | Action |
|---|---|
| No project in `tabs.video` | Confirm the extension is enabled in the right Chrome profile. Refresh Flow and run `health` again. |
| `grid` or `ready` is false | Open All media. Close the asset editor, finish onboarding and wait for the composer to load. |
| Multiple projects detected | Close the other projects and wait up to a minute for old tab records to expire. |
| Quote exceeds the limit | Check the selected model, duration and count. Increase the cap only if you agree to the cost. |
| `needs_review` | Check Flow History and Downloads before submitting again. If the result exists, use `collect`. |
| Chrome refuses debugging | Close DevTools on the project tab and check the extension permissions. Managed browsers may restrict debugging. |
| Download could not be saved | Review Chrome’s multiple-downloads prompt for flow.google.com, free space and output permissions. Use a writable local folder. |

## Controls and maintenance

| Command after `python3 flow_ext.py` | Purpose |
|---|---|
| `check` | Start the queue and check the connection without submitting a job |
| `health` | Show tab readiness, active jobs, pause reason and recent logs |
| `pause` / `resume` | Hold or release new submissions |
| `cancel FILE...` | Stop tracking pending jobs by filename or path. This cannot undo charges |
| `probe --tiles` | Inspect visible project tiles |
| `grab --prompt TEXT --out clip.mp4` | Retrieve an existing video by prompt fragment using Downloads access |
| `serve` | Run the queue in the foreground on the loopback interface |
| `music --jobs songs.json` | Existing Flow Music workflow with a signed-in www.flowmusic.app tab and jobs containing lyrics, sound and out |

The optional `setup` command opens a separate Chrome profile in `~/.flow-chrome` with debugging on localhost port 9333 and installs a login agent on macOS. Skip it for an existing profile. The commands `chrome`, `chrome --close` and `reload` manage that separate browser. The optional SwiftBar plugin is in `menubar/`.

Keep the installation folder private. Queue state includes local paths and prompts in `queue_state.json`. The latest project is saved in `last_urls.json`. Logs are in `~/Library/Logs/flow-ext/queue.log` on macOS or `~/.flow-chrome/queue.log` elsewhere. Do not distribute these files.

To update, finish jobs, stop the queue, update files in place, reload the extension at `chrome://extensions`, refresh the project and run `check`. To uninstall, remove the extension, stop the queue process and remove the optional login agent if installed. On macOS the optional agent is `~/Library/LaunchAgents/com.flow-local-bridge.queue.plist`. Unload it with `launchctl unload -w ~/Library/LaunchAgents/com.flow-local-bridge.queue.plist` before removing it. Keep any profile and output files you still need.

## Tests and releases

From the folder containing `flow_ext.py`, run the offline tests with Python and Node.js 18 or later.

```sh
python3 -m unittest -v
node --test test_extension.cjs
```

For the optional MCP tests run `uv run --no-project --python 3.12 --with-requirements flow_mcp.py python -m unittest -v mcp_tests`. Node is only needed for the worker tests. The tests use a temporary queue and simulated Chrome APIs. They do not contact Google or consume Flow credits.

Each push to `main` checks the launcher on Windows, packages a clean ZIP, runs the tests against its extracted contents and publishes a GitHub Release if they pass. The first release for each Chrome manifest version uses a tag such as `v0.3.0`. Further pushes with the same manifest version get a unique build suffix, such as `v0.3.0+build.2`. Release notes list the commits in each update. Unpacked extensions require a manual update using the steps above.
