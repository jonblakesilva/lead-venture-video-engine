# Automatic camera plans for shorts

Start with synchronized local recordings of the same event. Camera zero supplies the entire mixed soundtrack. Give each participant an isolated, level-matched mono microphone recording with silence preserved. Each camera follows the participant on its assigned microphone. With a single mixed track, use the single-camera framing workflow below. Voice activity alone cannot identify who is on screen.

Use Python 3.11+, Pillow, FFmpeg and ffprobe. Install the optional speech detector with `python -m pip install -r requirements-director.txt`. The detector and renderer run locally.

## Prepare a project

Put all inputs and plans in the same private directory under out/. Paths are relative to the manifest and must stay inside that directory. Example out/show/project.json

```json
{
  "cameras": [
    {"video":"host-with-mix.mp4","mic":"host.wav"},
    {"video":"guest.mp4","mic":"guest.wav","gainDb":0}
  ]
}
```

For one camera use `{"cameras":[{"video":"edited.mkv"}]}`. Omitting mic analyzes that video's first audio stream. Equal durations alone do not guarantee sync. Align recordings before planning. Use one to six sources, with an optional gainDb adjustment between −18 and 18 for detection only.

```sh
python scripts/director.py plan out/show/project.json out/show/plan.json
python scripts/director.py preview out/show/plan.json out/show/preview.mp4
```

The detector checks speech in 20 ms windows at 16 kHz. A challenger needs a sustained 6 dB advantage over the next channel for 240 ms above a −43 dBFS gate. The edit holds the last camera through silence or close ties. Shots normally last at least 1.2 seconds. A new speaker at the beginning can replace the opening shot. Mic bleed, unequal gain, background speech and simultaneous voices can cause missed or incorrect switches.

Review the 360×640 preview. In shots, edit start times in seconds and zero-based camera numbers. The first start must be zero. The following shot defines the previous end. Optional zoom is 1 to 1.35 and focusX is 0 to 100 percent of the excess width. Change approved to true only after reviewing the chosen plan.

```sh
python scripts/director.py render out/show/plan.json out/show/program.mp4
```

The program is a 1080×1920 edit at 30 fps. All camera changes are visual. The master audio is encoded once without mixing in the isolated mics. Use the same transcript for captions since the duration and spoken order are preserved. After mistake removal, use the cleaned intermediate and its edited.json together. Apply identical cuts to every camera and microphone before multicamera planning.

## Try three framing plans

```sh
python scripts/direction.py out/show/plan.json out/show/edited.json
python scripts/director.py preview out/show/plan.interview.json out/show/interview.mp4
```

Interview moves in 12% at sentence boundaries, including the answer after a question. Rhythm alternates up to 18% at more frequent phrase boundaries. Restrained uses a 6% change in the latter part of the clip where timing permits. All three preserve camera handoffs and reset approval. A short clip may lack room for a framing change. Review each crop for headroom and gestures. The proposals change framing only. They do not rewrite dialogue or invent supporting footage.

## Local validation

Two private single-camera recordings produced one camera each. A staged fixture routed speech to alternating microphone tracks at 1.80 and 4.60 seconds. Switch suggestions appeared at 1.82 and 4.62 seconds. An automated two-color test checks the decoded picture and the master audio frequency after the switch. These checks do not measure performance in a real multi-speaker room.

The [WebRTC VAD wheel](https://github.com/daanzu/py-webrtcvad-wheels/blob/master/LICENSE) includes MIT wrapper and BSD-style WebRTC license terms. The dependency is installed separately. No model weights, recordings or third-party source are bundled.
