# Content Multiplier 3X
Prepare Short props for each approved clip using scripts/prepare_short.py. Combine them into a JSON array of objects with name and props. Run:
```sh
python scripts/variants.py clip-props.json out/jobs --count 3
node scripts/batch.mjs out/jobs/jobs-001.json
```
Repeat for each generated job file. Ten approved clips produce thirty jobs in three batches. No guarantee a ten-minute recording contains ten worthwhile clips.
Educational uses split graphics when supplied; energy uses stronger zoom and bold captions; premium uses restrained zoom and smaller captions. These are styling presets. For three edits that each make their own choices from the transcript, use scripts/creative_plans.py (see TOOLS.md). Agents can customize timed visuals and other props for each job. Hooks must preserve meaning; never fabricate spoken words. Review all outputs. No auto-publishing.
