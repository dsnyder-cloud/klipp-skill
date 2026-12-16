# Klipp skill

A skill for AI assistants. It lets your AI edit video files on your Mac when you describe what
you want in plain words:

- **Cut** parts out of a video, or keep just one part
- **Merge** several clips into one video
- **Collages:** several videos side by side or in a grid, playing at the same time
- **Photo slideshows** from a set of pictures
- **Loop** a short clip to a set length
- **Convert** a video to MP4
- **Klipp Studio:** a simple visual workspace in your browser, for arranging clips yourself

Everything happens on your Mac. Nothing is uploaded, and no account or API key is needed.
To get videos from websites first, use the companion
[video skill](https://github.com/dsnyder-cloud/video-skill); its downloads can go straight into Klipp.

## What you need

- A **Mac with Apple silicon** (M1 or newer). Setup doesn't work on Intel Macs, Windows or Linux yet.
- An AI assistant that uses skills and can run commands on your Mac, such as:
  - **Claude Code** (in the Terminal, or the Code tab of the Claude desktop app)
  - **Codex** (OpenAI's coding assistant)
- About 500 MB of free space for the skill's own copy of ffmpeg, plus room for your videos.

## Install (about 5 minutes)

1. **Download the skill.** On this page, click the green **Code** button, then **Download ZIP**.
   Open the ZIP, and move the `klipp-skill` folder somewhere it can stay, for example your
   Documents folder. If you know git, you can clone the repository instead.

2. **Open Terminal.** Press Command + Space, type `Terminal` and press Return.

3. **Run the installer.** Type `sh ` (with a space after it), drag the `install.sh` file
   from the `klipp-skill` folder into the Terminal window, and press Return.
   It downloads ffmpeg, the video tool Klipp uses, into the skill's own folder, and adds
   the skill to Claude Code and Codex. Nothing else on your Mac is changed.
   If your Mac asks to install the "command line developer tools", click **Install**, wait
   for it to finish, then run the installer again.

4. **Start a new chat** in your AI assistant.

## Use it

Ask in plain words, and give the full location of your files (you can drag a file into the
chat or Terminal to paste its location):

- "Cut 0:12 to 0:18 out of /Users/me/Movies/party.mov."
- "Merge these three clips into one video: …"
- "Make a collage: party.mov on the left, and these two clips stacked on the right."
- "Make a slideshow of the photos in /Users/me/Pictures/Trip, 4 seconds each."
- "Loop this clip to 30 seconds: …"
- "Open Klipp Studio."

Klipp never changes your original files: it always saves a new MP4 and tells you where.
Finished videos are 1080p unless you ask for another size, and the sound of each clip is
evened out so nothing is much louder than the rest. Klipp Studio saves its exports in the
`Exports` folder inside the skill's folder.

## Other AI assistants

Any assistant that can read files and run commands on your Mac can use the skill. After step 3,
tell it: "Read and follow the instructions in `<the klipp-skill folder>/klipp/SKILL.md`; its
`../run` means `<the klipp-skill folder>/run`."

## Update or remove

- **Update:** download the new ZIP and replace the folder (move your `Exports` folder out
  first if you want to keep it). Run `install.sh` again.
- **Remove:** delete the `klipp-skill` folder, and the `klipp` folders in `~/.claude/skills`
  and `~/.codex/skills`.

## How it works (for the curious)

- `run` is the launcher: `./run doctor` checks the tools, `./run` opens Klipp Studio,
  `./run studio FILE …` opens it with files, and `./run plan`, `preview` and `render` work on
  a small JSON project that describes the edit (see `klipp/SKILL.md` and `klipp/templates/`).
- Every panel is prepared in parallel, then arranged and encoded once. On Macs the final
  encode uses the Mac's hardware video encoder. Big projects need free disk space for
  temporary files.
- It uses your Mac's built-in Python 3 (3.9 or newer) and the ffmpeg in `.runtime/`.
- Tests: `python3 -B tests/check.py` (with `.runtime/env/bin` on your PATH).
- `codex-stub.md` and `AGENTS.md` are the maintainer's own setup notes; `install.sh` writes
  your skill files.

## Credits and licence

The engine is a new implementation inspired by the Klipp app for Mac; the app isn't needed.
MIT licence, see `LICENSE`.
