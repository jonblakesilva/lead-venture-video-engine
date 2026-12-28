# Static audit
Reviewed current index, captions, batch runner, brand profile, prepare_short, requirements and checklist. Not an executed integration audit.
- Critical: CI currently needs explicit verification of Short and Long compositions, not just Demo. Add render smoke tests and check results.
- High: captions use a fixed 320px bottom margin even for landscape; needs responsive layout and gap handling.
- High: batch runner stops on first failure and has no resume or per-job status; add durable report.
- High: Pillow missing from requirements; add dependency.
- High: brand profile provisional, fonts not bundled; confirm assets and license.
- Medium: variations are presets, not independently planned edits; graphics absent unless supplied.
- Medium: quote and carousel renderers need real text-fit, contrast and photo crop tests.
- Medium: no live creator research, reference importer, dashboard, tracking or HyperFrames adapter.
- Release blocker: no verified end-to-end render or selected repository license.
