# Rich media workflow
Install optional dependencies with pip install -r requirements-media.txt. FFmpeg required. Background removal may download model weights on first use. Review model licenses before distribution.
- Extract candidate portraits: python scripts/extract_faces.py public/video.mp4 out/faces. Largest frontal face per sampled frame, not identity recognition; approve correct speaker manually.
- Remove background: python scripts/remove_background.py portrait.jpg cutout.png.
- Audiogram: python scripts/motion_media.py card.png out/audio.mp4 --audio clip.wav --seconds 30.
- Animated quote: python scripts/motion_media.py card.png out/quote.mp4 --seconds 8. Initial motion is a slow zoom, not kinetic text.
- Infographic: python scripts/infographic.py data.json profiles/lead-venture.example.json out/chart.png --font LICENSED_TTF. Plan requires approved, title, unit, values array of label/value/source. Use comparable units and verified numbers.
Background removal is untested; the rest pass the integration test on synthetic footage. No automatic identity matching or publishing.
