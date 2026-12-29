"""Clean cut helpers: move cuts into silence, and catch clips that end mid-sentence.

Adapted from vibe-editing (MIT, see third_party/README.md). Transcript timestamps are close but not
exact, so cutting right on them can clip a consonant. Each cut is nudged to the quietest moment
within a few hundredths of a second. Standard library plus FFmpeg.
"""
import array, re, subprocess, sys

RATE = 16000
# Words that cannot finish a sentence. Prepositions are left out: "what we are good at" is complete.
NEVER_LAST = {'and', 'but', 'or', 'so', 'because', 'the', 'a', 'an', 'to', 'of', 'that', 'which', 'as', 'than', 'then', 'into', 'very', 'my', 'your', 'his', 'her', 'their', 'our', 'its',
              'is', 'was', 'are', 'were', 'been', 'be', 'am', 'if', 'while', 'whose', 'until', 'unless', 'whether', 'whereas', 'although', 'nor', 'upon'}


def read_window(src, start, seconds):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, start):.3f}', '-i', str(src), '-t', f'{seconds:.3f}', '-map', '0:a:0', '-ac', '1', '-ar', str(RATE), '-f', 's16le', '-'], capture_output=True)
    if r.returncode != 0:
        return None
    samples = array.array('h')
    samples.frombytes(r.stdout[:len(r.stdout) // 2 * 2])
    if sys.byteorder == 'big':
        samples.byteswap()
    return samples


def quietest(src, low, high, near, window=0.01):
    """Middle of the quietest 10 ms between low and high. Ties go to the spot closest to `near`.

    Returns `near` unchanged when nothing there is clearly quieter (at least 6 dB), so a cut never
    drifts inside steady sound such as music or room noise.
    """
    low = max(0.0, low)
    if high - low < 2 * window:
        return near
    samples = read_window(src, low, high - low)
    size = int(window * RATE)
    if not samples or len(samples) < size:
        return near
    best = here = None
    for i in range(0, len(samples) - size + 1, size // 2):
        chunk = samples[i:i + size]
        level = round((sum(s * s for s in chunk) / size) ** 0.5 / 8)  # coarse steps, so near-silence counts as a tie
        at = low + (i + size / 2) / RATE
        if here is None or abs(at - near) < here[0]:
            here = (abs(at - near), level)
        if best is None or (level, abs(at - near)) < best[0]:
            best = ((level, abs(at - near)), at)
    return round(best[1], 3) if best[0][0] * 2 <= here[1] and here[1] > 0 else near


def snap_start(src, t, floor=0.0):
    """Move the start of kept footage into the silence just before its first word."""
    return quietest(src, max(floor, t - 0.10), t + 0.03, t)


def snap_end(src, t, ceiling=None):
    """Move the end of kept footage into the silence just after its last word."""
    high = t + 0.15 if ceiling is None else min(t + 0.15, ceiling)
    return quietest(src, t - 0.03, high, t)


def ending(words, last):
    """Does a clip ending on words[last] finish the thought? Returns {complete, reason}."""
    text = words[last]['text'].strip()
    bare = re.sub(r"[^a-z']", '', text.lower())
    if re.search(r'[.!?]["\')\]]*$', text):
        return {'complete': True, 'reason': f'ends the sentence on "{text}"'}
    if bare in NEVER_LAST:
        return {'complete': False, 'reason': f'stops on "{text}", which cannot end a sentence'}
    if last + 1 >= len(words):
        return {'complete': True, 'reason': 'the recording ends here'}
    nxt = words[last + 1]
    gap = float(nxt['start']) - float(words[last]['end'])
    first = nxt['text'].strip()
    if gap >= 0.7 and first[:1].isupper() and not re.match(r"I\b", first):
        return {'complete': True, 'reason': f'{gap:.1f}s pause and a new sentence follow'}
    return {'complete': False, 'reason': 'the speaker keeps going: "' + ' '.join(w['text'] for w in words[last + 1:last + 9]) + '"'}


def last_word_before(words, t):
    """Index of the last word that has mostly been said by time t, or None."""
    found = None
    for i, w in enumerate(words):
        if (float(w['start']) + float(w['end'])) / 2 <= t:
            found = i
    return found
