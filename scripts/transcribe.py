"""Word-level transcript with faster-whisper. Runs locally on the CPU; the model downloads on first use.

Usage: python scripts/transcribe.py public/input.mp4 transcript.json [--model small] [--language en]
"""
import argparse, json, subprocess
from pathlib import Path


def load_audio(path):
    """Decode to 16 kHz mono with FFmpeg, so results do not depend on which PyAV version is installed."""
    import numpy as np
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-map', '0:a:0', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True)
    if r.returncode != 0 or not r.stdout:
        raise SystemExit('No readable audio: ' + r.stderr.decode(errors='replace').strip()[-200:])
    return np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('input'); p.add_argument('output'); p.add_argument('--model', default='small'); p.add_argument('--language')
    a = p.parse_args(argv)
    from faster_whisper import WhisperModel
    model = WhisperModel(a.model, device='cpu', compute_type='int8')
    segments, info = model.transcribe(load_audio(a.input), word_timestamps=True, vad_filter=True, language=a.language)
    words = [{'text': w.word.strip(), 'start': round(float(w.start), 3), 'end': round(float(w.end), 3)} for s in segments for w in (s.words or []) if w.word.strip()]
    Path(a.output).write_text(json.dumps({'language': info.language, 'words': words}, indent=2), encoding='utf-8')
    print(f'{len(words)} words, language {info.language}. Check names and numbers by ear before using quotes.')


if __name__ == '__main__':
    main()
