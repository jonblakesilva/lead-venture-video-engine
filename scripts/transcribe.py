"""Create a timestamped local transcript and flag words for review."""
import argparse
import json
import math
import subprocess
from pathlib import Path


def load_audio(path):
    """Decode to 16 kHz mono with FFmpeg, so results do not depend on which PyAV version is installed."""
    import numpy as np
    r = subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(path),'-map','0:a:0','-ac','1','-ar','16000','-f','s16le','-'],capture_output=True)
    if r.returncode or not r.stdout:
        raise SystemExit('No readable audio: '+r.stderr.decode(errors='replace').strip()[-200:])
    return np.frombuffer(r.stdout,dtype=np.int16).astype(np.float32)/32768


def collect(segments):
    words = []
    issues = []
    for segment in segments:
        for w in segment.words or []:
            text = w.word.strip()
            if not text:
                continue
            start, end = float(w.start), float(w.end)
            # The model returns "20" and "%", or "no" and "-brainer", as separate pieces. A piece with no
            # leading space that starts with a symbol belongs to the word before it.
            if words and not w.word[:1].isspace() and not text[0].isalnum() and start < end < math.inf and start - words[-1]['end'] < .3:
                words[-1]['text'] += text
                words[-1]['end'] = max(words[-1]['end'], end)
                continue
            if not math.isfinite(start) or not math.isfinite(end):
                raise ValueError('Invalid speech timestamp')
            previous = words[-1]['end'] if words else 0
            reasons = []
            if start < previous:
                reasons.append('overlap')
                start = previous
            if end <= start:
                # Preserve all spoken text without inventing a new time span.
                if not words:
                    raise ValueError('Review first word with empty timestamp')
                words[-1]['text'] += (' ' if text[0].isalnum() else '') + text
                issues.append(dict(index=len(words)-1,reason='merged empty timestamp'))
                continue
            probability = round(float(w.probability),4)
            if probability < .65:
                reasons.append('low confidence')
            for reason in reasons:
                issues.append(dict(index=len(words),reason=reason))
            words.append(dict(text=text,start=start,end=end,probability=probability))
    if not words:
        raise ValueError('No speech detected. Check the audio or retry with --no-vad.')
    return words, issues


def main():
    p = argparse.ArgumentParser()
    p.add_argument('input',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--model',default='small')
    p.add_argument('--language')
    p.add_argument('--offline',action='store_true')
    p.add_argument('--no-vad',action='store_true')
    args = p.parse_args()
    if args.input.resolve()==args.output.resolve():
        p.error('Keep the original recording separate')
    from faster_whisper import WhisperModel
    model = WhisperModel(args.model,device='cpu',compute_type='int8',local_files_only=args.offline)
    segments,info = model.transcribe(load_audio(args.input),language=args.language,word_timestamps=True,vad_filter=not args.no_vad)
    words,issues = collect(segments)
    result = dict(language=info.language,words=words,review=issues)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8')
    print(f'{len(words)} timestamped entries, {len(issues)} review flags')


if __name__=='__main__':
    main()
