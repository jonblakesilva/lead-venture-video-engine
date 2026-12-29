# Editing instructions
Use the brand profile and reusable scenes. Inspect the source footage and transcript before making claims. Create a timed scene plan. Never invent metrics or testimonials. Render, inspect frames and listen to audio before calling an edit finished. Keep private footage and secrets out of Git. Document untested features and check third-party licenses.

For long-form footage, read docs/LONG_FORM.md and .agents/skills/long-form-clipping/SKILL.md. Preserve context and require approved clip plans. See docs/AI_COMPATIBILITY.md for agent entry points.

For full-length edits, use docs/LONG_EDIT.md and .agents/skills/long-form-editing/SKILL.md. Use the edited timeline for all timestamps and review a preview before full render.

To turn raw footage into finished posts, follow .agents/skills/raw-to-posts/SKILL.md. scripts/run.py does the first pass; you improve its picks before a person approves.

## Start here
- Setup: `python scripts/doctor.py` says what is ready and how to fix what is not. docs/FIRST_RUN.md is the full first batch.
- The app: `python scripts/app.py --open` (drop a video, review, approve, send). docs/APP.md.
- Connecting the social planner: the person does it in the app's Connect card. docs/CONNECT.md. Never ask for, read or type the key.
- Editors: docs/EDITORS.md. Slash commands live in .agents/workflows (`/setup`, `/make-posts`, `/send-posts`). Always-on rules are in .agents/rules/safety.md.

## Hard rules
Never post, schedule or approve anything yourself. Never invent numbers or quotes. Never commit footage, faces, client images or keys. One render at a time.

