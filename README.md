# Google Flow Local Bridge

**Plan a UGC ad with your AI agent.** Give Claude Code, Codex or another MCP client a creative brief. Compare vertical reference frames, choose an opening and turn the selected image into a motion test. The bridge uses the Google Flow account signed in to Chrome and saves the results on your computer.

**[Download the latest ZIP](https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest/download/flow-local-bridge.zip)** · [Installation](#installation) · [Ask in plain language](#ask-in-plain-language) · [CLI](#flow-cli) · [Updates](#automatic-updates) · [Optional MCP](#mcp-for-agents) · [Releases](https://github.com/ArielleTolome/google-flow-local-bridge/releases) · [Report a problem](https://github.com/ArielleTolome/google-flow-local-bridge/issues)

**[Install with one command](#installation)** in Terminal or PowerShell. Setup guides you through Chrome and offers to connect Claude Code, Codex and Antigravity. Then ask **“Is Flow ready?”**

**[Installation guide for Mac, Windows and Linux (PDF)](https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest/download/Flow-Installation-Guide.pdf)** · **[Image and video handbook (PDF)](https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest/download/Flow-Handbook.pdf)** · Both guides are included in the ZIP.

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

This earlier video covers Chrome at **0:18** and the connection check at **0:35**. The new launcher handles the dependency steps shown in the video.

| Try it in stages | What happens | Credit limit |
|---|---|---|
| [Check your setup](#installation) | Confirms one project is ready. Submits no job. | Free |
| [Make the image](#first-image) | Saves a paper sailboat to `shots/boat.png` | 0 quoted credits |
| [Animate it](#optional-video) | Uploads that image and saves a three-second 360p clip to `shots/boat.mp4` | Up to 3 quoted credits |

## Installation

Paste one command into a terminal on the computer where you use Google Chrome. Run it as your normal user. No GitHub account, Python installation or administrator access is required.

**macOS or Linux · Terminal**

```sh
curl -fsSL https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest/download/install.sh | sh
```

**Windows · PowerShell**

```powershell
iex (New-Object Net.WebClient).DownloadString('https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest/download/install.ps1')
```

These commands run a script from the latest GitHub release. You can inspect the [shell installer](https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest/download/install.sh) or [PowerShell installer](https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest/download/install.ps1) first. The installer verifies the ZIP, sets up local tools in **FlowBridge** inside your home folder and starts the queue. Allow a few minutes on the first run. On Linux, have `curl` and `unzip` available.

1. In Chrome, open `chrome://extensions` if it didn't open automatically. Turn on **Developer mode**, click **Load unpacked** and select the **extension** folder inside **FlowBridge**. Review the permissions. Return to the terminal and press Enter.
2. Sign in to Google Flow in the same Chrome profile, open one project in **All media** and leave the prompt empty. Press Enter to verify the connection. This check spends no credits.
3. Choose whether to [open this project automatically](#automatic-project-startup). Type **y** for each installed agent CLI you want to connect across projects. Restart those agents. You can also open **FlowBridge** as a project to use the [six bundled skills](#ask-in-plain-language). Try asking **“Is Flow ready? Don’t generate anything.”**

Run the same command again to resume or update. From the installed folder you can also run `./flow setup` or `.\flow.cmd setup`. If you already installed the ZIP elsewhere, run setup in that folder after updating to v0.14.0 or newer. Keep one active installation per computer. Automatic public bug reports remain off by default.

### Manual ZIP installation

[Open the illustrated installation guide](https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest/download/Flow-Installation-Guide.pdf) and choose Mac (page 2), Windows (page 3) or Linux (page 4). Continue to Chrome setup on page 5 and the free connection check on page 6. If you’re offline, open `Flow-Installation-Guide.pdf` inside the extracted folder.

**[Download the ZIP](https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest/download/flow-local-bridge.zip)** and extract it to a permanent, writable folder on your computer. Choose **Extract All** on Windows. Open the folder containing **Start** and **extension**.

### Run one launcher

| Computer | What to do |
|---|---|
| Mac | Double-click **Start.command**. If your system blocks the launcher, review the script and use `sh Start.command` in the extracted folder if permitted. |
| Windows | Double-click **Start.cmd**. If file extensions are hidden, choose the Windows Command Script. |
| Linux | Open a terminal in the extracted folder and run `sh Start.command`. |

Release installs check for [automatic updates](#automatic-updates) when you open Start and while the queue runs. The first run downloads and checks the installer, prepares the runtime and media tools in `.flow`, and starts the local queue. Allow a few minutes and keep the window open until you see the result. You can close it afterward. No administrator access, separate package installs or Google API keys are needed for the skills. Running Start again checks the connection without creating a job.

**Already connected?** When you see **Ready**, go straight to [the skills](#ask-in-plain-language). **No Flow tab connected** means the local tools are running and the browser needs attention.

### Approve the Chrome extension once

Chrome requires you to approve the unpacked extension in the profile you want to use. The installer leaves your browser permissions untouched.

1. Open [Chrome](https://www.google.com/chrome/) in the profile with your Flow access. Type `chrome://extensions` into the address bar.
2. Turn on **Developer mode**. Click **Load unpacked** and select the **extension** subfolder containing `manifest.json`. Review the permissions and check that **Flow Local Bridge** is enabled.
3. Open or refresh [Google Flow](https://flow.google.com/). Check the account inside Flow, finish any welcome screens, open one project and select **All media**. Leave the prompt empty and keep the tab open. You can switch tabs or use another app. Use English controls.

If Chrome asks about multiple downloads, review the request for **flow.google.com**. Flow may also ask you to confirm image rights before an upload.

### Automatic project startup

From v0.16.0, opt in during setup or run one of these commands in the bridge folder. On Windows replace `./flow` with `.\flow.cmd`.

| Command | Action |
|---|---|
| `./flow project on` | Remember the current project, or the last project seen if no project is open |
| `./flow project "https://flow.google.com/project/YOUR_PROJECT_ID"` | Pin a specific project by pasting its URL |
| `./flow project` | Check whether automatic startup is enabled |
| `./flow project off` | Stop automatic opening and allow switching projects |

Keep the signed-in Chrome profile running with the extension enabled. When Claude Code, Antigravity or another client starts the bridge MCP server, the extension checks for a pending request on a 30-second timer. Clients that load tools on demand can trigger it with **“Is Flow ready?”** or `./flow status`. If Chrome was closed, open it and ask again. After an extension upgrade, reload Flow Local Bridge at `chrome://extensions` if needed and review the alarms permission.

The bridge reuses the matching project or opens a new minimized window. It selects **All media** when the control is inactive and the composer is clear. It leaves existing windows, drafts and other projects alone. Close a conflicting project before continuing. Startup never submits a generation. If the tab stops responding, restore the window, check for sign-in or permission prompts and leave it behind another window.

### Ask in plain language

Open the **whole extracted folder** as the project in Codex, Claude Code or a compatible agent. Start a new session there so it discovers the skills. Allow local tools when prompted. A chat that cannot use local commands or MCP cannot run the bridge.

| Try saying | Skill |
|---|---|
| “Is Flow ready? Don’t generate anything.” | `flow-check` |
| “Show me three vertical references for an iced coffee ad. Try a selfie, a pour and a bottle reveal. Spend zero credits.” | `flow-images` |
| “Plan a three-second vertical clip from B. Keep the camera still and wait for my approval.” | `flow-video` |
| “Plan a one-minute vertical ad with a tabletop demo, timed captions and three opening lines.” | `flow-reels` |
| “Write a one-minute family drama around a guitar for sale. Plan six vertical Omni shots at 360p and show the budget first.” | `flow-drama` |
| “Compare Veo and Omni using matched hooks. Build a scorecard and show me the credit estimate before generating.” | `flow-experiments` |
| “Find my last Flow clip using its job ID. Don’t generate another one.” | `flow-check` |

The agent can choose a skill automatically. To select one yourself, use `$flow-images` in Codex or `/flow-images` in Claude Code. The same names work for check and video. Results go to `shots/mcp/` on the Chrome computer. Keep the job ID for each reference you want to animate.

The ZIP includes project skills under `.agents/skills` and `.claude/skills`. These folders may be hidden. **Keep them when moving the project.** The launcher leaves unrelated projects and global agent settings alone. Skills prefer an existing Google Flow MCP connection. With local command access they can also run the same tools directly. [MCP setup](#mcp-for-agents) is optional for those agents.

The creative skills keep production notes outside the artwork. They skip AI and dramatization labels in the edit while preserving requested captions and offer qualifications. Check any publishing requirements separately.

**Credits** default to zero for both skills and MCP. If Flow quotes more, the job stops. Ask for a plan first, then check the [credit settings](#ask-the-agent-to-test-it) before authorizing paid work. The limit applies separately to each job.

### Test a Reel from brief to scorecard

1. Ask **“Plan two 60-second coffee ads. Open one with the first pour and one with a price question. Keep the rest of the script fixed.”** Review the storyboard and timing. The bridge generates short clips. Your agent needs a local editor such as FFmpeg and an approved voice track to assemble a narrated minute.
2. Ask **“Pair both hooks across Veo 3.1 Lite lower priority and Omni 1.2 Flash. Count shared shots once per model and show me the total and the most expensive job.”** Verify Flow’s current quote. State both limits when approving a batch. The agent tracks the batch total separately from the bridge’s per-job cap.
3. Ask **“Render the approved shots. Use the same voice and cut points within each pair. Check playback and save the MP4s, scripts, captions and a blank scorecard.”** The scorecard works offline. Keep TikTok and Instagram in separate files.
4. After a campaign, give the agent the counts and ask **“Compare matched pairs on cost per qualified lead. Explain where viewers drop off and flag weak evidence.”** A rendering test measures delivery time, quality and credits. Audience performance requires campaign data.

<details>
<summary>System requirements, permissions and troubleshooting</summary>

- Use a desktop Mac (Intel or Apple silicon), Windows on x64 or ARM64, or a recent glibc Linux desktop on x64 or ARM64. The launcher needs internet access to GitHub and PyPI on first run. Mac and Linux use tar, curl or wget, and shasum or sha256sum. Windows uses PowerShell. Start checks the SHA-256 digest of the pinned [uv](https://docs.astral.sh/uv/) download before running it.
- If setup fails, check the network, available disk space and write access to the extracted folder. Run Start again. If verification fails, stop and download a fresh release. Keep system security protections enabled.
- If your agent cannot find the skills, check that you opened the parent of **extension** from the release ZIP, including hidden folders. Restart the agent session. A source checkout has Codex skills at the repository root and launchers inside `flow-local-bridge`.
- Chrome grants debugger, download and scripting access. Scripting reconnects the bundled scripts to open Flow and Flow Music tabs after an extension reload. The bridge attaches to the requesting Flow tab, checks the job, prompt and focused button, clicks Generate and detaches. You may see a debugging banner. Keep DevTools closed on the tab. The extension can observe downloads, runs on Flow and Flow Music and talks to `127.0.0.1:18961`. Keep that port local and use a trusted computer.

</details>

## Flow CLI

Run these commands inside the extracted bridge folder. On Mac or Linux use `./flow` (or `sh flow` if the executable bit was lost). In Windows PowerShell use `.\flow.cmd`. The CLI uses the same local tools, job IDs, output folder and credit limits as MCP. No global install or API key is needed.

```sh
./flow --help
./flow status
./flow image --model "Nano Banana 3" --aspect 9:16 --prompt "Iced coffee in morning light"
./flow job IMAGE_JOB_ID --wait
./flow video --seconds 3 --aspect 9:16 --first-frame-job-id IMAGE_JOB_ID --prompt "Ice shifts as milk swirls"
./flow job VIDEO_JOB_ID --wait
```

Replace the placeholders with the returned IDs. Only use a reference after its status is `ok`. Omit `--first-frame-job-id` for text-to-video. For Veo use `--model veo-3.1-lite-low --seconds 8` and omit resolution. A positive quote stops a default request. Only approve paid work with an explicit `--max-credits` within the [host limit](#mcp-for-agents).

**Claude Code and Codex.** Open the extracted folder and ask “Use the Flow CLI to check whether my project is ready. Don’t generate anything.” For agent input, send one UTF-8 JSON object on stdin to `image --json`, `video --json`, `job --json` or `collect --json` using the [MCP argument names](#mcp-for-agents). Keep variable prompts out of shell strings.

```sh
./flow image --json < request.json
```

A request file contains a single object like `{"prompt":"A yellow mug on a blue desk","aspect":"4:5","max_credits":0}`. In PowerShell, use `Get-Content -Raw request.json | .\flow.cmd image --json` with UTF-8 output encoding. Successful calls print JSON. Check `ready` on status, then poll with `job`. The `--wait` option polls every 10 seconds for up to 10 minutes. Inspect the returned status even on exit code 0. A pending job can be polled again using its original ID.

For a missing download, check History and active jobs first. Use `./flow collect --kind image --prompt "EXACT ORIGINAL PROMPT"` once when the result already exists and no matching job is active. Use `--kind video` for MP4s. This collects existing media without requesting a new generation.

### Faster batches

Ask your agent to “Queue six independent product shots with distinct prompts, use zero credits, then check each job until it finishes.” For CLI use, submit each approved job once, save its ID and then poll the IDs. Wait for any required reference, review or budget approval first. Give each prompt a distinct opening so the collector can identify results that finish out of order.

From v0.15.0 the bridge allows **eight active generations total, including up to five videos**. For example, five videos and three images can overlap. Each project uses one composer to prepare requests in sequence. The queue waits at least six seconds after a submission before preparing another, and at least ten seconds between video submissions. It can collect finished work during these gaps. Extra requests wait in the queue. Recovery downloads use no generation slots.

These are local scheduling choices. Google describes [variable request limits](https://support.google.com/flow/answer/16353333?hl=en), [daily image quotas](https://support.google.com/flow/answer/16729550?hl=en) and [video credit costs](https://support.google.com/flow/answer/16526234?hl=en). Your account may be throttled sooner. Check `concurrency` in `./flow status` or `./flow diagnostics`. If Flow reports a limit, let it clear and review existing jobs before resuming. Pending jobs can still consume their approved credits.

## Automatic updates

After setup, open a new terminal or PowerShell window in any folder and run

```sh
google flow update
```

Use `google flow update --check` to see the installed and latest versions without installing. If you already have the bridge, run `./flow setup` (Windows `.\flow.cmd setup`) once after upgrading to a release that includes the shortcut. Setup adds the command to your user PATH if needed and preserves any existing `google` command. If the name is taken, use the folder commands below.

**Extracted releases update automatically by default.** From v0.12.0, Start and the running queue share a daily check for the latest stable public release of [ArielleTolome/google-flow-local-bridge](https://github.com/ArielleTolome/google-flow-local-bridge/releases). This also covers queues started by CLI and MCP. A busy queue defers the check. The queue checks again after 15 minutes if busy or offline. Set `UV_OFFLINE=1` before starting the queue to stay offline.

The updater verifies the ZIP against GitHub’s SHA-256 asset digest, checks the file inventory and replaces managed files only when idle. The queue restarts itself after installation. No system scheduler or GitHub token is needed. Updates never submit Flow jobs.

| Inside the extracted folder | Action |
|---|---|
| `./flow --version` | Show the installed release, including any build suffix |
| `./flow update --check` | Compare with GitHub without installing |
| `./flow update` | Check and apply a newer release now |
| `./flow update --auto off` | Disable automatic checks, including the running queue |
| `./flow update --auto on` | Enable automatic checks again |

Use `.\flow.cmd` in Windows PowerShell. The updater skips busy queues and refuses to overwrite locally edited files that a release would replace. It leaves your shots, job history, runtime and preferences in place. If offline or busy, use the manual update command when ready. If an update is interrupted, preserve the contents of `.flow/updating` for recovery and avoid submitting new jobs until the installation is consistent.

**Automatic extension reload starts with v0.11.0.** Leave Developer mode enabled. Reconnect long-running MCP clients to load new tools. Queues older than v0.12.0 need Start once after upgrading. When the new queue is running, the extension checks the version in its own folder on an idle poll. If it matches the new queue, Chrome reloads the extension and the bridge reconnects open Flow and Flow Music tabs without navigating away from a draft. No new sites are granted. A ZIP with only documentation changes needs no extension reload. Changes to the page’s file picker hook take effect on the next page load.

**Upgrading from an older version?** Versions before v0.10.1 need the [current ZIP](https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest/download/flow-local-bridge.zip) once. Finish jobs, stop the old queue and keep your previous outputs. For extensions older than v0.11.0, reload Flow Local Bridge once at `chrome://extensions`, review the new scripting permission and refresh the Flow tab after saving drafts. Use these same steps if Chrome disables a permission, you loaded another folder or the tab does not reconnect.

**Source checkouts** update only on request. The command fetches the public release tag and fast-forwards a clean `main` branch when the queue is idle. It stops if the branch has diverged or you have local edits. The `--auto` setting applies only to extracted releases.

## First image

Ask your agent to “Make a single wide image of an indigo paper sailboat with a gold pennant on a turquoise pond. Use zero credits and show me the result.” This keeps the current image model. A positive or unreadable quote stops this zero-credit request.

### Choose an image model and shape

> Use Nano Banana 3 to make one 4:5 product photo of iced coffee against a blue background. Cap the job at zero credits. Save the PNG and job ID. Stop if the model or format is unavailable.

Use the exact display name in Flow’s image model menu. The bridge ignores the leading banana icon and letter case. An example Ultra account offered **Nano Banana 2 Lite**, **Nano Banana 2.1** and **Nano Banana 3**. With Nano Banana 3 the menu listed **8:1, 4:1, 21:9, 16:9, 3:2, 4:3, 5:4, 1:1, 4:5, 3:4, 2:3, 9:16, 1:4 and 1:8**. Availability and pricing depend on your account and selection. The bridge checks the selected model and shape again after pricing. Model changes can persist in Flow.

For a custom shape, ask for a **local center crop**. This example requests a native landscape image and saves a 1.91:1 crop. It trims edges without stretching or upscaling. Omit `crop_to` to save the full image. Only the cropped file is saved at the job path. Use Flow History to recover the uncropped source. Choose a ratio that fits the available pixels.

```json
{"prompt":"Centered iced coffee on a blue table, generous room around the glass","model":"Nano Banana 2.1","aspect":"16:9","crop_to":"191:100","max_credits":0}
```

This is a `flow_image` call. For CLI job files, add an unused `out` path and wrap the object in an array. After upgrading, follow the [update steps](#automatic-updates). Older queues may ignore new fields sent directly over HTTP.

For a repeatable file-based example, use the manual commands below. The bundled image and video job files share the path `shots/boat.png`. Skill results have different names, so ask your agent to animate those by job ID.

### Manual installation

For the original standalone CLI, you'll need [Python 3.9 or newer](https://www.python.org/downloads/) and [FFmpeg](https://ffmpeg.org/download.html). The core CLI uses Python's standard library. Skip anything you already have.

| System | Install missing tools | Confirm the commands work |
|---|---|---|
| macOS with [Homebrew](https://brew.sh/) | `brew install python ffmpeg` | `python3 --version` and `ffmpeg -version` |
| Windows with [WinGet](https://learn.microsoft.com/windows/package-manager/winget/) | Run `winget install -e --id Python.Python.3.13` then `winget install -e --id Gyan.FFmpeg` | `py -3 --version` and `ffmpeg -version` |
| Ubuntu or Debian | `sudo apt update && sudo apt install python3 ffmpeg` | `python3 --version` and `ffmpeg -version` |

Reopen your terminal after installing. If Windows recognizes `python` but lacks `py`, use `python` in place of `py -3` throughout this guide.

Run the following commands from the folder containing `flow_ext.py`. In a source checkout, run `cd flow-local-bridge` first. Use `python3 flow_ext.py check` or `py -3 flow_ext.py check` to verify the connection.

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

**For a talking head with Veo 3.1**, ask your agent to “Use Veo 3.1 Lite at lower priority. Animate reference A for eight seconds in portrait. Have the speaker say ‘Here’s the first thing I check before a road trip.’ Use zero credits.” The agent should pass `model` as `veo-3.1-lite-low`, use the completed image job ID and omit `resolution`. This selects **Veo 3.1 - Lite [Lower Priority]** exactly. The job stops if that option is missing or the quote exceeds your cap. Availability, wait times and quotes depend on your account.

For a 30-second review cut, write four short lines. Generate four eight-second clips with the same still, voice direction and setting. Check the speech and trim the pauses when joining them. The bridge returns individual MP4s. Your agent needs local editing tools to join them. After updating, restart the queue, reload the extension and refresh the Flow tab before choosing Veo.

**Omni 1.2 Flash defaults to 360p** for lower-cost drafts. Ask for a higher resolution explicitly when detail matters. If Flow cannot select the requested resolution, the bridge stops. To check current prices without generating, run `python3 flow_ext.py probe --quotes` with an empty composer. It selects portrait 360p, one output, and checks lengths from three to eight seconds. Quotes vary by account. Restart the queue and agent connection, reload the unpacked extension and refresh Flow after upgrading. Existing jobs and files keep their original settings.

Review `examples/video.json` and open `shots/boat.png` first. Flow receives the prompt and the image. Only upload images you have the rights to use.

**Run this only if you accept a quote of up to 3 credits for one clip.** The example requests Omni 1.2 Flash, 16:9, 360p and three seconds. Your account must offer those settings. Keep the `max_credits` field in the file. Omitting it raises the video default to 20.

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

Live runs on macOS with an English-language Google AI Ultra account produced a 1:1 image with Nano Banana 2 Lite, a 16:9 image cropped locally to 191:100 with Nano Banana 2.1, a 9:16 image with Nano Banana 3 and a three-second 720p video from a start frame. Recovery returned a byte-identical MP4. Text-to-video was checked through the credit limit step. Other plans, platforms and languages may have different controls or model access. This independent project depends on the Flow website, which can change.

Use one Chrome profile and one project at a time. To switch accounts, finish outstanding work, close the old Flow tabs, open the new project and run `check`. Old tabs expire after 60 seconds. A second window on the same project can collect results in parallel. Review job files from others before running them because they specify upload paths, destinations and credit limits.

## MCP for agents

The optional Model Context Protocol (MCP) server provides six tools. It follows the same submit-and-poll pattern as [UseAPI's Flow jobs](https://useapi.net/docs/api-google-flow-v1/get-google-flow-jobs), with its own tool names and response format. Your Chrome profile runs the jobs. There's no UseAPI subscription, hosted media URL or account pool.

```text
Claude Code / Codex / desktop client
  → MCP over standard input and output (local or through SSH)
  → local queue on the Chrome computer
  → unpacked extension → signed-in Flow project
  → shots/mcp/ on the Chrome computer
```

### Connect a local agent

If your client already uses the bundled skills with shell access, you can skip this section. For a stdio MCP client, the launcher itself can start the server. On Mac or Linux set the command to `/bin/sh` and pass the full path to `Start.command` followed by `mcp` as two arguments. On Windows use `cmd.exe` with `/d`, `/c`, the full path to `Start.cmd` and `mcp`. Run Start once before connecting a client with a short startup timeout.

The following alternate setup uses a separately installed uv executable.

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
| `flow_diagnostics` | Local support report with tab state and recent job outcomes, without prompts or file paths. |
| `flow_image` | `prompt`, optional `model` (Flow menu name), `aspect` (16:9), `crop_to` (local center crop) and `max_credits` (0). Saves PNG. |
| `flow_video` | `prompt`, `seconds` (3–15), optional `first_frame_job_id`, `aspect` (16:9), `model`, `resolution` and `max_credits` (0). Saves MP4. |
| `flow_job` | Pass the returned `job_id` to get status, detail and the path on the Chrome host. |
| `flow_collect` | Pass `kind` (image or video) and the original unique `prompt` to recover existing media. No Generate click. |

Submission and recovery return `job_id` and `out` immediately. The output file is ready only at `ok`. Keep polling through `queued`, `running` and `submitted`. For `failed`, `needs_review` or a lost connection, check [Recovery](#recovery) before another submission. Reconnect and poll the same ID. If Chrome asks for multiple downloads, review that permission on the Chrome computer.

**Credits and files.** Both the host and each tool call default to **0 quoted credits**. To permit a paid clip, set `FLOW_MCP_MAX_CREDITS` on the MCP process to a limit you accept, restart it and explicitly approve a call with `max_credits` at or below that limit. For example, a host limit of 9 still leaves each call at 0 unless the caller supplies a positive value. This is a per-job cap, so repeated requests can add up. Keep tool approval enabled. The same limit applies to direct skill calls through Start. For that route set it in the environment that launches your agent. The CLI and local HTTP queue have separate limits.

For image-to-video, supply the completed image's job ID as `first_frame_job_id`. To use an existing Flow image, first recover it with `flow_collect`. Omit the ID for text-to-video. MCP generates filenames under `shots/mcp/` and accepts no arbitrary upload path. Agents connected to the same bridge share the active project and can request existing results by prompt. Only connect trusted agents.

### Remote access over Tailscale

Use this when the agent runs on another machine and Chrome stays on your desktop. You need a client that can launch a local stdio command and an existing, authorized SSH connection to the desktop over your tailnet. [Tailscale SSH](https://tailscale.com/docs/features/tailscale-ssh) on a supported host or regular SSH over Tailscale can carry the stream.

1. On the Chrome host, keep the project open in All media. Run `command -v uv` and `pwd` inside the bridge folder. Use those absolute paths below.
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
| `model` | Exact Flow image model name, otherwise current selection | `omni-1.2-flash` (default) or `veo-3.1-lite-low` |
| `crop_to` | Optional center crop after download, positive integers up to four digits per side | Omit |
| `seconds` | Omit | Omni accepts 3–15 whole seconds. Veo accepts 4, 6 or 8 |
| `resolution` | Uses Flow's image settings | Omni defaults to `360p`. Specify `720p` or `1080p` only when available and wanted. Omit for Veo, which sets resolution automatically |

## How jobs behave

- Use one JSON array per command. Paths are relative to the terminal's working directory or absolute. Give each job a distinct prompt and output path. Avoid reusing prompts in the same project because the collector matches Flow History by prompt.
- Each generation selects one output and checks Flow's displayed quote. The cap applies **per job**. Ten jobs with a cap of nine each can use up to 90 quoted credits. Missing, unstable or excessive quotes stop submission. Google determines actual charges.
- The CLI writes JSON lines with `ok`, `skipped`, `failed` or `needs_review`. Exit codes are 0 for success or existing outputs, 1 for an incomplete batch and 2 for a refused request. Existing files are never overwritten. Stopping the CLI leaves queued jobs running.
- Flow's original download stays in Chrome Downloads. The bridge can transfer original media up to 40 MiB directly from the Flow tab. Larger files and fallback downloads require the queue to have read access to the download folder. Use a local filesystem that supports hard links for output.
- If submission is uncertain, **check the project before retrying**. Run `python3 flow_ext.py collect --jobs examples/video.json` or use the image job file to recover finished results without another generation. A timed-out submission may still be collected for up to three hours. Mismatched frames are saved separately with an `.unverified.mp4` suffix.
- For a sign-in, verification, rights or rate-limit notice, resolve it in Flow before resuming. If a control is missing, check the account's model access, English labels, welcome dialogs, developer mode, and whether the tab is in All media. Flow changes its UI over time.

## Background operation and diagnostics

Keep Chrome running. Use [automatic project startup](#automatic-project-startup) or leave one signed-in Flow project open in **All media**. The bridge can work in a minimized window or background tab. Keep the composer free during jobs. Chrome may show its debugger banner, permission requests or a download prompt. Sleeping the computer or suspending the tab can stall work. If needed, exclude Flow from Chrome’s Memory Saver. Sign-in, verification and rights notices require your attention.

To see what went wrong, ask your agent for `flow_diagnostics` or run `./flow diagnostics`. Save a report with `./flow diagnostics > flow-debug.json` on macOS or Linux, or `.\flow.cmd diagnostics > flow-debug.json` in PowerShell. The report includes versions, update state, queue counts, tab visibility and focus, and the 25 most recent jobs. Times are UTC. Job visibility and focus reflect the start of the job. Older jobs may lack timing or failure details.

The diagnostics snapshot stays local until you share it. It excludes prompts, project identifiers, Flow URLs, paths, raw errors and media. Review it before sharing. Keep the full queue, raw health response and logs private.

### Automatic GitHub bug reports

Reporting is **off by default**. The [Vercel relay](https://flow-bridge-reports.vercel.app/api/report) accepts reports without a GitHub login. While its status shows `"configured": false`, it cannot post to [public GitHub Issues](https://github.com/ArielleTolome/google-flow-local-bridge/issues). If you opt in, the bridge keeps retrying and can publish queued reports once the relay is configured. For local troubleshooting, use `./flow diagnostics` without enabling reporting.

- Run `./flow reports on` from the active bridge folder to opt in. On Windows use `.\flow.cmd reports on`. Older installations with direct GitHub posting enabled keep that route until you run this command. This also switches any unsent reports to the relay.
- `./flow reports status` shows the setting, whether the relay is selected and the pending count. `./flow diagnostics` includes the last issue link or delivery error from the running queue.
- `./flow reports off` stops new reports and pauses delivery. Pending reports in `.flow/issues/` resume when you enable reporting again. A request already sent may finish.
- The queue reports new failed or uncertain jobs, disconnected job tabs, terminal collector failures, tab errors, automatic update failures and queue or watchdog errors. It skips old history, manual cancellations, invalid inputs and ordinary idle or disconnected status checks.
- Each public report includes a predefined failure code, stage, job type, UTC time, platform, Python and bridge versions, available extension version, timing, tab state, submission and cleanup flags, and troubleshooting guidance. It excludes job IDs, prompts, raw errors, local paths, Flow URLs, account details from Flow, credentials and media.
- The background worker checks for reports every ten seconds. The relay groups repeated failures under the same open issue by job type, stage and error code. It batches repeats for five minutes and checks previous receipts after a timeout. If GitHub is unavailable the worker keeps reports on disk and retries after five minutes. A queue started with `UV_OFFLINE=1` holds reports locally until restarted online.

The relay receives your network request, including the source IP used for rate limiting. It generates the public Markdown from a fixed set of technical fields. It never posts your IP address to GitHub. A random receipt helps prevent duplicate reports. When the service is unavailable, the bridge keeps unsent reports on your machine.

## Troubleshooting

| Symptom | Action |
|---|---|
| No project in `tabs.video` | Confirm the extension is enabled in the right Chrome profile. Refresh Flow and run `health` again. |
| `grid` or `ready` is false | Open All media. Close the asset editor, finish onboarding and wait for the composer to load. |
| Multiple projects detected | Close the other projects and wait up to a minute for old tab records to expire. |
| `draft` or `prompt_changed` | Preserve your edits. Save or clear any remaining prompt and attachments before the next job. |
| `occluded` or `offscreen` | Close menus or overlays and make sure Generate fits in the Flow window. |
| `focus_changed` | Leave the Flow composer alone during preparation. You can use other tabs. |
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

For upgrades see [Automatic updates](#automatic-updates). To uninstall, remove the extension, stop the queue process and remove the optional login agent if installed. On macOS the optional agent is `~/Library/LaunchAgents/com.flow-local-bridge.queue.plist`. Unload it with `launchctl unload -w ~/Library/LaunchAgents/com.flow-local-bridge.queue.plist` before removing it. Keep any profile and output files you still need. The launcher’s runtime and downloads live in `.flow`. Remove that folder with the bridge when uninstalling.

## Tests and releases

From the folder containing `flow_ext.py`, run the offline tests with Python and Node.js 18 or later.

```sh
python3 -m unittest -v
node --test test_extension.cjs
```

For the optional MCP tests run `uv run --no-project --python 3.12 --with-requirements flow_mcp.py python -m unittest -v mcp_tests`. Node is only needed for the worker tests. The tests use a temporary queue and simulated Chrome APIs. They do not contact Google or consume Flow credits.

Each push to `main` checks the launcher on Windows, macOS and Linux, packages a clean ZIP, runs the tests against its extracted contents and publishes a GitHub Release if they pass. The first release for each Chrome manifest version uses a tag such as `v0.3.0`. Further pushes with the same manifest version get a unique build suffix, such as `v0.3.0+build.2`. Release notes list the commits in each update. See [automatic updates](#automatic-updates) for idle extension reloads.
