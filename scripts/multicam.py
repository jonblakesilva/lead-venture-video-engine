"""Plan camera switches for synced multi-camera footage.

Each angle is a video that starts at the same moment. When every angle carries its own speaker's
microphone, the louder microphone decides who is on screen; or pass a diarization file that says
who is speaking. The result is a cut plan for review. Nothing is rendered here: after approval,
prepare_long.py --multicam adds the angles and cuts to the LongVideo props.

Usage:
  python scripts/multicam.py plan.json public/host.mp4 public/guest.mp4 [--wide public/wide.mp4]
  python scripts/multicam.py plan.json public/a.mp4 public/b.mp4 --diarization turns.json --map HOST=0 GUEST=1
"""
import argparse, array, json, math, subprocess, sys
from pathlib import Path

RATE = 8000


def loudness(path, window=0.25):
    """RMS level in dB for each window of the file's first audio stream."""
    proc = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-map', '0:a:0', '-ac', '1', '-ar', str(RATE), '-f', 's16le', '-'], capture_output=True)
    if proc.returncode != 0:
        raise SystemExit(f'No readable audio in {path}: ' + proc.stderr.decode(errors='replace').strip()[-200:])
    samples = array.array('h')
    samples.frombytes(proc.stdout[:len(proc.stdout) // 2 * 2])
    if sys.byteorder == 'big':
        samples.byteswap()
    step = max(1, int(RATE * window))
    out = []
    for i in range(0, len(samples), step):
        chunk = samples[i:i + step]
        rms = math.sqrt(sum(s * s for s in chunk) / len(chunk)) if len(chunk) else 0.0
        out.append(20 * math.log10(max(rms, 1.0) / 32768))
    return out


def speakers_from_levels(levels, margin=6.0, floor=-45.0):
    """For each window: index of the clearly loudest angle, -1 for silence, -2 when two people overlap."""
    n = min(len(l) for l in levels)
    out = []
    for i in range(n):
        ranked = sorted(((l[i], k) for k, l in enumerate(levels)), reverse=True)
        if ranked[0][0] < floor:
            out.append(-1)
        elif len(ranked) > 1 and ranked[0][0] - ranked[1][0] < margin and ranked[1][0] >= floor:
            out.append(-2)
        else:
            out.append(ranked[0][1])
    return out


def speakers_from_diarization(turns, mapping, duration, window=0.25):
    out = [-1] * int(math.ceil(duration / window))
    for t in turns:
        angle = mapping.get(str(t['speaker']))
        if angle is None:
            continue
        for i in range(int(float(t['start']) / window), min(len(out), int(math.ceil(float(t['end']) / window)))):
            out[i] = -2 if out[i] not in (-1, angle) else angle
    return out


def plan_cuts(active, window=0.25, min_shot=2.0, wide=None, wide_after=1.5, start_angle=0):
    """Turn per-window speakers into cuts [{start, angle, reason}].

    A switch needs the new speaker to hold for 0.75s (so a cough does not cut), shots last at least
    `min_shot` seconds, and the wide angle, when given, covers overlap or silence longer than
    `wide_after` seconds.
    """
    need = max(1, round(0.75 / window))
    cuts = [{'start': 0.0, 'angle': start_angle, 'reason': 'opening shot'}]
    current, since = start_angle, 0
    for i, s in enumerate(active):
        target, reason = current, ''
        if s >= 0 and s != current:
            if all(x == s for x in active[i:i + need]) and len(active[i:i + need]) == need:
                target, reason = s, 'speaker change'
        elif s < 0 and wide is not None and current != wide:
            run = max(1, round(wide_after / window))
            if all(x < 0 for x in active[i:i + run]) and len(active[i:i + run]) == run:
                target, reason = wide, 'overlap' if s == -2 else 'pause'
        if target != current and (i - since) * window >= min_shot:
            cuts.append({'start': round(i * window, 3), 'angle': target, 'reason': reason})
            current, since = target, i
    return cuts


def duration_of(path):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)], text=True))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('output'); p.add_argument('angles', nargs='+')
    p.add_argument('--wide', help='Wide shot used for overlap and pauses')
    p.add_argument('--diarization', help='JSON list of {start, end, speaker}')
    p.add_argument('--map', nargs='*', default=[], help='SPEAKER=angle index pairs for --diarization')
    p.add_argument('--min-shot', type=float, default=2.0); p.add_argument('--margin', type=float, default=6.0)
    a = p.parse_args(argv)
    if len(a.angles) < 2 and not a.wide:
        raise SystemExit('Give at least two angles')
    public = Path('public').resolve()
    files = [Path(x).resolve() for x in a.angles + ([a.wide] if a.wide else [])]
    for f in files:
        if not f.is_file() or not f.is_relative_to(public):
            raise SystemExit(f'Put footage under public/: {f}')
    durations = [duration_of(f) for f in files]
    if max(durations) - min(durations) > 1.0:
        print(f'Warning: angle lengths differ by {max(durations) - min(durations):.1f}s. Angles must start in sync.', file=sys.stderr)
    window = 0.25
    if a.diarization:
        mapping = {k: int(v) for k, v in (m.split('=', 1) for m in a.map)}
        active = speakers_from_diarization(json.loads(Path(a.diarization).read_text()), mapping, min(durations), window)
        method = 'diarization'
    else:
        active = speakers_from_levels([loudness(f, window) for f in files[:len(a.angles)]], a.margin)
        method = 'microphone level per angle'
    wide = len(a.angles) if a.wide else None
    cuts = plan_cuts(active, window, a.min_shot, wide)
    plan = {'review_required': True, 'approved': False, 'method': method, 'durationSeconds': round(min(durations), 3),
            'angles': [f.relative_to(public).as_posix() for f in files], 'cuts': cuts,
            'note': 'Angle 0 supplies the video and audio unless prepare_long.py is given --audio. Check sync and every cut, then set approved=true.'}
    Path(a.output).write_text(json.dumps(plan, indent=2))
    print(f'{len(cuts)} shots planned by {method}; review before use')


if __name__ == '__main__':
    main()
