import React from 'react';
import {AbsoluteFill, Img, staticFile, useVideoConfig} from 'remotion';
import {BrandContext, BrandInput, alpha, resolveBrand} from './brand';
import {ensureFonts} from './fonts';
import {Logo} from './Logo';

export type CardProps = {
  /** quote: the words lead. photo: the speaker's frame leads. stat: one big number. slide: carousel page. */
  kind: 'quote' | 'photo' | 'stat' | 'slide';
  text: string;
  /** Exact words inside text to color. */
  highlight?: string;
  stat?: string;
  photo?: string;
  /** Where the face is, in percent, so crops keep it. */
  focus?: {x: number; y: number};
  speaker?: string;
  index?: number;
  count?: number;
  footer?: string;
  brand?: BrandInput;
  width?: number;
  height?: number;
};
export const cardDefaults: CardProps = {kind: 'quote', text: 'Your past customers already know you.', highlight: 'already know you', speaker: 'Speaker name', width: 1080, height: 1350};

const Marked: React.FC<{text: string; mark?: string; color: string}> = ({text, mark, color}) => {
  const at = mark ? text.indexOf(mark) : -1;
  if (!mark || at < 0) return <>{text}</>;
  return <>{text.slice(0, at)}<span style={{color}}>{mark}</span>{text.slice(at + mark.length)}</>;
};
const size = (n: number, big: number, small: number) => Math.round(Math.max(small, Math.min(big, big * Math.sqrt(48 / Math.max(48, n)))));

/** One still: a quote card or a carousel page. Rendered by scripts/cards.mjs. */
export const Card: React.FC<CardProps> = (p) => {
  ensureFonts();
  const b = resolveBrand(p.brand);
  const {width, height} = useVideoConfig();
  const pad = 88;
  const tall = height / 1350;
  const lead = p.kind === 'slide' && p.index === 0;
  const last = p.kind === 'slide' && p.count !== undefined && p.index === p.count - 1;
  const photoLed = Boolean(p.photo) && (p.kind === 'photo' || lead);
  const photoH = height * (lead ? 0.56 : 0.58);
  return (
    <BrandContext.Provider value={b}>
      <AbsoluteFill style={{background: b.background, color: b.foreground, fontFamily: b.font}}>
        <div style={{position: 'absolute', inset: 0, background: `radial-gradient(circle at ${last ? '20% 100%' : '95% 0%'}, ${alpha(b.accent, last ? 0.32 : 0.2)}, transparent 55%)`}} />
        {photoLed && (
          <div style={{position: 'absolute', left: 0, right: 0, top: 0, height: photoH, overflow: 'hidden'}}>
            <Img src={staticFile(p.photo!)} style={{width: '100%', height: '100%', objectFit: 'cover', objectPosition: `${p.focus?.x ?? 50}% ${p.focus?.y ?? 40}%`}} />
            <div style={{position: 'absolute', inset: 0, background: `linear-gradient(to bottom, transparent 62%, ${b.background})`}} />
          </div>
        )}
        <div style={{position: 'absolute', top: 72, left: pad, right: pad, display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
          <Logo height={84} />
          {p.count ? <div style={{fontSize: 30, fontWeight: 700, color: photoLed ? '#fff' : b.muted, background: photoLed ? alpha(b.background, 0.72) : undefined, padding: '8px 18px', borderRadius: 30}}>{(p.index ?? 0) + 1}/{p.count}</div> : null}
        </div>
        <div style={{position: 'absolute', left: pad, right: pad, top: photoLed ? photoH - 26 : 230 * tall, bottom: 190, display: 'flex', flexDirection: 'column', justifyContent: photoLed ? 'flex-start' : 'center'}}>
          {p.kind === 'quote' && <div style={{fontSize: 220, lineHeight: 0.72, height: 104, fontWeight: 900, color: b.accent}}>“</div>}
          {p.stat && <div style={{fontSize: Math.min(250, 1500 / p.stat.length), fontWeight: 900, color: b.accent, letterSpacing: '-.05em', lineHeight: 1, marginBottom: 34}}>{p.stat}</div>}
          <div style={{fontSize: size(p.text.length, p.stat ? 66 : photoLed ? 76 : 94, 44), fontWeight: 900, lineHeight: 1.13, letterSpacing: '-.025em', textWrap: 'balance' as never}}>
            <Marked text={p.text} mark={p.highlight} color={b.accent} />
          </div>
        </div>
        <div style={{position: 'absolute', left: pad, right: pad, bottom: 78, borderTop: `2px solid ${alpha(b.foreground, 0.18)}`, paddingTop: 30, display: 'flex', justifyContent: 'space-between', fontSize: 30, fontWeight: 700}}>
          <span>{p.speaker || b.name}</span>
          <span style={{color: b.accent}}>{p.count && !last ? 'Swipe →' : p.footer}</span>
        </div>
      </AbsoluteFill>
    </BrandContext.Provider>
  );
};
