# Video engine architecture

Lead Venture Video Engine owns creative direction, brand profiles, scene selection, edit plans and review. Remotion renders React scenes; HyperFrames renders HTML compositions through an adapter. Whisper produces word timestamps and FFmpeg processes footage.

## Modules

| Module | Contract | Status |
| --- | --- | --- |
| Reference style | Style profile JSON measured from reference footage | Built; confirm by eye |
| Brand memory | Local JSON profile, explicit selection | brand.config.json plus profiles |
| Template marketplace | Manifest with source, license and entry point | Local importer; no marketplace |
| Smart B-roll | Timed visual suggestions linked to transcript evidence | Manual plan |
| Batch production | Up to ten local render jobs | Tested |
| Platform exports | Named dimensions and safe-zone guidance | Vertical, square, landscape |
| AI video director | Structured review checklist and revision plan | Agent skill |
| HyperFrames | Renderer adapter with pinned version and render test | Built |

Never download or execute arbitrary marketplace code automatically. Review licenses and source first. Never commit private reference footage, customer assets or API credentials.
