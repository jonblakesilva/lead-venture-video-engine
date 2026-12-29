"""Technical QC for a rendered video: size, audio, loudness, black or frozen stretches, review stills.

Usage: python scripts/qc.py out/short.mp4 out/review [--expect 1080x1920]
A passing report means the file is technically sound. It does not replace watching it.
"""
import argparse, json, re, subprocess
from pathlib import Path


def probe(video):
    return json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(video)], text=True))


def analyze(video):
    """One ffmpeg pass for loudness, black frames and frozen frames."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(video), '-vf', 'blackdetect=d=0.5:pix_th=0.10,freezedetect=n=0.003:d=2', '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True)
    log = r.stderr
    num = lambda pattern: (lambda m: float(m.group(1)) if m else None)(re.search(pattern, log))
    return {'mean_volume_db': num(r'mean_volume: (-?[\d.]+) dB'), 'max_volume_db': num(r'max_volume: (-?[\d.]+) dB'),
            'black': [{'start': float(a), 'end': float(b)} for a, b in re.findall(r'black_start:([\d.]+) black_end:([\d.]+)', log)],
            'frozen': [{'start': float(a), 'seconds': float(b)} for a, b in zip(re.findall(r'freeze_start: ([\d.]+)', log), re.findall(r'freeze_duration: ([\d.]+)', log))]}


def review(video, expect=None, has_footage=True):
    meta = probe(video)
    v = next((s for s in meta['streams'] if s['codec_type'] == 'video'), None)
    if v is None:
        raise SystemExit('No video stream')
    audio = any(s['codec_type'] == 'audio' for s in meta['streams'])
    a = analyze(video)
    issues = []
    size = f'{v["width"]}x{v["height"]}'
    if expect and size != expect:
        issues.append({'level': 'fail', 'check': 'size', 'detail': f'{size}, expected {expect}'})
    if not audio:
        issues.append({'level': 'warn', 'check': 'audio', 'detail': 'no audio stream'})
    elif a['mean_volume_db'] is not None:
        if a['mean_volume_db'] < -45:
            issues.append({'level': 'fail', 'check': 'audio', 'detail': f'audio is silent ({a["mean_volume_db"]} dB mean)'})
        elif a['mean_volume_db'] < -30:
            issues.append({'level': 'warn', 'check': 'audio', 'detail': f'audio is quiet ({a["mean_volume_db"]} dB mean); consider normalize_audio.py'})
        if a['max_volume_db'] is not None and a['max_volume_db'] >= -0.1:
            issues.append({'level': 'warn', 'check': 'audio', 'detail': 'audio peaks at full scale and may clip'})
    for b in a['black']:
        issues.append({'level': 'warn', 'check': 'black', 'detail': f'black from {b["start"]:.1f}s to {b["end"]:.1f}s'})
    for f in a['frozen']:
        issues.append({'level': 'warn', 'check': 'frozen', 'detail': f'picture frozen for {f["seconds"]:.1f}s from {f["start"]:.1f}s'})
    return {'file': str(video), 'size': size, 'vertical_1080p': size == '1080x1920', 'fps': v.get('avg_frame_rate'), 'duration_seconds': round(float(meta['format']['duration']), 3),
            'has_audio': audio, 'mean_volume_db': a['mean_volume_db'], 'max_volume_db': a['max_volume_db'], 'issues': issues,
            'passed': not any(i['level'] == 'fail' for i in issues), 'human_visual_review_required': True}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('video'); p.add_argument('folder'); p.add_argument('--expect', help='Required size, for example 1080x1920')
    a = p.parse_args(argv)
    out = Path(a.folder); out.mkdir(parents=True, exist_ok=True)
    report = review(a.video, a.expect)
    (out / 'report.json').write_text(json.dumps(report, indent=2))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.video, '-vf', 'fps=1/2,scale=270:-2', str(out / 'frame-%04d.jpg')], check=True)
    print(json.dumps({'passed': report['passed'], 'issues': report['issues']}, indent=2))
    raise SystemExit(0 if report['passed'] else 1)


if __name__ == '__main__':
    main()
