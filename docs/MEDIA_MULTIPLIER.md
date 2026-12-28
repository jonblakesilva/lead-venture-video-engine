# Media multiplier
Use approved clips and transcript quotes to create six photo-aware card layouts: editorial headshot, split portrait, cinematic photo, magazine photo banner, minimal and statement. Four aspect ratios: portrait 4:5, square 1:1, story 9:16, landscape 16:9. Use a real approved headshot or frame from the source video; never invent a person's likeness or imply endorsement. Set photo to a path relative to public/ and photo_approved=true after review. Missing photos fall back to text layouts.
Install Pillow (pip install Pillow). Supply a licensed local TTF:
python scripts/quote_studio.py quote-plan.json profiles/lead-venture.example.json out/cards --font /path/to/font.ttf --size portrait
Repeat with other sizes. Inspect crops, text fit, contrast and attribution. No automatic publishing. Code is untested.
## Additional media formats
Planned: carousel slides (hook, lessons, CTA), audiograms, animated quote reels, infographic summaries, thumbnail variants, newsletter graphics, GIFs, case study cards and platform-specific copy. Prefer unique useful content over flooding feeds with duplicates.
