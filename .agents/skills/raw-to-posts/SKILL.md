---
name: raw-to-posts
description: Turn one raw recording into shorts, a full video, quote cards, a carousel and a posting schedule, then send approved posts to HighLevel. Use when someone hands over footage and wants finished content.
---
# Raw footage to scheduled posts

1. Run `python scripts/run.py FOOTAGE --speaker "NAME"`. It writes out/runs/NAME/ and never posts.
2. Improve the automatic picks before a person reviews them. The script chooses from wording and sound, so check:
   - work/cuts.json: every word it removed. Restore anything that changes the meaning.
   - work/clips.json: each short must make sense alone. Replace weak ones, delete the short's files and run again.
   - cards/plan.json: choose stronger quotes and highlights, then `python scripts/content_pack.py VIDEO work/edited.json out/runs/NAME/cards --check`.
   - work/short-NN-props.json: add overlays from the catalog (mode "float") where the speaker names a number, a step or a result. Only show words and numbers the speaker said.
3. Look at frames of every video and read every caption against the transcript.
4. The person opens out/runs/NAME/index.html, edits text and dates, and saves the approved schedule.json into the run folder.
5. Drafts: `python scripts/social_drafts.py plan out/runs/NAME/schedule.json --send`. Scheduled posts publish on their own, so add `--schedule` only when the person asked for scheduling and the schedule is approved.

Never invent a number, a result or a quote. Never approve the schedule yourself.
6. Supporting images: `python scripts/assets.py find WORDS --cleared` searches the asset library. Use only cleared items, and pass them with `assets.py export -o assets.json` then `support.py --assets assets.json`. Never clear client work yourself: the owner approves it.
7. After posts have been live for a few days, ask for each platform's export file and run `python scripts/learn.py import FILE --platform NAME`, then `report`. Do not type in numbers the person did not give you. run.py reads the result on the next run and says which defaults came from it.

