import React from 'react';
import {useCurrentFrame, useVideoConfig} from 'remotion';
import {alpha, onColor, useBrand} from './brand';
import {useStage} from './motion';

export type Word = {text: string; start: number; end: number};
export type CaptionStyle = 'educational' | 'energy' | 'premium' | 'karaoke' | 'stack' | 'boxed';
export type Phrase = {words: Word[]; start: number; end: number};

const LIMITS: Record<CaptionStyle, {words: number; chars: number}> = {
  educational: {words: 4, chars: 24},
  energy: {words: 3, chars: 16},
  premium: {words: 6, chars: 34},
  karaoke: {words: 5, chars: 28},
  stack: {words: 1, chars: 99},
  boxed: {words: 5, chars: 28},
};

/**
 * Group word timestamps into caption phrases. A phrase ends at sentence punctuation, at a pause
 * longer than `gap` seconds, or when it reaches the word or character limit, so captions follow
 * speech instead of fixed blocks of four words.
 */
export const groupWords = (words: Word[], maxWords = 4, maxChars = 24, gap = 0.6): Phrase[] => {
  const out: Phrase[] = [];
  let cur: Word[] = [];
  const flush = () => {
    if (cur.length) out.push({words: cur, start: cur[0].start, end: cur[cur.length - 1].end});
    cur = [];
  };
  const clean = words.filter((w) => w && typeof w.text === 'string' && w.text.trim() && Number.isFinite(w.start) && Number.isFinite(w.end));
  for (const w of clean) {
    const prev = cur[cur.length - 1];
    const len = cur.reduce((s, x) => s + x.text.length + 1, 0);
    if (prev && (w.start - prev.end > gap || cur.length >= maxWords || len + w.text.length > maxChars)) flush();
    cur.push(w);
    if (/[.!?]["')\]]?$/.test(w.text.trim())) flush();
  }
  flush();
  return out;
};

/** The phrase on screen at time t. A phrase is held briefly after its last word so captions do not flicker. */
export const activePhrase = (phrases: Phrase[], t: number, hold = 0.35): Phrase | null => {
  for (let i = 0; i < phrases.length; i++) {
    const p = phrases[i];
    const next = phrases[i + 1];
    const until = Math.min(p.end + hold, next ? next.start : Infinity);
    if (t >= p.start - 0.04 && t < Math.max(p.end, until)) return p;
  }
  return null;
};

export const Captions: React.FC<{
  words: Word[];
  variant?: CaptionStyle;
  /** Distance from the bottom edge as a fraction of the frame height. Defaults keep text above platform controls. */
  bottom?: number;
  /** Deprecated: the brand accent is used. */
  accent?: string;
}> = ({words, variant = 'educational', bottom, accent}) => {
  const b = useBrand();
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const {w, h} = useStage();
  const t = frame / fps;
  const lim = LIMITS[variant] ?? LIMITS.educational;
  const phrases = React.useMemo(() => groupWords(words, lim.words, lim.chars), [words, lim.words, lim.chars]);
  const phrase = activePhrase(phrases, t);
  if (!phrase) return null;
  const hi = accent ?? b.accent;
  const vertical = h > w;
  const unit = Math.min(w, h) / 1080;
  const base = {educational: 68, energy: 92, premium: 50, karaoke: 70, stack: 150, boxed: 56}[variant] * unit * (vertical ? 1 : 0.8);
  const y = (bottom ?? (vertical ? 0.2 : 0.07)) * h;
  const age = (t - phrase.start) * fps;
  const enter = Math.min(1, Math.max(0, age / 4));
  const stroke: React.CSSProperties = {WebkitTextStroke: `${Math.max(4, base * 0.12)}px rgba(0,0,0,.85)`, paintOrder: 'stroke fill'};
  const wrap: React.CSSProperties = {
    position: 'absolute', left: w * (vertical ? 0.08 : 0.16), right: w * (vertical ? 0.08 : 0.16), bottom: y, textAlign: 'center',
    fontFamily: b.font, fontSize: base, lineHeight: 1.15, color: '#ffffff', fontWeight: 900,
  };

  if (variant === 'stack') {
    const word = phrase.words[0];
    const pop = Math.min(1, Math.max(0, ((t - word.start) * fps) / 3));
    return (
      <div style={{...wrap, bottom: y}}>
        <span style={{display: 'inline-block', textTransform: 'uppercase', color: hi, transform: `scale(${1.35 - 0.35 * pop})`, opacity: pop, ...stroke}}>{word.text.replace(/[.,!?]+$/, '')}</span>
      </div>
    );
  }
  if (variant === 'boxed') {
    return (
      <div style={wrap}>
        <span style={{display: 'inline-block', background: hi, color: onColor(hi), padding: `${base * 0.18}px ${base * 0.5}px`, borderRadius: base * 0.3, transform: `translateY(${(1 - enter) * 20}px)`, opacity: enter, boxShadow: '0 10px 30px rgba(0,0,0,.35)'}}>
          {phrase.words.map((x, i) => <span key={i} style={{opacity: t >= x.start ? 1 : 0.45}}>{x.text} </span>)}
        </span>
      </div>
    );
  }
  return (
    <div style={{...wrap, fontWeight: variant === 'premium' ? 700 : 900, letterSpacing: variant === 'premium' ? 0.3 : -0.5, textTransform: variant === 'energy' ? 'uppercase' : 'none', opacity: variant === 'premium' ? enter : 1, transform: variant === 'premium' ? `translateY(${(1 - enter) * 12}px)` : undefined}}>
      {phrase.words.map((x, i) => {
        const on = t >= x.start && t < x.end;
        const said = t >= x.start;
        const local = Math.min(1, Math.max(0, ((t - x.start) * fps) / 3));
        if (variant === 'karaoke') {
          const fill = Math.min(1, Math.max(0, (t - x.start) / Math.max(0.05, x.end - x.start)));
          return (
            <span key={i} style={{display: 'inline-block', position: 'relative', marginRight: '0.26em'}}>
              <span style={{...stroke, color: '#ffffff'}}>{x.text}</span>
              <span style={{position: 'absolute', left: 0, top: 0, color: hi, whiteSpace: 'nowrap', overflow: 'hidden', width: `${fill * 100}%`}}>{x.text}</span>
            </span>
          );
        }
        if (variant === 'energy') {
          return (
            <span key={i} style={{display: 'inline-block', marginRight: '0.22em', padding: '0 0.14em', borderRadius: base * 0.16, background: on ? hi : 'transparent', color: on ? onColor(hi) : '#ffffff', transform: `scale(${said ? 1 + 0.16 * (1 - local) : 0.9}) rotate(${on ? -2 : 0}deg)`, opacity: said ? 1 : 0.35, ...(on ? {} : stroke)}}>{x.text}</span>
          );
        }
        if (variant === 'premium') {
          return <span key={i} style={{display: 'inline-block', marginRight: '0.26em', textShadow: '0 2px 14px rgba(0,0,0,.9)', borderBottom: `${Math.max(3, base * 0.07)}px solid ${on ? hi : alpha(hi, 0)}`}}>{x.text}</span>;
        }
        return <span key={i} style={{display: 'inline-block', marginRight: '0.26em', color: on ? hi : '#ffffff', transform: `scale(${on ? 1.06 : 1})`, ...stroke}}>{x.text}</span>;
      })}
    </div>
  );
};
