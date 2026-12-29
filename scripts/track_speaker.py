"""Speaker tracking: turn face positions into smooth crop keyframes for the Short composition.

Samples the video with OpenCV's bundled Haar face detector (no model download, no identity
recognition), follows one face, then smooths the path with a dead zone and a speed limit so the
crop moves like a camera operator, not a jittery tracker. Always review the result; use --manual
to set keyframes by hand when detection is wrong.

Usage:
  python scripts/track_speaker.py public/clip.mp4 focus.json [--speaker largest|left|right] [--props short-props.json]
  python scripts/track_speaker.py --manual "0:50,12.5:35" --duration 30 focus.json
  python scripts/track_speaker.py --detections dets.json --duration 30 focus.json
"""
import argparse, json, statistics
from pathlib import Path


def detect(video, interval=0.5, speaker='largest'):
    """Return (detections, duration). Each detection is {t, x, y, size} with x, y in percent of the frame."""
    import cv2
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not cap.isOpened() or fps <= 0:
        raise SystemExit('Cannot open video')
    duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps
    cascades = [cv2.CascadeClassifier(cv2.data.haarcascades + n) for n in ('haarcascade_frontalface_default.xml', 'haarcascade_profileface.xml')]
    cascades = [c for c in cascades if not c.empty()]
    if not cascades:
        raise SystemExit('OpenCV face detector files are missing. Install the pinned version: pip install -r requirements-media.txt')
    out, last, t = [], None, 0.0
    while t < duration:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, frame = cap.read()
        if not ok:
            break
        h, w = frame.shape[:2]
        scale = 640 / max(w, h)
        gray = cv2.equalizeHist(cv2.cvtColor(cv2.resize(frame, None, fx=scale, fy=scale), cv2.COLOR_BGR2GRAY))
        faces = []
        for c in cascades:
            faces += [tuple(map(float, f)) for f in c.detectMultiScale(gray, 1.1, 6, minSize=(36, 36))]
        cands = [{'t': round(t, 3), 'x': (x + fw / 2) / (w * scale) * 100, 'y': (y + fh / 2) / (h * scale) * 100, 'size': fw / (w * scale) * 100} for x, y, fw, fh in faces]
        pick = choose(cands, last, speaker)
        if pick:
            out.append(pick)
            last = pick
        t += interval
    cap.release()
    return out, duration


def choose(cands, last, speaker='largest'):
    """Pick one face per sample: stay with the face being followed, otherwise apply the speaker rule."""
    if not cands:
        return None
    if last is not None:
        near = min(cands, key=lambda c: abs(c['x'] - last['x']) + abs(c['y'] - last['y']))
        if abs(near['x'] - last['x']) < 18:
            return near
    if speaker == 'left':
        return min(cands, key=lambda c: c['x'])
    if speaker == 'right':
        return max(cands, key=lambda c: c['x'])
    return max(cands, key=lambda c: c['size'])


def smooth(dets, duration, deadzone=5.0, max_speed=14.0, default=(50.0, 40.0)):
    """Convert raw detections to keyframes [{t, x, y}].

    A median of neighbouring samples removes single-frame misdetections. The crop holds still while
    the face stays within `deadzone` percent of it, and never moves faster than `max_speed` percent
    of the frame per second.
    """
    dets = sorted((d for d in dets if 0 <= d['x'] <= 100), key=lambda d: d['t'])
    if not dets:
        return [{'t': 0.0, 'x': default[0], 'y': default[1]}]
    med = []
    for i, d in enumerate(dets):
        near = dets[max(0, i - 2):i + 3]
        med.append({'t': d['t'], 'x': statistics.median(n['x'] for n in near), 'y': statistics.median(n.get('y', default[1]) for n in near)})
    keys = [{'t': 0.0, 'x': med[0]['x'], 'y': med[0]['y']}]
    cx, cy, ct = med[0]['x'], med[0]['y'], 0.0
    for m in med:
        dt = m['t'] - ct
        if dt <= 0:
            continue
        if abs(m['x'] - cx) <= deadzone and abs(m['y'] - cy) <= deadzone * 1.5:
            continue
        if keys[-1]['t'] < ct:
            keys.append({'t': round(ct, 3), 'x': cx, 'y': cy})  # hold until the move begins
        step = max_speed * dt
        cx += max(-step, min(step, m['x'] - cx))
        cy += max(-step, min(step, m['y'] - cy))
        ct = m['t']
        keys.append({'t': round(ct, 3), 'x': cx, 'y': cy})
    if keys[-1]['t'] < duration:
        keys.append({'t': round(float(duration), 3), 'x': cx, 'y': cy})
    return [{'t': k['t'], 'x': round(max(0, min(100, k['x'])), 2), 'y': round(max(0, min(100, k['y'])), 2)} for k in keys]


def parse_manual(text):
    keys = []
    for part in text.split(','):
        bits = part.strip().split(':')
        if len(bits) not in (2, 3):
            raise SystemExit('Manual keyframes look like "0:50,12.5:35" or "0:50:40" (seconds:x[:y])')
        t, x = float(bits[0]), float(bits[1])
        if t < 0 or not 0 <= x <= 100:
            raise SystemExit('Manual keyframes need t >= 0 and x from 0 to 100')
        keys.append({'t': t, 'x': x, 'y': float(bits[2]) if len(bits) == 3 else 40.0})
    return sorted(keys, key=lambda k: k['t'])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('paths', nargs='+', help='[video] output.json')
    p.add_argument('--interval', type=float, default=0.5)
    p.add_argument('--speaker', choices=['largest', 'left', 'right'], default='largest')
    p.add_argument('--manual'); p.add_argument('--detections'); p.add_argument('--duration', type=float)
    p.add_argument('--deadzone', type=float, default=5.0); p.add_argument('--max-speed', type=float, default=14.0)
    p.add_argument('--props', help='Short props JSON to update with the focus keyframes')
    a = p.parse_args(argv)
    output = a.paths[-1]
    if a.manual:
        keys, source, coverage = parse_manual(a.manual), 'manual', None
    else:
        if a.detections:
            dets, duration = json.loads(Path(a.detections).read_text()), a.duration
            if not duration:
                raise SystemExit('--detections needs --duration')
            samples = max(1, round(duration / a.interval))
        elif len(a.paths) == 2:
            if a.interval <= 0:
                raise SystemExit('Interval must be positive')
            dets, duration = detect(a.paths[0], a.interval, a.speaker)
            samples = max(1, int(duration / a.interval) + 1)
        else:
            raise SystemExit('Give a video, or --manual, or --detections')
        keys, source, coverage = smooth(dets, duration, a.deadzone, a.max_speed), 'haar-face-detector', round(min(1.0, len(dets) / samples), 3)
    report = {'source': source, 'coverage': coverage, 'review_required': True,
              'note': 'Preview the crop before rendering. Low coverage means the face was often not found; use --manual.', 'focus': keys}
    Path(output).write_text(json.dumps(report, indent=2))
    if a.props:
        props = json.loads(Path(a.props).read_text())
        props['focus'] = keys
        Path(a.props).write_text(json.dumps(props, indent=2))
    print(f'{len(keys)} keyframes' + (f', face found in {coverage:.0%} of samples' if coverage is not None else '') + '; review required')


if __name__ == '__main__':
    main()
