---
description: Turn one video into shorts, cards and a posting schedule
---

1. Ask which video file to use if it was not given.
2. Follow `.agents/skills/raw-to-posts/SKILL.md`. The first pass is `python scripts/run.py VIDEO --name NAME --speaker "Name"`. Add `--skip long` for a quick first try.
3. Wait for it to finish. Do not start a second render while one is running.
4. Open `out/runs/NAME/index.html` yourself and check each short: the opening line makes sense alone, it does not stop mid-list, names are spelled right. Fix names by adding them to `vocabulary` in `brand.config.json` and running the command again.
5. List any claims with numbers for the person to confirm, word for word.
6. Tell the person to review at `http://127.0.0.1:8780` and approve. Never set `"approved": true` yourself.
