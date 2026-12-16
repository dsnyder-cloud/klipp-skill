---
name: klipp
description: Use Klipp for local video collages, cutting sections, merging clips, photo slideshows, looping, converting to MP4 and opening the visual workspace. Also use for explicit Klipp requests. Standalone photo retouching and library cataloging are separate tasks.
---

Run the executable ../run relative to this file. Quote paths and use absolute media paths. No AI service, API key or original Klipp installation is needed. On Dave's Mac follow the shared Storage instructions and verify the pinned drive before working. Keep project files and exports in the external project. On other systems follow the host's storage rules.

Works with the video skill (Dave, 2026-12-16): Klipp only edits local files. When the video or photos are on a website (YouTube, Reddit including photo slideshows, RedGifs, TikTok, Instagram, or the tabs open in Chrome), use the separate video skill first, then use the exact file paths it printed here. Its downloads are already H.264/AAC MP4: do not convert them before editing. Keep the two skills separate.

For a bare Klipp request, launch the runner without arguments and keep the foreground process alive. Give the user the printed local URL if needed. Quit in Studio ends the server. For a visual edit with files use studio followed by paths. If no local browser is available use the same engine via the commands below. A chat-only agent can prepare project JSON but must not claim to have rendered it.

Inspect sources with `run inspect FILE ...`. Use a version 1 JSON project for direct instructions. Write a new file for revisions. Plan with `run plan PROJECT`, then use `run preview PROJECT PREVIEW.mp4` when requested or helpful and `run render PROJECT OUTPUT.mp4` for the final. Use unique output names. Report the actual path, duration, size and audio selection. Never overwrite sources. No media upload. Use content analysis only when requested, with an available authorized tool. The renderer does no semantic analysis.

Example removing two source ranges and keeping the rest in order

    {"version":1,"panels":[{"clips":[{"file":"/media/input.mov","remove":[["0:12","0:18"],[30,36]]}]}]}

For a collage create one panel per simultaneous region. Each panel's clips play sequentially. A continuous panel holds one video. A rotating panel contains the changing clips. The longest complete panel determines duration. Shorter panels loop independently. Never multiply a pinned video's length by the number of changing clips. A single panel with multiple clips merges videos or creates a slideshow. One clip plus duration loops or trims.

- Each clip is a path or an object with file. Videos accept start and end, or remove ranges in original time. Times are seconds or colon times. Photos take seconds (default 5).
- Optional panel rect is [left,top,width,height] in fractions of the canvas, otherwise auto grid. Later panels overlay earlier ones. Fit is contain (default) or cover, set globally or per panel.
- Project options include size [1920,1080] (default), fps 30, codec hevc (default) or h264, duration in seconds, and audio as a one-based panel number or 0 for silence. Default is panel 1 when audible, otherwise silent. Confirm ambiguous sound choices.
- Export at 1080p (leave size out, or [1080,1920] for a vertical canvas) whatever the sources' resolution. Use 4K or any other size only when the user asks for it.
- Every clip in the audio panel is brought to the same loudness (-16 LUFS, one fixed gain per clip measured over its used range, then a peak limiter). This is the default. Set normalize to false only when the user wants the sound as recorded. Output is SDR-oriented MP4 with optional stereo AAC. Avoid promising HDR, subtitle or metadata preservation.
- For a reusable layout replace every source path with slot strings $1, $2 and so on. Append --files followed by the replacement paths to plan, preview or render. See templates/two-pins.json. Save new user templates in the private .runtime/projects folder outside Git.
- If a file is unsupported or unexpectedly silent, identify it and explain what failed. Do not omit it silently. Check available scratch space for intermediate panel videos before long jobs. Preview limits the canvas to 720 pixels on its long edge and the output to ten seconds.

The first version supports visual panel arrangement and time-based cuts. It has no frame timeline, GIF tool, metadata editor, queue or built-in scene recognition yet. Distinguish requested features from working commands.
