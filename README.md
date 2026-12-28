# Google Flow Local Bridge

Use a signed-in Chrome tab to generate images, animate a start frame, or make a video from text. A local Python queue runs jobs from JSON and saves results to the requested paths. The CLI works with any assistant that can run local commands, including Claude Code and Codex. A chat client without local command access needs its own integration.

[Download the latest ZIP](https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest/download/flow-local-bridge.zip) · [Release history](https://github.com/ArielleTolome/google-flow-local-bridge/releases) · [Report a problem](https://github.com/ArielleTolome/google-flow-local-bridge/issues)

**What has been tested** — Live runs on macOS with an English-language Google AI Ultra account produced square and portrait images and a three-second 720p video from a start frame. Recovery returned a byte-identical MP4. Text-to-video was checked through the credit limit step. Other plans, platforms and languages may have different controls or model access. This is an independent project that uses the Flow website. Changes to the website can affect automation.

## Installation

You need current Google Chrome, Python 3.9 or later, FFmpeg on PATH, and an eligible Google account with Flow access. The automation recognizes English controls. Video jobs require Omni 1.2 Flash and the requested settings in your account. Images use the image model currently selected in Flow.

1. Download **flow-local-bridge.zip** from [Releases](https://github.com/ArielleTolome/google-flow-local-bridge/releases/latest). Extract it to a permanent, writable location. Open a terminal in the folder containing `flow_ext.py`. If you cloned the repository, run `cd flow-local-bridge` from the repository root. On Windows, substitute `python` for `python3`.
2. In the Chrome profile you want to use, open `chrome://extensions`, enable **Developer mode**, click **Load unpacked** and select the **extension** folder containing manifest.json.
3. Open [Flow](https://flow.google.com/) or refresh an already-open tab. Check the signed-in account, finish any welcome screens, open or create a project and select **All media**. New projects may open in Chats. Leave the prompt empty.
4. Run `python3 flow_ext.py health`. This starts the queue if needed. Under `tabs.video`, look for the intended project with `grid` and `ready` both true. Images and videos share this tab.
5. Keep that tab visible and leave the composer alone during jobs. If Flow asks about rights to your first upload, read the notice yourself. After resolving it, return to All media, refresh, run `python3 flow_ext.py resume` and retry the failed job.

Use one Chrome profile and one project at a time. The queue rejects ambiguous active projects and binds jobs to the chosen project. A second window on that same project can collect results in parallel. To switch accounts, finish outstanding work, close the old Flow tabs, open the new project and check health. Stale tabs expire after 60 seconds.

**Permissions.** The extension runs on Flow and Flow Music and talks to 127.0.0.1:18961. Chrome grants broad debugging and download access. The bridge attaches briefly to the requesting Flow tab, confirms the job, prompt and focused button, clicks Generate using Chrome's input API and detaches. Chrome may briefly show a debugging banner. Keep DevTools closed on that tab. The queue trusts local processes and Chrome extensions on your computer. Do not expose the port or install on a shared, untrusted machine.

## Use with a coding assistant

Give an assistant with local shell access the path to the folder containing `flow_ext.py`. You can use this instruction to try a single image without allowing any credit spend.

> Run `python3 flow_ext.py health` and confirm that one Flow project is ready. Create a single image job for an indigo paper boat on a pond, with a 16:9 aspect ratio, max_credits set to 0 and output shots/boat.png. Run the image command, report the JSON result and show me the saved file. If Flow requests credits or the result is uncertain, stop and report what happened.

The assistant can use the CLI without your Google password or session cookies. Chrome remains signed in locally. Flow receives your submitted prompts and start frames. Review job files from others before running them because they specify local files to upload, destination paths and credit limits.

## Generate an image

Save the following as `image.json` and run `python3 flow_ext.py image --jobs image.json`.

```json
[
  {
    "prompt": "An indigo paper sailboat with a gold pennant on a turquoise pond in morning light",
    "aspect": "16:9",
    "max_credits": 0,
    "out": "shots/boat.png"
  }
]
```

The image defaults are 16:9 and zero credits. If your model quotes more, the job stops before submission. Set a higher cap only if you accept the charge. Supported outputs are PNG, JPEG and WebP. The bridge converts the original when the requested format differs.

## Generate a video

Once the image exists, save this as `video.json` and run `python3 flow_ext.py video --jobs video.json`.

```json
[
  {
    "first_frame": "shots/boat.png",
    "prompt": "The paper sailboat rocks gently as ripples pass under it. Slow camera push forward, natural water sounds only.",
    "seconds": 3,
    "aspect": "16:9",
    "resolution": "720p",
    "max_credits": 9,
    "out": "shots/boat.mp4"
  }
]
```

Omit `first_frame` for text-to-video. Start frames must be PNG, JPEG or WebP up to 20 MiB. Use 3–15 whole seconds. Video defaults are 9:16, 720p and 20 credits. The requested resolution and duration must be available in your account. Run `python3 verify_clips.py video.json` to check opening frames again.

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
- If submission is uncertain, **check the project before retrying**. Run `python3 flow_ext.py collect --jobs video.json` or use the image job file to recover finished results without another generation. A timed-out submission may still be collected for up to three hours. Mismatched frames are saved separately with an `.unverified.mp4` suffix.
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
| Download could not be saved | Check free space, output permissions and Chrome's download prompts. Use a writable local folder. |

## Controls and maintenance

| Command after `python3 flow_ext.py` | Purpose |
|---|---|
| `health` | Show tab readiness, active jobs, pause reason and recent logs |
| `pause` / `resume` | Hold or release new submissions |
| `cancel FILE...` | Stop tracking pending jobs by filename or path. This cannot undo charges |
| `probe --tiles` | Inspect visible project tiles |
| `grab --prompt TEXT --out clip.mp4` | Retrieve an existing video by prompt fragment using Downloads access |
| `serve` | Run the queue in the foreground on the loopback interface |
| `music --jobs songs.json` | Existing Flow Music workflow with a signed-in www.flowmusic.app tab and jobs containing lyrics, sound and out |

The optional `setup` command opens a separate Chrome profile in `~/.flow-chrome` with debugging on localhost port 9333 and installs a login agent on macOS. Skip it for an existing profile. The commands `chrome`, `chrome --close` and `reload` manage that separate browser. The optional SwiftBar plugin is in `menubar/`.

Keep the installation folder private. Queue state includes local paths and prompts in `queue_state.json`. The latest project is saved in `last_urls.json`. Logs are in `~/Library/Logs/flow-ext/queue.log` on macOS or `~/.flow-chrome/queue.log` elsewhere. Do not distribute these files.

To update, finish jobs, stop the queue, update files in place, reload the extension at `chrome://extensions`, refresh the project and run health. To uninstall, remove the extension, stop the queue process and remove the optional login agent if installed. On macOS the optional agent is `~/Library/LaunchAgents/com.flow-local-bridge.queue.plist`. Unload it with `launchctl unload -w ~/Library/LaunchAgents/com.flow-local-bridge.queue.plist` before removing it. Keep any profile and output files you still need.

## Tests and releases

From the folder containing `flow_ext.py`, run the offline tests with Python and Node.js 18 or later.

```sh
python3 -m unittest -v
node --test test_extension.cjs
```

Node is only needed for the worker tests. The tests use a temporary queue and simulated Chrome APIs. They do not contact Google or consume Flow credits.

Each push to `main` packages a clean ZIP, runs the tests against its extracted contents and publishes a GitHub Release if they pass. The first release for each Chrome manifest version uses a tag such as `v0.3.0`. Further pushes with the same manifest version get a unique build suffix, such as `v0.3.0+build.2`. Release notes list the commits in each update. Unpacked extensions require a manual update using the steps above.
