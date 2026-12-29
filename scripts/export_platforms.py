"""Make upload-ready copies of a finished vertical video for YouTube, TikTok and Instagram.

Encoding targets adapted from claude-shorts by Daniel Agrici (MIT, third_party/README.md). Audio is
measured first and then set to -14 LUFS in a second pass, which is steadier than a single pass.
Platforms change their limits, so check their current upload help for length and file size.

Usage: python scripts/export_platforms.py out/short.mp4 out/upload [--platform youtube tiktok instagram]
"""
import argparse, json, re, subprocess
from pathlib import Path

PRESETS = {
    'youtube': ['-b:v', '12M', '-maxrate', '14M', '-bufsize', '24M', '-b:a', '192k'],
    'tiktok': ['-crf', '18', '-maxrate', '10M', '-bufsize', '20M', '-b:a', '160k'],
    'instagram': ['-b:v', '5M', '-maxrate', '6M', '-bufsize', '12M', '-b:a', '160k'],
}
TARGET = 'loudnorm=I=-14:TP=-1.5:LRA=11'


def measure(video):
    r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-i', str(video), '-map', '0:a:0', '-af', TARGET + ':print_format=json', '-f', 'null', '-'], capture_output=True, text=True)
    found = re.findall(r'\{[^{}]*"input_i"[^{}]*\}', r.stderr)
    if not found:
        return None
    data = json.loads(found[-1])
    return None if 'inf' in data['input_i'] else data


def export(video, folder, platforms):
    video, folder = Path(video), Path(folder)
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(video)], text=True))['streams']
    size = next((s['width'], s['height']) for s in info if s['codec_type'] == 'video')
    if size != (1080, 1920):
        raise SystemExit(f'Expected a 1080x1920 video, got {size[0]}x{size[1]}')
    m = measure(video) if any(s['codec_type'] == 'audio' for s in info) else None
    audio = ['-af', f'{TARGET}:measured_I={m["input_i"]}:measured_TP={m["input_tp"]}:measured_LRA={m["input_lra"]}:measured_thresh={m["input_thresh"]}:offset={m["target_offset"]}:linear=true'] if m else []
    folder.mkdir(parents=True, exist_ok=True)
    made = []
    for name in platforms:
        out = folder / f'{video.stem}-{name}.mp4'
        if out.exists():
            raise SystemExit(f'{out} exists; not overwriting')
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(video), '-c:v', 'libx264', '-preset', 'medium', '-profile:v', 'high', '-pix_fmt', 'yuv420p', *PRESETS[name], *audio,
                        '-c:a', 'aac', '-ar', '48000', '-map_metadata', '-1', '-movflags', '+faststart', str(out)], check=True)
        made.append(out)
    return made


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('video'); p.add_argument('folder'); p.add_argument('--platform', nargs='+', choices=list(PRESETS), default=list(PRESETS))
    a = p.parse_args()
    print('\n'.join(str(x) for x in export(a.video, a.folder, a.platform)))
