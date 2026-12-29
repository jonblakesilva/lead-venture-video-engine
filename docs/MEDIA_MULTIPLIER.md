# Media multiplier
Start with `scripts/content_pack.py`: one command drafts quote cards and a carousel from a recording, in the speaker's exact words, with your logo. Its picks are a first draft, so choose the lines yourself in plan.json. The tools below give more layouts.

Use approved clips and transcript quotes to create six photo-aware card layouts: editorial headshot, split portrait, cinematic photo, magazine photo banner, minimal and statement. Four aspect ratios: portrait 4:5, square 1:1, story 9:16, landscape 16:9. Use a real approved headshot or frame from the source video; never invent a person's likeness or imply endorsement. Set photo to a path relative to public/ and photo_approved=true after review. Missing photos fall back to text layouts.
Install Pillow (pip install Pillow). Supply a licensed local TTF:
python scripts/quote_studio.py quote-plan.json profiles/lead-venture.example.json out/cards --font /path/to/font.ttf --size portrait
Repeat with other sizes. Inspect crops, text fit, contrast and attribution. No automatic publishing. 
## Additional media formats
Available: carousels, audiograms, animated quotes, infographics and grounded platform copy (multiply_content.py). Planned: newsletter graphics and thumbnail text variants. Prefer unique useful content over flooding feeds with duplicates.
