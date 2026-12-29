"""Suggest framing for a clip: talking head, podcast or screen recording.

Rules adapted from claude-shorts by Daniel Agrici (MIT, third_party/README.md), using the same local
face detector as track_speaker.py. The point is to avoid face-tracking a screen recording, which
would zoom in on a small webcam bubble and lose the screen. It is a suggestion; look before you use it.

Usage: python scripts/content_type.py public/clip.mp4
"""
import argparse, json

SUGGEST = {
    'talking-head': 'track_speaker.py, then prepare_short.py --layout full --focus focus.json',
    'podcast': 'multicam.py if you have separate cameras; otherwise track_speaker.py --speaker left or right',
    'screen': 'prepare_short.py --layout blur, which keeps the whole screen visible',
}


def classify(samples):
    """samples: one list per sampled frame of faces as {x, size}, both percent of frame width."""
    n = len(samples)
    if not n:
        raise ValueError('No frames to check')
    faces = [f for s in samples for f in s]
    average, seen = len(faces) / n, sum(1 for s in samples if s) / n
    size = sum(f['size'] for f in faces) / len(faces) if faces else 0
    off_center = sum(abs(f['x'] - 50) for f in faces) / len(faces) if faces else 0
    if seen < 0.4:
        kind = 'screen'
    elif average >= 1.7 and seen > 0.7:
        kind = 'podcast'
    elif size < 12 and off_center > 25:
        kind = 'screen'  # a webcam bubble in a corner
    else:
        kind = 'talking-head'
    return {'type': kind, 'suggested': SUGGEST[kind], 'frames_with_a_face': round(seen, 2), 'average_faces': round(average, 2), 'face_width_pct': round(size, 1), 'review_required': True}


def sample(video, count=16):
    import cv2
    cap = cv2.VideoCapture(video)
    frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    detector = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    if not cap.isOpened() or frames < 1:
        raise SystemExit('Cannot open video')
    if detector.empty():
        raise SystemExit('OpenCV face detector files are missing. Install the pinned version: pip install -r requirements-media.txt')
    out = []
    for i in range(count):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(frames * (i + 0.5) / count))
        ok, frame = cap.read()
        if not ok:
            continue
        w = frame.shape[1]
        scale = min(1, 960 / w)
        gray = cv2.equalizeHist(cv2.cvtColor(cv2.resize(frame, None, fx=scale, fy=scale), cv2.COLOR_BGR2GRAY))
        out.append([{'x': (x + fw / 2) / (w * scale) * 100, 'size': fw / (w * scale) * 100} for x, y, fw, fh in detector.detectMultiScale(gray, 1.1, 7, minSize=(30, 30))])
    cap.release()
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('video')
    print(json.dumps(classify(sample(p.parse_args().video)), indent=2))
