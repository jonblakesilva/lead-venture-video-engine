# Content Multiplier 3X
Prepare Short props for each approved clip using scripts/prepare_short.py. Combine them into a JSON array of objects with name and props. Run:
```sh
python scripts/variants.py clip-props.json out/jobs --count 3
node scripts/batch.mjs out/jobs/jobs-001.json
```
Repeat for each generated job file. Ten approved clips produce thirty jobs in three batches. No guarantee a ten-minute recording contains ten worthwhile clips.
Educational uses split graphics when supplied; energy uses stronger zoom and bold captions; premium uses restrained zoom and smaller captions. These are styling presets. For three edits that each make their own choices from the transcript, use scripts/creative_plans.py (see TOOLS.md). Agents can customize timed visuals and other props for each job. Hooks must preserve meaning; never fabricate spoken words. Review all outputs. No auto-publishing.

## In the one command
```sh
python scripts/run.py footage.mp4 --variations 3
```
Each picked short is rendered in the three presets (`preset()` in scripts/variants.py, the same code the job files use): `short-01-educational`, `short-01-energy`, `short-01-premium`, each with its platform copies. Same cut, same words, same hook and floating graphics. It takes about three times as long. With `--style split`, only educational keeps the panel.

Only one style of each short is scheduled: the one your results favor, or energy until there are enough results. The other two are in schedule.json with `"include": false` and `"alternate": true`. On the review page the three play side by side. Pick another one to post, or tick "Post all three on different days" and the other two go on the next free days. `--post-all` does that from the start and makes `--shapes` for all three.

Each post records its `variant`. After you add results, `python scripts/learn.py report` shows "Shorts variation" and the next run uses the winner.
