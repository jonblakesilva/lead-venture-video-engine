"""Even out speech that changes volume partway through a recording (a phone switching microphones,
turning away from the camera). Each spoken phrase is brought to the same level using the transcript,
and gain only changes inside pauses, so words never pump. The picture is copied untouched.

Usage: python scripts/level_speech.py video.mp4 transcript.json leveled.mp4 [--target -20] [--max-gain 34]
"""
import argparse, json, subprocess
from pathlib import Path

RATE = 48000


def phrases(words, gap=0.25, longest=6.0):
    out = []
    for w in words:
        s, e = float(w['start']), float(w['end'])
        if out and s - out[-1][1] < gap and e - out[-1][0] < longest:
            out[-1][1] = e
        else:
            out.append([s, e])
    return out


def gains(levels, target=-20.0, max_gain=34.0, max_cut=12.0):
    """Gain in dB for each phrase level. None marks a phrase with no usable sound."""
    return [0.0 if v is None else max(-max_cut, min(max_gain, target - v)) for v in levels]


def step(levels):
    """Largest lasting change in level: compares the typical level before and after each phrase."""
    import statistics as st
    v = [x for x in levels if x is not None]
    best = 0.0
    for i in range(3, len(v) - 2):
        d = st.median(v[i:]) - st.median(v[:i])
        if abs(d) > abs(best):
            best = d
    return best


def drop(video, words):
    """Largest lasting change in speech level across a recording, in dB. Near zero is normal."""
    import numpy as np
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-map', '0:a:0', '-ac', '1', '-ar', '8000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    levels = []
    for s, e in phrases(words):
        part = x[int(s * 8000):int(e * 8000)]
        rms = float(np.sqrt(np.mean(part ** 2))) if len(part) else 0
        levels.append(20 * np.log10(rms) if rms > 1e-4 else None)
    return step(levels) if len(levels) >= 6 else 0.0


def main(argv=None):
    import numpy as np
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('video'); p.add_argument('transcript'); p.add_argument('output')
    p.add_argument('--target', type=float, default=-20.0, help='Speech level in dB RMS')
    p.add_argument('--max-gain', type=float, default=34.0)
    a = p.parse_args(argv)
    if Path(a.video).resolve() == Path(a.output).resolve():
        p.error('Output must differ from input')
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', a.video, '-map', '0:a:0', '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    spans = phrases(json.loads(Path(a.transcript).read_text(encoding='utf-8'))['words'])
    if not spans or not len(x):
        raise SystemExit('No speech to level')
    levels = []
    for s, e in spans:
        part = x[int(s * RATE):int(e * RATE)]
        rms = float(np.sqrt(np.mean(part ** 2))) if len(part) else 0
        levels.append(20 * np.log10(rms) if rms > 1e-4 else None)
    g = gains(levels, a.target, a.max_gain)
    # Hold each gain across its phrase and move to the next one between phrases.
    at, val = [], []
    for (s, e), db in zip(spans, g):
        at += [s - 0.02, e + 0.02]; val += [db, db]
    at = np.maximum.accumulate(np.array(at))
    y = x * (10 ** (np.interp(np.arange(len(x)) / RATE, at, val) / 20)).astype(np.float32)
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.video, '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', '-', '-map', '0:v:0?', '-map', '1:a',
                        '-c:v', 'copy', '-af', 'highpass=f=75,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120,alimiter=limit=0.84:level=false', '-c:a', 'aac', '-b:a', '256k', a.output], input=y.tobytes())
    if r.returncode:
        raise SystemExit('FFmpeg could not write the leveled video')
    print(f'{len(spans)} phrases leveled. Gain ranged from {min(g):+.0f} to {max(g):+.0f} dB.')
    if abs(step(levels)) >= 10:
        print(f'The recording changes volume by about {abs(step(levels)):.0f} dB partway through. Check the microphone before the next take.')


if __name__ == '__main__':
    main()
