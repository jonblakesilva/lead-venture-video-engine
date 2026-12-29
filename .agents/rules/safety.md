---
trigger: always_on
description: Rules that always apply in this project
---

# Always

- Never post, schedule or send anything. A person approves the schedule on the review page and presses the send button themselves.
- Never read, print, log or commit keys or tokens. Never put a key in a file inside this folder. Connecting is done by the person in the app's Connect card.
- Never invent numbers, quotes, results or testimonials. Words on cards and captions come from the transcript.
- Never commit footage, faces, client images, `public/library/`, `learn/`, `out/` or `social.accounts.json`.
- Client images stay held until the owner clears them with `scripts/assets.py approve`.
- One render at a time. Two at once can run out of memory.
- After changing code, run `python -m unittest discover -s tests` and `npx tsc --noEmit` before saying it works.
