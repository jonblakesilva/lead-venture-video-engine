# Upstream research
Reviewed public project descriptions, not full source audits. No upstream code copied.
| Project | Reuse target | Priority |
|---|---|---|
| [HyperFrames](https://github.com/heygen-com/hyperframes) | HTML rendering, reference remake, agent skills | P0 |
| [OpenMotion](https://github.com/nexu-io/openmotion) | Brand kits, reference motion, motion guides | P0 |
| [Cutroom](https://github.com/HarshyChoc/cutroom) | JSON edit plans, captions, QC stills | P0 |
| [AutoBroll](https://github.com/andriidrok1/autobroll) | Take ordering, duplicate detection, B-roll | P1 |
| [Remotion Shorts Skill](https://github.com/social-media-skills/remotion-shorts-skill) | Safe zones, review sheets, sound cues | P1 |
| [OpenVideo](https://github.com/clawnify/OpenVideo) | Timeline and editable JSON | P2 |
| [givemotion](https://github.com/givemotion/givemotion) | Alternative motion renderer | P2 |

Before adopting code, inspect the pinned revision, license, notices, dependencies and asset rights. Prefer adapters to forks. HyperFrames advertises Apache-2.0; Cutroom and givemotion advertise MIT. Verify actual license files before redistribution.

## Local studio dependency review

Checked the GitHub READMEs and LICENSE files of [HyperFrames](https://github.com/heygen-com/hyperframes/blob/main/LICENSE) and [OpenCV](https://github.com/opencv/opencv/blob/4.x/LICENSE) (Apache 2.0), plus Cutroom and AutoBroll (MIT). Chose the official HyperFrames CLI for timeline capture and OpenCV for optional face detection. No source copied from those projects. HyperFrames 0.10.80 also declares Apache-2.0 on npm. The OpenCV Python wrapper carries MIT terms and the frontal face cascade carries its own Intel notice. Keep those notices with any redistributed assets. Cutroom's JSON plans and AutoBroll's take organization informed the comparison. No third-party templates, samples or models were vendored. This review does not cover every transitive dependency or grant commercial Remotion rights.
