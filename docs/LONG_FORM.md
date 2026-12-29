# Long-form repurposing

Inspired by Riverside Magic Clips, OpusClip and Descript. These are product references, not integrations or copied code.

## Workflow
1. Import a local MP4 or audio/video export from any recorder.
2. Transcribe with scripts/transcribe.py.
3. Run scripts/clip_candidates.py to create transcript windows.
4. Have any coding agent review candidates for standalone meaning, strong opening, payoff, factual context and clean boundaries.
5. Save approved clips using the example plan.
6. Run scripts/export_clips.py to export source-aspect clips.
7. Re-transcribe each clip and apply branded Remotion scenes, captions and vertical framing.
8. Review every clip before publishing.

Candidate windows are heuristic, not AI-selected viral moments. Source-aspect exports preserve framing; reframe to vertical with track_speaker.py and the Short composition.

## Roadmap
- Built-in speaker diarization
- Screen-share layouts
- Topic and chapter detection
- Semantic highlight selection and duplicate detection
- Hook suggestions, titles and social descriptions
- Brand-aware B-roll and animated explanations
- Batch review, export and optional publishing adapters
