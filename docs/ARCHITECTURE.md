# Video engine architecture

Lead Venture Video Engine owns creative direction, brand profiles, scene selection, edit plans and review. Remotion renders React scenes; HyperFrames is a proposed HTML renderer adapter. Whisper produces word timestamps and FFmpeg processes footage.

## Planned modules

| Module | Contract | Status |
| --- | --- | --- |
| Reference style | Style profile JSON from reviewed reference footage | Schema starter |
| Brand memory | Local JSON profile, explicit selection | Example profile |
| Template marketplace | Manifest with source, license and entry point | Manifest starter |
| Smart B-roll | Timed visual suggestions linked to transcript evidence | Manual plan |
| Batch production | Up to ten local render jobs | Existing untested script |
| Platform exports | Named dimensions and safe-zone guidance | Presets only |
| AI video director | Structured review checklist and revision plan | Agent skill |
| HyperFrames | Renderer adapter with pinned version and smoke test | Planned |

Never download or execute arbitrary marketplace code automatically. Review licenses and source first. Never commit private reference footage, customer assets or API credentials.
