# One UGC ad, three hooks

Use this brief to decide which opening to film. The example is a fictional cold brew campaign. Replace the product, audience, message and setting with yours before sending it to your agent.

| Decision | Example |
|---|---|
| Product | Cold brew concentrate |
| Audience | Commuters who make coffee before leaving home |
| Message | Make an iced latte before heading out |
| Setting | Morning light, pale oak counter, cobalt blue accents |
| Test | Change the first three seconds of a vertical ad |
| Fixed elements | Same hook text, audio, rest of edit, offer, audience and CTA |

## 1. Make the reference board

Connect [Flow Local Bridge MCP](https://github.com/ArielleTolome/google-flow-local-bridge#mcp-for-agents). Open one Flow project in Chrome and choose **All media**. Copy this prompt into your connected agent.

```text
I'm planning a vertical cold brew ad for busy commuters.
The message is “Make an iced latte before heading out.”

Call flow_status. If the bridge isn't ready, tell me why and stop.
Make three 9:16 reference stills in the same sunny kitchen. Use pale
oak, warm morning light, blue accents and a candid phone-camera look.
No text overlays. Give each reference its own distinct prompt.

A — Creator. An adult with a shoulder bag and a blue striped shirt
holds an iced latte up to the camera on the way out.
B — Pour. Close-up of dark coffee hitting milk and ice in a clear
glass. Show the ribbons of coffee before the drink blends.
C — Bottle. A hand holds an amber concentrate bottle with a blue cap
and a cream label with a blue sunburst. The latte is behind it.

Call flow_image once per angle, one at a time. Set aspect to "9:16"
and max_credits to 0. Save each job_id, then poll flow_job every
10 seconds until it finishes. Stop on errors or uncertain results.
Never resubmit automatically or raise the cap.

Show me the three stills side by side if you can access the files.
Otherwise give me the file paths on the Chrome host. Label each A,
B or C with its job ID. Stop after the stills. Do not run video.
```

## 2. Pick an opening

Mute the sound and look at each reference for one second. Write down what you noticed first. A face, the drink coming together and a recognizable package each suggest a different reason to keep watching.

In this example, **B** is the first candidate because the viewer can see the drink being made immediately. That's a hypothesis to test. Check the product, packaging and hand positions before sending references to a creator. Separate generations can vary.

## 3. Plan a motion test

Paste this second prompt only after choosing a still. Replace B with your choice.

```text
Prepare one 3-second, 9:16, 720p video using B's completed image
job ID as first_frame_job_id. Keep the camera fixed. The stream
continues as the coffee curls around the ice. No text or music.

Show me the proposed flow_video inputs and the host's credit limit.
Wait for my explicit approval of a per-job cap before submitting.
If the approved cap exceeds the host limit, stop. Never change
host settings. After approval, call flow_video once, save its job ID
and poll flow_job. Report the output path. Do not retry on failure.
```

The host and the call both default to **0 quoted credits**. A positive quote requires a sufficient cap on both. Review any upload rights notice yourself. If a job stalls, inspect Chrome for a download prompt and check Flow History before another submission.

## 4. Hand this to your creator

| Timing | Shot | Direction |
|---|---|---|
| 0–3 s | Opening B | Start mid-pour. Keep the glass sharp. Add “My iced latte before I miss the train” in the edit. |
| 3–6 s | Product | Hold the real bottle with its label toward the camera. |
| 6–9 s | Payoff | Grab the finished drink and head out. End with “Shop the blend.” |

Ask for alternate opening takes A and C as well. Use the real product and approved brand assets in the shoot. Label AI references as concept frames and keep them separate from customer testimonials.

## 5. Compare the edits

Use the same audience, placement and measurement window. Keep the text and audio fixed and swap only the first shot. Compare the share of starts that reach three seconds using a consistent definition across all three versions.

| Opening | Video starts | Reached 3 s | Share reaching 3 s | Next change |
|---|---:|---:|---:|---|
| A · Creator | | | | |
| B · Pour | | | | |
| C · Bottle | | | | |
