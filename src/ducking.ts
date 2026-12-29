import type {Word} from './Captions';

/** Music level under speech. Adapted from cutroom (MIT, see third_party/README.md). */
export type Span = {start: number; end: number};

/** Merge word timestamps into stretches of talking, bridging short breaths so the music does not pump. */
export const speechSpans = (words: Word[], bridge = 0.8): Span[] => {
  const out: Span[] = [];
  for (const w of [...words].filter((x) => Number.isFinite(x.start) && Number.isFinite(x.end)).sort((a, b) => a.start - b.start)) {
    const last = out[out.length - 1];
    if (last && w.start - last.end <= bridge) last.end = Math.max(last.end, w.end);
    else out.push({start: w.start, end: w.end});
  }
  return out;
};

/**
 * Volume at time t: `base` when nobody is talking, `base * duck` under speech, with a quick dip
 * before the first word, a slower return, and a fade at the end of the video.
 */
export const musicLevel = (t: number, total: number, base: number, spans: Span[], duck = 0.35, attack = 0.25, release = 0.6, fadeOut = 1.5) => {
  const top = Math.max(0, Math.min(1, base)), low = top * Math.max(0, Math.min(1, duck));
  let level = top;
  for (const s of spans) {
    if (t >= s.start && t < s.end) level = low;
    else if (t < s.start && t > s.start - attack) level = Math.min(level, low + ((top - low) * (s.start - t)) / attack);
    else if (t >= s.end && t < s.end + release) level = Math.min(level, low + ((top - low) * (t - s.end)) / release);
  }
  return level * Math.max(0, Math.min(1, (total - t) / fadeOut));
};
