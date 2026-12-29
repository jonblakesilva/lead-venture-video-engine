# Using this in VS Code, Antigravity, Cursor, Claude Code or Codex

The project works the same in every editor. Each one just reads its instructions from a different file, and they are all already here.

## Easiest: no editor needed

Double-click `Start on Mac.command` or `Start on Windows.bat` (Linux: `./start.sh`). It installs what is missing, checks the computer and opens the app.

## Any editor: three steps

1. Open this folder.
2. Open a terminal in the editor and run `npm run setup`. It installs everything and runs the setup check.
3. Run `npm run app`. The app opens in your browser. Use the Connect card there to link your social planner ([how](CONNECT.md)).

Then follow [your first real batch](FIRST_RUN.md).

## VS Code

- Press `Ctrl+Shift+B` (Mac: `Cmd+Shift+B`) to open the app. That is the default task.
- All tasks: `Terminal` → `Run Task…`. They are numbered in the order you need them: **1. Install everything**, **2. Check this computer**, **3. Open the app**. Also: browse the asset library, show results, preview scenes, run the tests.
- The tasks live in `.vscode/tasks.json`.
- With an AI helper in VS Code (Copilot, Claude Code, Codex), it reads `AGENTS.md` or `CLAUDE.md` on its own.

## Antigravity

Antigravity is built on VS Code, so everything above works, tasks included.

- **Rules it reads on its own:** `AGENTS.md` and `GEMINI.md` at the top of the folder, plus `.agents/rules/safety.md`. The safety rules repeat the hard rules in `AGENTS.md`, so they apply either way.
- **Slash commands** (from `.agents/workflows/`):
  - `/setup` gets the computer ready and walks you to the Connect card
  - `/make-posts` turns one video into shorts, cards and a schedule, then checks its own picks
  - `/send-posts` shows exactly what will go out. You still press the send button
- **Skills** in `.agents/skills/` load when the task fits, for example `raw-to-posts`.
- **Good first message to the agent:** "Run /setup. Then run /make-posts on `path/to/video.mp4` with `--skip long`."
- If the agent asks to run commands, the ones in this project are safe to allow: `npm`, `python scripts/...`, `npx remotion`, `ffmpeg`. Do not give it your key. You paste that into the app yourself.

## Cursor

Reads `AGENTS.md`. Use the same first message as above without the slash commands: "Read AGENTS.md and docs/FIRST_RUN.md, then run the setup check."

## Claude Code

Reads `CLAUDE.md`, which points to `AGENTS.md`. Skills in `.agents/skills/` are plain files it can follow when asked: "Follow .agents/skills/raw-to-posts/SKILL.md on this video."

## Codex

Reads `AGENTS.md`.

## What every agent is told

- Never post, schedule or approve. You do that.
- Never read or type your key.
- Never invent numbers, quotes or testimonials.
- Never commit footage, faces, client images or keys.
- One render at a time.

## If something does not work

| What you see | What to do |
| --- | --- |
| `python` not found | Try `python3` in place of `python`, or install Python 3.11+ |
| A line marked FIX in the setup check | Run the command printed under it, then check again |
| The app says the port is busy | It is already open. Go to `http://127.0.0.1:8780`, or run `python scripts/app.py --port 8781` |
| A long video stops partway | Close other apps and try again, or add `--skip long` |
| Not sure if the planner is connected | Run `python scripts/connection.py status`. It never shows the key. `python scripts/connection.py forget` removes it |
| Slash commands do not show in Antigravity | Reopen the folder. Or just tell the agent: "Follow .agents/workflows/setup.md" |
