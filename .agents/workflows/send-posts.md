---
description: Check an approved schedule and help the person send it
---

1. Run `python scripts/social_drafts.py plan out/runs/NAME/schedule.json`. This sends nothing. Show the summary: how many posts, which platforms, what was skipped and why.
2. If the schedule is not approved, stop and say so. Never approve it yourself.
3. The person presses "Save as drafts" or "Schedule posts" in the app. Do not run the command with `--send` or `--schedule` unless the person tells you to in this chat, naming the run.
4. Afterwards run `python scripts/learn.py log out/runs/NAME` if the app did not record the posts.
