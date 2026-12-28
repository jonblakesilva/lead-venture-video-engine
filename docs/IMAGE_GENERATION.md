# Image generation without a mandatory API
Prefer existing authorized assets, then native agent image tools if available, then manual import. Never enable paid API fallback without explicit approval.
- Google Antigravity: built-in image generation subagent supports Nano Banana; availability and quotas vary. https://antigravity.google/blog/nano-banana-3/ and https://antigravity.google/docs/plans/
- Codex: use native image generation if exposed in your client; otherwise generate in ChatGPT Images and import. Included usage is limited by plan; API-key billing is separate. https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan and https://help.openai.com/en/articles/11084440-images-in-chatgpt
- Claude, Gemini CLI, Cursor and other agents: use available authorized image tools or output an asset request for manual generation.
Save approved assets under public/assets/ and record provenance. Do not assume subscription access means unlimited free API calls. Do not scrape consumer interfaces or extract credentials.
