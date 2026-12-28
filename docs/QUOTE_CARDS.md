# Quote cards
Select exact short quotes from approved transcripts, preserve context and verify attribution. Store quote, source excerpt, clip ID and approval in the example plan. The script checks substring equality against the supplied excerpt, not the original recording; agent review is required.
Run python scripts/quote_cards.py quote-plan.json profiles/lead-venture.example.json out/quotes --count 3.
Outputs are 1080x1350 SVG files. Existing outputs are not overwritten. PNG export, image backgrounds, headshots, square and story formats are planned. Minimal uses a neutral palette; bold and premium currently share brand colors but differ in typography. Inspect text fit before publishing.
