# AI compatibility

The project uses ordinary files, Python, Node.js and FFmpeg, with no required proprietary model API. Any coding agent with local shell and file access can follow AGENTS.md and the skills.

| Agent | Entry point |
| --- | --- |
| Codex | AGENTS.md |
| Claude Code | CLAUDE.md |
| Gemini CLI | GEMINI.md |
| Cursor | AGENTS.md or manually attach instructions |
| Other agents | Read AGENTS.md and relevant SKILL.md |

Chat-only assistants can generate edit-plan JSON but need a local runner to render. No claim of tested compatibility with every agent. Optional model APIs should be adapters, with credentials in environment variables and no secrets committed.

For step-by-step use in each editor, slash commands and VS Code tasks, see [EDITORS.md](EDITORS.md).
