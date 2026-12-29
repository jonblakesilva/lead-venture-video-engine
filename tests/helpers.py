import shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
HAS_FFMPEG = bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))


def words(text, start=0.0, per=0.4, gap=0.05):
    """Word timestamps for a sentence. A token like <1.5> inserts a pause of that many seconds."""
    out, t = [], start
    for token in text.split():
        if token.startswith('<') and token.endswith('>'):
            t += float(token[1:-1])
            continue
        out.append({'text': token, 'start': round(t, 3), 'end': round(t + per - gap, 3)})
        t += per
    return out


def run(*args, cwd=ROOT, check=True):
    return subprocess.run([sys.executable, *map(str, args)], cwd=cwd, check=check, capture_output=True, text=True)


def make_video(path, seconds=4, size='320x180', tone=440, volume=0.5, silent_until=0.0, silent_after=None):
    """Synthetic test clip: moving test pattern plus a tone that can be gated on and off."""
    gate = f"volume='if(gte(t,{silent_until})*lt(t,{silent_after if silent_after is not None else seconds}),{volume},0)':eval=frame"
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc2=size={size}:rate=30:duration={seconds}', '-f', 'lavfi', '-i', f'sine=frequency={tone}:duration={seconds}',
                    '-af', gate, '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(path)], check=True)
