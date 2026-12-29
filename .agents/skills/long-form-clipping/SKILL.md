---
name: long-form-clipping
description: Turn long videos into standalone short clips using transcript evidence and approved edits.
---
Read docs/LONG_FORM.md. Transcribe source, generate candidate windows, then review the full transcript and adjust boundaries to preserve complete thoughts. Score each one with docs/CLIP_SCORING.md, and extend any clip whose ending is marked complete: false. Do not invent quotes, claims, or timestamps. Avoid misleading cuts. Save candidates in the example JSON format. Ask for approval or use explicit user authorization before setting approved=true. Export approved clips, re-transcribe, apply brand scenes and captions, and inspect each render. Provide titles and descriptions grounded in the clip. Never promise virality.
