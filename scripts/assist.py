"""Local suggestions only. Review before applying to Short props or cut plans."""
import argparse
from difflib import SequenceMatcher
import json
from pathlib import Path
import re


def takes(words):
    lines = []
    for word in words:
        if (not lines or word['start'] - lines[-1][-1]['end'] > .65
                or lines[-1][-1]['text'].endswith(('.', '?', '!'))):
            lines.append([])
        lines[-1].append(word)
    texts = [' '.join(w['text'] for w in line) for line in lines]
    tokens = [re.findall(r"\w+", text.lower()) for text in texts]
    for i, line in enumerate(lines):
        cue = re.search(r"\b(start over|scratch that|let me (?:try again|restart)|cut that)\b",
                        texts[i], re.I)
        repeated = (i+1 < len(lines) and len(tokens[i]) >= 4 and
                    SequenceMatcher(None, tokens[i], tokens[i+1]).ratio() >= .78)
        if cue or repeated:
            yield dict(start=line[0]['start'], end=line[-1]['end'], excerpt=texts[i],
                       reason='restart cue' if cue else 'similar adjacent take',
                       following=texts[i+1:i+2])


def track(video):
    import cv2
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not cap.isOpened() or not fps > 0:
        raise ValueError('Cannot read video')
    detector = cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
    frame = 0
    center = 50
    try:
        while cap.grab():
            if frame % max(1, round(fps/4)) == 0:
                ok, image = cap.retrieve()
                if not ok:
                    raise ValueError('Frame decode failed')
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
                faces = detector.detectMultiScale(gray, 1.15, 5, minSize=(32,32))
                if len(faces):
                    x, _, w, _ = max(faces, key=lambda f: f[2])
                    target = float(x+w/2)*100/image.shape[1]
                    center += max(-8, min(8, target-center))
                yield dict(time=round(frame/fps,4), x=round(center,2))
            frame += 1
    finally:
        cap.release()


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('transcript', type=Path)
    p.add_argument('--video')
    a = p.parse_args()
    result = dict(approved=False, cuts=list(takes(json.loads(a.transcript.read_text())['words'])))
    if a.video:
        result['focusTrack'] = list(track(a.video))
    print(json.dumps(result, indent=2))
