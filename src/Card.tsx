import React from 'react';
import {AbsoluteFill, Img, staticFile, useVideoConfig} from 'remotion';
import {Brand, BrandContext, BrandInput, alpha, resolveBrand} from './brand';
import {ensureFonts} from './fonts';
import {Logo} from './Logo';

/**
 * Seven looks for the same words:
 * bold   dark brand slides with shapes that run across the swipe
 * notes  paper, marker highlights and handwriting
 * tweet  a post card with the speaker's face and name
 * photo  a frame of the speaker behind every line
 * clean  light pages in the website's colors
 * frame  the speaker's photo in its own frame above the words
 * poster very large type
 * Orange is kept for the button and small marks, as the website's design guide asks: no orange glow, and the big number is never orange.
 * Every page carries the logo.
 */
export type Template = 'bold' | 'notes' | 'tweet' | 'photo' | 'clean' | 'frame' | 'poster';
export type CardProps = {
  template?: Template;
  role?: 'cover' | 'point' | 'stat' | 'quote' | 'cta';
  text: string;
  /** Exact words inside text to mark. */
  highlight?: string;
  /** A number that appears in text, shown large. */
  stat?: string;
  /** Frame of the speaker, 4:5. */
  photo?: string;
  /** Speaker with the background removed. */
  cutout?: string;
  /** Square face crop. */
  avatar?: string;
  /** The same frame cut wide (3:2) with the whole head in it, for looks that put the photo in a landscape box. */
  wide?: string;
  /** Where the face sits in the photo, 0 (top) to 1 (bottom). */
  faceY?: number;
  /** Height of the face in the photo, as a share of the photo's height. */
  faceH?: number;
  speaker?: string;
  handle?: string;
  index?: number;
  count?: number;
  footer?: string;
  brand?: BrandInput;
  width?: number;
  height?: number;
};
export const cardDefaults: CardProps = {template: 'bold', role: 'point', text: 'Your past customers already know you.', highlight: 'already know you', speaker: 'Speaker name', handle: '@handle', width: 1080, height: 1350};

const HEAD = "'Bricolage Grotesque', Inter, sans-serif";
const HAND = 'Caveat, cursive';
const fit = (n: number, big: number, small: number, at = 30) => Math.round(Math.max(small, Math.min(big, big * Math.sqrt(at / Math.max(at, n)))));
const two = (n: number) => String(n).padStart(2, '0');

const Marked: React.FC<{text: string; mark?: string; style: React.CSSProperties}> = ({text, mark, style}) => {
  const at = mark ? text.indexOf(mark) : -1;
  if (!mark || at < 0) return <>{text}</>;
  return <>{text.slice(0, at)}<span style={{boxDecorationBreak: 'clone', WebkitBoxDecorationBreak: 'clone', ...style}}>{mark}</span>{text.slice(at + mark.length)}</>;
};
const Arrow: React.FC<{color: string; size?: number}> = ({color, size = 64}) => (
  <svg width={size * 1.5} height={size} viewBox="0 0 96 64" fill="none" stroke={color} strokeWidth={7} strokeLinecap="round" strokeLinejoin="round"><path d="M6 32h80M62 10l24 22-24 22" /></svg>
);
/** A hand-drawn loop, used by the notes look. */
const Scribble: React.FC<{color: string; width: number}> = ({color, width}) => (
  <svg width={width} height={34} viewBox="0 0 300 34" preserveAspectRatio="none" fill="none" stroke={color} strokeWidth={7} strokeLinecap="round"><path d="M4 20c40-14 82-15 122-9s84 12 168-3M22 30c60-9 150-10 250-6" /></svg>
);
const Dots: React.FC<{index: number; count: number; on: string; off: string}> = ({index, count, on, off}) => (
  <div style={{display: 'flex', gap: 10}}>{Array.from({length: count}, (_, i) => <div key={i} style={{width: i === index ? 44 : 14, height: 14, borderRadius: 7, background: i === index ? on : off}} />)}</div>
);

type Look = CardProps & {b: Brand; W: number; H: number; i: number; n: number; last: boolean; first: boolean};
const TIGHT = '-.028em';
/** Vertical crop position that keeps the face inside a box shorter than the 4:5 photo. */
const faceAt = (l: Look, boxW: number, boxH: number) => {
  const imgH = boxW * 1.25, f = l.faceY ?? 0.4;
  return `50% ${Math.round(Math.max(0, Math.min(1, (f * imgH - boxH * 0.46) / Math.max(1, imgH - boxH))) * 100)}%`;
};
const Counter: React.FC<{l: Look; color: string}> = ({l, color}) => (l.n > 1 ? <div style={{fontSize: 32, fontWeight: 700, color}}>{l.i + 1}/{l.n}</div> : null);
const Foot: React.FC<{l: Look; ink: string; hi: string}> = ({l, ink, hi}) => (
  <div style={{position: 'absolute', left: 88, right: 88, bottom: 84, display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 32, fontWeight: 700}}>
    <span style={{color: ink}}>{l.handle || l.speaker || l.b.name}</span>
    {l.n > 1 && !l.last ? <span style={{display: 'flex', alignItems: 'center', gap: 16, color: hi, letterSpacing: '.14em', fontWeight: 900}}>SWIPE <Arrow color={hi} size={34} /></span> : <span style={{color: hi}}>{l.footer}</span>}
  </div>
);

/** Last page. Orange is the button and nothing else, the same rule the website follows. */
const Cta: React.FC<{l: Look; light?: boolean}> = ({l, light}) => {
  const {b} = l;
  const bg = light ? b.paper : b.deep, ink = light ? b.ink : b.foreground;
  return (
    <AbsoluteFill style={{background: bg, color: ink, padding: 88, justifyContent: 'space-between'}}>
      <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}><Logo height={120} /><Counter l={l} color={alpha(ink, 0.6)} /></div>
      <div>
        <div style={{fontFamily: HEAD, fontSize: 116, lineHeight: 1.04, letterSpacing: TIGHT, fontWeight: 800, textWrap: 'balance' as never}}>{l.text}</div>
        {l.handle && <div style={{marginTop: 48, display: 'inline-flex', alignItems: 'center', gap: 18, background: b.accent, color: '#fff', fontSize: 46, fontWeight: 800, padding: '26px 52px', borderRadius: 999}}>Follow {l.handle} <Arrow color="#fff" size={30} /></div>}
      </div>
      <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 34, fontWeight: 700, color: alpha(ink, 0.75)}}><span>{l.footer}</span><Dots index={l.i} count={l.n} on={light ? b.ink : b.foreground} off={alpha(ink, 0.25)} /></div>
    </AbsoluteFill>
  );
};

/** Neutral shapes drawn on one long strip, so they cross from each slide onto the next. */
const Seams: React.FC<{l: Look}> = ({l}) => {
  if (l.n < 2) return null;
  return (
    <div style={{position: 'absolute', left: -l.i * l.W, top: 0, width: l.n * l.W, height: l.H}}>
      {Array.from({length: l.n - 1}, (_, k) => {
        const x = (k + 1) * l.W, low = k % 2 === 0;
        return (
          <React.Fragment key={k}>
            <div style={{position: 'absolute', left: x - 170, top: low ? l.H - 420 : 150, width: 340, height: 340, borderRadius: '50%', border: `26px solid ${alpha(l.b.foreground, 0.13)}`}} />
            <div style={{position: 'absolute', left: x - 22, top: low ? l.H - 272 : 298, width: 44, height: 44, borderRadius: '50%', background: l.b.accentSoft}} />
          </React.Fragment>
        );
      })}
      <div style={{position: 'absolute', left: 88, right: 88, top: l.H - 214, height: 4, background: `repeating-linear-gradient(90deg, ${alpha(l.b.foreground, 0.22)} 0 18px, transparent 18px 36px)`}} />
    </div>
  );
};

const Bold: React.FC<{l: Look}> = ({l}) => {
  const {b, W, H} = l;
  if (l.role === 'cta') return <Cta l={l} />;
  const person = l.first && (l.cutout || l.photo);
  return (
    <AbsoluteFill style={{background: b.background, color: b.foreground}}>
      <div style={{position: 'absolute', inset: 0, backgroundImage: `linear-gradient(${alpha(b.foreground, 0.045)} 1px, transparent 1px), linear-gradient(90deg, ${alpha(b.foreground, 0.045)} 1px, transparent 1px)`, backgroundSize: '90px 90px'}} />
      <div style={{position: 'absolute', inset: 0, background: `radial-gradient(circle at 100% 0%, ${alpha(b.foreground, 0.07)}, transparent 50%)`}} />
      {!l.first && l.n > 1 && <div style={{position: 'absolute', right: 40, top: 170, fontFamily: HEAD, fontSize: 520, lineHeight: 0.8, fontWeight: 800, color: alpha(b.foreground, 0.05)}}>{two(l.i + 1)}</div>}
      {person && l.cutout && (
        <>
          <div style={{position: 'absolute', right: -150, bottom: -320, width: 880, height: 880, borderRadius: '50%', background: b.deep, border: `8px solid ${alpha(b.foreground, 0.16)}`}} />
          <Img src={staticFile(l.cutout)} style={{position: 'absolute', right: -30, bottom: 0, height: H * 0.56, maxWidth: W * 0.9, objectFit: 'contain', objectPosition: 'right bottom', filter: 'drop-shadow(0 20px 50px rgba(0,0,0,.45))'}} />
          <div style={{position: 'absolute', left: 0, right: 0, bottom: 0, height: 260, background: `linear-gradient(transparent, ${alpha(b.background, 0.92)})`}} />
        </>
      )}
      {person && !l.cutout && <Img src={staticFile(l.photo!)} style={{position: 'absolute', right: 88, bottom: 230, width: 520, height: 600, objectFit: 'cover', objectPosition: '50% 15%', borderRadius: 32, border: `6px solid ${alpha(b.foreground, 0.2)}`}} />}
      {!person && <Seams l={l} />}
      <div style={{position: 'absolute', top: 84, left: 88, right: 88, display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
        <div style={{display: 'flex', alignItems: 'center', gap: 30}}>
          <Logo height={l.first || l.n < 2 ? 92 : 72} />
          {!(l.first || l.n < 2) && <div style={{display: 'flex', alignItems: 'center', gap: 16, color: b.accentSoft, fontSize: 30, fontWeight: 900, letterSpacing: '.2em'}}><div style={{width: 16, height: 16, borderRadius: 8, background: b.accentSoft}} />{l.role === 'stat' ? 'THE NUMBER' : `POINT ${two(l.i)}`}</div>}
        </div>
        <Counter l={l} color={alpha(b.foreground, 0.6)} />
      </div>
      <div style={{position: 'absolute', left: 88, right: 88, top: person ? 250 : 0, bottom: person ? undefined : 0, display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
        {!person && <div style={{width: 110, height: 12, borderRadius: 6, background: b.accent, marginBottom: 44}} />}
        {l.role === 'quote' && <div style={{fontFamily: HEAD, fontSize: 260, lineHeight: 0.6, height: 110, color: b.accentSoft}}>“</div>}
        {l.stat && <div style={{fontFamily: HEAD, fontSize: Math.min(300, 1750 / l.stat.length), fontWeight: 800, letterSpacing: '-.05em', lineHeight: 0.95, marginBottom: 30}}>{l.stat}</div>}
        <div style={{fontFamily: HEAD, fontSize: l.stat ? fit(l.text.length, 72, 50) : person ? fit(l.text.length, 128, 78) : fit(l.text.length, 124, 62), fontWeight: 800, lineHeight: 1.06, letterSpacing: TIGHT, textWrap: 'balance' as never, maxWidth: person ? 900 : undefined}}>
          <Marked text={l.text} mark={l.highlight} style={{color: b.accentSoft}} />
        </div>
      </div>
      <Foot l={l} ink={alpha(b.foreground, 0.75)} hi={b.accentSoft} />
    </AbsoluteFill>
  );
};

const Notes: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  const paper = '#F6F6F4', ink = b.ink, pen = b.accentInk;
  if (l.role === 'cta') return <Cta l={l} light />;
  const marker = {background: `linear-gradient(transparent 12%, ${alpha(b.accent, 0.3)} 12%, ${alpha(b.accent, 0.3)} 90%, transparent 90%)`, padding: '0 10px', margin: '0 -10px', borderRadius: 8};
  const note = l.first ? (l.speaker ? `notes from ${l.speaker.split(' ')[0]}` : 'read this') : l.role === 'stat' ? 'the number' : l.role === 'quote' ? 'write this down' : `note #${l.i}`;
  return (
    <AbsoluteFill style={{background: paper, color: ink}}>
      <div style={{position: 'absolute', inset: 0, backgroundImage: `linear-gradient(${alpha(ink, 0.07)} 2px, transparent 2px)`, backgroundSize: '100% 96px', backgroundPosition: '0 250px'}} />
      <div style={{position: 'absolute', left: 64, top: 0, bottom: 0, width: 3, background: alpha(b.accentInk, 0.3)}} />
      <div style={{position: 'absolute', top: 90, left: 108, right: 88, display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
        <div style={{fontFamily: HAND, fontSize: 68, color: pen, transform: 'rotate(-3deg)'}}>{note}</div>
        <div style={{display: 'flex', alignItems: 'center', gap: 28}}>
          {l.n > 1 && <div style={{fontFamily: HAND, fontSize: 56, color: alpha(ink, 0.55)}}>{l.i + 1} of {l.n}</div>}
          <Logo height={68} />
        </div>
      </div>
      <div style={{position: 'absolute', left: 108, right: 88, top: 200, bottom: 230, display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
        {l.stat && <div style={{marginBottom: 34}}><div style={{fontFamily: HAND, fontSize: Math.min(330, 1900 / l.stat.length), lineHeight: 0.9, transform: 'rotate(-2deg)', transformOrigin: 'left'}}>{l.stat}</div><Scribble color={pen} width={Math.min(620, l.stat.length * 80)} /></div>}
        <div style={{fontFamily: HEAD, fontSize: l.stat ? fit(l.text.length, 70, 50) : fit(l.text.length, 118, 60), fontWeight: 800, lineHeight: 1.1, letterSpacing: TIGHT, textWrap: 'balance' as never}}>
          <Marked text={l.text} mark={l.highlight} style={marker} />
        </div>
        {l.first && <div style={{marginTop: 30}}><Scribble color={pen} width={420} /></div>}
      </div>
      <div style={{position: 'absolute', left: 108, right: 88, bottom: 84, display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
        <div style={{display: 'flex', alignItems: 'center', gap: 22}}>
          {l.avatar && <Img src={staticFile(l.avatar)} style={{width: 96, height: 96, borderRadius: '50%', objectFit: 'cover', border: `5px solid ${ink}`}} />}
          <div style={{fontSize: 32, fontWeight: 700}}>{l.speaker || b.name}<div style={{fontWeight: 500, color: alpha(ink, 0.6), fontSize: 28}}>{l.handle || l.footer}</div></div>
        </div>
        {l.n > 1 ? <div style={{display: 'flex', alignItems: 'center', gap: 14, fontFamily: HAND, fontSize: 60, color: pen, transform: 'rotate(-4deg)'}}>keep going <Arrow color={pen} size={44} /></div> : <div style={{fontFamily: HAND, fontSize: 54, color: pen}}>{l.footer}</div>}
      </div>
    </AbsoluteFill>
  );
};

const Tweet: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  const ink = '#0F1419';
  return (
    <AbsoluteFill style={{background: b.background, color: b.foreground, padding: 64, justifyContent: 'center'}}>
      <div style={{position: 'absolute', inset: 0, background: `radial-gradient(circle at 0% 100%, ${alpha(b.foreground, 0.06)}, transparent 50%), radial-gradient(circle at 100% 0%, ${alpha(b.foreground, 0.08)}, transparent 45%)`}} />
      <div style={{position: 'absolute', left: 64, top: 72}}><Logo height={84} /></div>
      <div style={{position: 'relative', background: '#fff', color: ink, borderRadius: 32, padding: '64px 60px 56px', boxShadow: '0 40px 90px rgba(0,0,0,.45)'}}>
        <div style={{display: 'flex', alignItems: 'center', gap: 26, marginBottom: 44}}>
          {l.avatar ? <Img src={staticFile(l.avatar)} style={{width: 124, height: 124, borderRadius: '50%', objectFit: 'cover'}} /> : <div style={{width: 124, height: 124, borderRadius: '50%', background: b.ink}} />}
          <div style={{flex: 1}}>
            <div style={{fontSize: 44, fontWeight: 900}}>{l.speaker || b.name}</div>
            <div style={{fontSize: 34, color: '#536471', fontWeight: 500}}>{l.handle || l.footer}</div>
          </div>
          <div style={{background: b.accent, color: '#fff', fontSize: 30, fontWeight: 800, padding: '16px 34px', borderRadius: 999}}>Follow</div>
        </div>
        {l.stat && <div style={{fontFamily: HEAD, fontSize: Math.min(230, 1500 / l.stat.length), fontWeight: 800, letterSpacing: '-.04em', lineHeight: 1, marginBottom: 22}}>{l.stat}</div>}
        <div style={{fontSize: l.role === 'cta' ? 84 : fit(l.text.length, 92, 54, 34), fontWeight: 700, lineHeight: 1.18, letterSpacing: '-.02em', textWrap: 'pretty' as never}}>
          <Marked text={l.text} mark={l.highlight} style={{fontWeight: 900, background: alpha(b.accent, 0.22), padding: '0 8px', margin: '0 -8px', borderRadius: 8}} />
        </div>
        {l.role === 'cta' && l.handle && <div style={{marginTop: 38, display: 'inline-flex', alignItems: 'center', gap: 16, background: b.accent, color: '#fff', fontSize: 42, fontWeight: 800, padding: '22px 44px', borderRadius: 999}}>Follow {l.handle} <Arrow color="#fff" size={28} /></div>}
        <div style={{marginTop: 46, paddingTop: 30, borderTop: '2px solid #EFF3F4', display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#536471', fontSize: 30, fontWeight: 500}}>
          <span>{l.n > 1 ? `${l.i + 1} of ${l.n}` : l.footer}</span>
          {l.n > 1 && !l.last ? <span style={{display: 'flex', alignItems: 'center', gap: 14, color: ink, fontWeight: 700}}>Swipe <Arrow color={ink} size={30} /></span> : <span style={{color: ink, fontWeight: 700}}>{l.n > 1 ? l.footer : ''}</span>}
        </div>
      </div>
      {l.n > 1 && <div style={{position: 'relative', display: 'flex', justifyContent: 'center', marginTop: 44}}><Dots index={l.i} count={l.n} on={b.foreground} off={alpha(b.foreground, 0.25)} /></div>}
    </AbsoluteFill>
  );
};

const Photo: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  if (l.role === 'cta') return <Cta l={l} />;
  if (!l.photo) return <Bold l={l} />;
  // The photo is 4:5 with the face near its middle. Slide it up until the face sits about a third of the way down,
  // so the chin ends above the words. The head never leaves the top, and the picture always reaches the dark part.
  const ih = Math.max(l.W * 1.25, l.H * 0.84), iw = ih * 0.8;
  const fy = l.faceY ?? 0.45, fh = l.faceH ?? 0.38;
  const up = Math.round(Math.max(0, Math.min(fy * ih - l.H * 0.35, (fy - fh * 0.85) * ih - 40, ih - l.H * 0.84)));
  return (
    <AbsoluteFill style={{background: b.background, color: '#fff'}}>
      <Img src={staticFile(l.photo)} style={{position: 'absolute', left: (l.W - iw) / 2, top: -up, width: iw, height: ih, objectFit: 'cover'}} />
      <div style={{position: 'absolute', inset: 0, background: `linear-gradient(to bottom, rgba(0,0,0,.3) 0%, transparent 18%, transparent 57%, ${alpha(b.background, 0.9)} 70%, ${b.background} 82%)`}} />
      <div style={{position: 'absolute', top: 84, left: 88, right: 88, display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
        <Logo height={88} />
        {l.n > 1 && <div style={{fontSize: 32, fontWeight: 700, background: alpha(b.background, 0.7), padding: '10px 22px', borderRadius: 40}}>{l.i + 1}/{l.n}</div>}
      </div>
      <div style={{position: 'absolute', left: 88, right: 88, bottom: 176}}>
        <div style={{width: 110, height: 12, borderRadius: 6, background: b.accent, marginBottom: 24}} />
        {l.stat && <div style={{fontFamily: HEAD, fontSize: Math.min(190, 1250 / l.stat.length), fontWeight: 800, letterSpacing: '-.05em', lineHeight: 0.95, marginBottom: 14}}>{l.stat}</div>}
        <div style={{fontFamily: HEAD, fontSize: l.stat ? fit(l.text.length, 54, 42) : fit(l.text.length, 84, 50), fontWeight: 800, lineHeight: 1.06, letterSpacing: TIGHT, textWrap: 'balance' as never, textShadow: '0 4px 30px rgba(0,0,0,.5)'}}>
          <Marked text={l.text} mark={l.highlight} style={{color: b.accentSoft}} />
        </div>
      </div>
      <Foot l={l} ink="rgba(255,255,255,.8)" hi={b.accentSoft} />
    </AbsoluteFill>
  );
};

/** Light pages in the website's own colors: soft white, navy headings, orange only as small marks. */
const Clean: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  if (l.role === 'cta') return <Cta l={l} light />;
  const face = l.first && l.photo;
  return (
    <AbsoluteFill style={{background: b.paper, color: b.ink}}>
      <div style={{position: 'absolute', right: -60, bottom: 150, fontFamily: HEAD, fontSize: 640, lineHeight: 0.8, fontWeight: 800, color: alpha(b.ink, 0.045)}}>{l.n > 1 ? two(l.i + 1) : '“'}</div>
      <div style={{position: 'absolute', top: 84, left: 88, right: 88, display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}><Logo height={92} /><Counter l={l} color={alpha(b.ink, 0.55)} /></div>
      {face && <Img src={staticFile(l.wide ?? l.photo!)} style={{position: 'absolute', left: 88, right: 88, top: 220, width: 904, height: 520, objectFit: 'cover', objectPosition: l.wide ? '50% 30%' : faceAt(l, 904, 520), borderRadius: 32}} />}
      <div style={{position: 'absolute', left: 88, right: 88, top: face ? 790 : 220, bottom: 200, display: 'flex', flexDirection: 'column', justifyContent: face ? 'flex-start' : 'center'}}>
        {!face && <div style={{display: 'flex', alignItems: 'center', gap: 14, color: b.accentInk, fontSize: 30, fontWeight: 800, letterSpacing: '.16em', marginBottom: 30}}><span style={{width: 56, height: 6, borderRadius: 3, background: b.accent}} />{l.role === 'stat' ? 'THE NUMBER' : l.role === 'quote' ? 'WORTH SAVING' : `POINT ${two(l.i)}`}</div>}
        {l.stat && <div style={{fontFamily: HEAD, fontSize: Math.min(300, 1750 / l.stat.length), fontWeight: 800, letterSpacing: '-.05em', lineHeight: 0.95, marginBottom: 26}}>{l.stat}</div>}
        <div style={{fontFamily: HEAD, fontSize: l.stat ? fit(l.text.length, 70, 50) : face ? fit(l.text.length, 96, 64) : fit(l.text.length, 120, 62), fontWeight: 800, lineHeight: 1.08, letterSpacing: TIGHT, textWrap: 'balance' as never}}>
          <Marked text={l.text} mark={l.highlight} style={{color: b.accentInk}} />
        </div>
      </div>
      <div style={{position: 'absolute', left: 88, right: 88, bottom: 150, height: 2, background: alpha(b.ink, 0.12)}} />
      <Foot l={l} ink={alpha(b.ink, 0.7)} hi={b.accentInk} />
    </AbsoluteFill>
  );
};

/** Your photo in its own frame on every page, so the words never sit on your face. */
const Frame: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  if (l.role === 'cta') return <Cta l={l} />;
  if (!l.photo) return <Bold l={l} />;
  return (
    <AbsoluteFill style={{background: b.deep, color: b.foreground}}>
      <Img src={staticFile(l.wide ?? l.photo)} style={{position: 'absolute', left: 56, top: 56, width: 968, height: 640, objectFit: 'cover', objectPosition: l.wide ? '50% 40%' : faceAt(l, 968, 640), borderRadius: 32}} />
      <div style={{position: 'absolute', left: 88, top: 88}}><Logo height={84} /></div>
      {l.n > 1 && <div style={{position: 'absolute', right: 88, top: 96, fontSize: 32, fontWeight: 700, background: alpha(b.deep, 0.75), padding: '10px 22px', borderRadius: 999}}>{l.i + 1}/{l.n}</div>}
      <div style={{position: 'absolute', left: 88, right: 88, top: 740, bottom: 180, display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
        {l.stat && <div style={{fontFamily: HEAD, fontSize: Math.min(200, 1300 / l.stat.length), fontWeight: 800, letterSpacing: '-.05em', lineHeight: 0.95, marginBottom: 14}}>{l.stat}</div>}
        <div style={{fontFamily: HEAD, fontSize: l.stat ? fit(l.text.length, 56, 42) : fit(l.text.length, 92, 52), fontWeight: 800, lineHeight: 1.07, letterSpacing: TIGHT, textWrap: 'balance' as never}}>
          <Marked text={l.text} mark={l.highlight} style={{color: b.accentSoft}} />
        </div>
      </div>
      <Foot l={l} ink={alpha(b.foreground, 0.75)} hi={b.accentSoft} />
    </AbsoluteFill>
  );
};

/** Very large type. The key words sit in a white block. */
const Poster: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  if (l.role === 'cta') return <Cta l={l} />;
  const dark = l.i % 2 === 0;
  const bg = dark ? b.background : b.deep;
  return (
    <AbsoluteFill style={{background: bg, color: b.foreground}}>
      <div style={{position: 'absolute', left: 0, top: 0, bottom: 0, width: 18, background: b.accent}} />
      <div style={{position: 'absolute', top: 84, left: 100, right: 88, display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}><Logo height={84} /><Counter l={l} color={alpha(b.foreground, 0.6)} /></div>
      <div style={{position: 'absolute', left: 100, right: 76, top: 200, bottom: 190, display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
        {l.stat && <div style={{fontFamily: HEAD, fontSize: Math.min(300, 1650 / l.stat.length), fontWeight: 800, letterSpacing: '-.05em', lineHeight: 0.9, marginBottom: 30}}>{l.stat}</div>}
        <div style={{fontFamily: HEAD, textTransform: 'uppercase', fontSize: l.stat ? fit(l.text.length, 66, 46) : fit(l.text.length, 150, 66, 24), fontWeight: 800, lineHeight: 1.16, letterSpacing: '-.035em', textWrap: 'balance' as never}}>
          <Marked text={l.text} mark={l.highlight} style={{background: `linear-gradient(transparent 9%, ${b.foreground} 9%, ${b.foreground} 93%, transparent 93%)`, color: bg, padding: '0 14px', margin: '0 8px 0 -4px'}} />
        </div>
      </div>
      <div style={{position: 'absolute', left: 100, right: 88, bottom: 84, display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 32, fontWeight: 700}}>
        <span style={{color: alpha(b.foreground, 0.75)}}>{l.handle || l.speaker || b.name}</span>
        {l.n > 1 ? <span style={{display: 'flex', alignItems: 'center', gap: 16, color: b.accentSoft, letterSpacing: '.14em', fontWeight: 900}}>SWIPE <Arrow color={b.accentSoft} size={34} /></span> : <span style={{color: b.accentSoft}}>{l.footer}</span>}
      </div>
    </AbsoluteFill>
  );
};

const looks = {bold: Bold, notes: Notes, tweet: Tweet, photo: Photo, clean: Clean, frame: Frame, poster: Poster};

/** One still: a quote card or a carousel page. Rendered by scripts/cards.mjs. */
export const Card: React.FC<CardProps> = (p) => {
  ensureFonts();
  const b = resolveBrand(p.brand);
  const {width, height} = useVideoConfig();
  const n = p.count ?? 1, i = p.index ?? 0;
  const View = looks[p.template ?? 'bold'] ?? Bold;
  return (
    <BrandContext.Provider value={b}>
      <AbsoluteFill style={{fontFamily: b.font, overflow: 'hidden'}}>
        <View l={{...p, role: p.role ?? 'point', b, W: width, H: height, i, n, first: n > 1 && i === 0, last: n > 1 && i === n - 1}} />
      </AbsoluteFill>
    </BrandContext.Provider>
  );
};
