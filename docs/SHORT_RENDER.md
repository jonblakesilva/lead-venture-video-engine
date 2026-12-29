# Branded footage rendering
Put a clip in public/ and transcribe it. Generate props:
```sh
python scripts/prepare_short.py public/clip.mp4 transcript.json profiles/lead-venture.example.json short-props.json
npx remotion render src/index.tsx Short out/short.mp4 --props=short-props.json
```
The Short composition uses source duration, synchronized word highlights, configurable brand colors and a manually selected horizontal crop focus. Set layout to split and add timed visual scenes in props to use the upper graphics panel. For automatic framing, run scripts/track_speaker.py and pass --focus. Visuals accept mode panel, full, pip or float. Caption styles: educational, energy, premium, karaoke, stack, boxed. The same props work with the Square and Landscape compositions. Preview before rendering.

## The hook title
The hook title is at most 3 lines in tall and square frames and 2 lines in wide ones. A longer title gets smaller type (62 down to 36, scaled to the frame) so it stays off the face. A title that already fits looks as it did. The sizing is in src/hookFit.ts, and export_platforms.py reads the same numbers to decide which shapes are safe. A title too long even at the smallest size is refused for the other shapes: shorten the hook in the props.

## Graphics from what is said
scripts/run.py floats graphics over the speaker when the words call for one: a number, a review count, steps, a timeline, a message. scripts/overlay_plan.py picks them from the transcript, keeps them off the face and writes what it added and why to work/short-NN-overlays.json. `--overlays basic` shows spoken money and percent figures only. `--overlays off` shows none. Check each one against the words.

## Other shapes for the feed
A finished vertical short can also be made in the shape each placement shows best:
```sh
python scripts/export_platforms.py out/runs/NAME/shorts/short-01-youtube.mp4 out/runs/NAME/shorts --shape feed square wide --props out/runs/NAME/work/short-01-props.json
```
| Shape | Size | For | How it is made |
| --- | --- | --- | --- |
| vertical | 1080x1920 | Reels, TikTok, YouTube Shorts | The default. One file per platform, as before. |
| feed | 1080x1350 | Facebook and Instagram feed, LinkedIn | Drawn again from the props (`Short` at 1080x1350), so the hook, logo and captions are laid out for that frame. |
| square | 1080x1080 | LinkedIn and Facebook where square is preferred | Cut from the feed picture. Only for full-frame shorts with no lower third, progress bar or unchecked graphics. |
| wide | 1920x1080 | YouTube, LinkedIn, X | Drawn again with `Landscape`. Widescreen footage only. |

Files are named `short-01-feed.mp4`, `short-01-square.mp4` and `short-01-wide.mp4`. The sound is copied from the finished short, so loudness does not change. A plain crop of the vertical video is never used: the logo, hook title and captions span more rows than a 4:5 frame has. A shape that would look wrong (the hook over the logo or the face, graphics at the edge) is skipped and the reason is printed. Each feed or wide file is one more render, about as long as the short took. Run one at a time.

In the one command: `python scripts/run.py footage.mp4 --shapes feed square wide` makes them after each short and writes them next to it in `out/runs/NAME/shorts/`. The schedule lists them per post as `files` (`{"vertical": ..., "feed": ...}`), `media` stays the vertical file, and social_drafts.py sends each platform its best shape, uploading each file once. Skipped shapes and their reasons are in the notes on the review page. With `--variations 3` the shapes are made for the scheduled style only, or for all three with `--post-all`.

From Python: `export_platforms.export_shapes(short_mp4, out_dir, props, shapes)` returns `{shape: path or None, 'skipped': {shape: reason}}`. `BEST_SHAPE` lists the shapes each platform should get, best first, and `best_file(platform, files)` picks the first one that was made. Watch every new shape before it goes out.
