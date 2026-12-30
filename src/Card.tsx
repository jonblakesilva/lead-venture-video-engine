import React from 'react';
import {AbsoluteFill, Img, staticFile, useVideoConfig} from 'remotion';
import {Brand, BrandContext, BrandInput, alpha, resolveBrand} from './brand';
import {ensureFonts} from './fonts';
import {Logo} from './Logo';

/**
 * Eleven looks for the same words:
 * bold   dark brand slides with shapes that run across the swipe
 * notes  paper, marker highlights and handwriting
 * tweet  a post card with the speaker's face and name
 * photo  a frame of the speaker behind every line
 * clean  light pages in the website's colors
 * frame  the speaker's photo in its own frame above the words
 * poster very large type
 * editorial  a magazine page on warm paper: thin rules, a big page number, a pull quote
 * chat       the line as message bubbles on a plain phone-style thread
 * checklist  a numbered step on a path, with ticks across the top for page n of N
 * spotlight  the speaker lit from behind on a dark stage, the line beside them
 * Orange is kept for the button and small marks, as the website's design guide asks: no orange glow, and the big number is never orange.
 * Every page carries the logo.
 */
export type Template = 'bold' | 'notes' | 'tweet' | 'photo' | 'clean' | 'frame' | 'poster' | 'editorial' | 'chat' | 'checklist' | 'spotlight';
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

/** W and H are the box the words are laid out in. On a 9:16 story that box is the middle of the frame: T pixels at the top and Bm at the bottom are left clear for the app's own buttons, and only backgrounds reach into them. Both are 0 on a 4:5 or square card. */
type Look = CardProps & {b: Brand; W: number; H: number; T: number; Bm: number; i: number; n: number; last: boolean; first: boolean};
/** Instagram and Facebook Stories cover the top and bottom of a 1080x1920 picture: about 250 px and 340 px (Meta's guide for Stories ads). */
export const STORY_SAFE = {top: 250, bottom: 340};
/** A layer that fills the whole picture, past the layout box, so a background has no edge on a story. */
const bleed = (l: Look): React.CSSProperties => ({position: 'absolute', left: 0, right: 0, top: -l.T, bottom: -l.Bm});
/** The root of a look: the layout box in its background color, with the same color carried to the top and bottom of a story. */
const Page: React.FC<{l: Look; background: string; style?: React.CSSProperties; children: React.ReactNode}> = ({l, background, style, children}) => (
  <AbsoluteFill style={{background, ...style}}>
    {l.T > 0 && <div style={{position: 'absolute', left: 0, right: 0, top: -l.T, height: l.T + 1, background}} />}
    {l.Bm > 0 && <div style={{position: 'absolute', left: 0, right: 0, bottom: -l.Bm, height: l.Bm + 1, background}} />}
    {children}
  </AbsoluteFill>
);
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
    <Page l={l} background={b.background} style={{color: b.foreground}}>
      <div style={{...bleed(l), backgroundImage: `linear-gradient(${alpha(b.foreground, 0.045)} 1px, transparent 1px), linear-gradient(90deg, ${alpha(b.foreground, 0.045)} 1px, transparent 1px)`, backgroundSize: '90px 90px'}} />
      <div style={{...bleed(l), background: `radial-gradient(circle at 100% 0%, ${alpha(b.foreground, 0.07)}, transparent 50%)`}} />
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
    </Page>
  );
};

const Notes: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  const paper = '#F6F6F4', ink = b.ink, pen = b.accentInk;
  if (l.role === 'cta') return <Cta l={l} light />;
  const marker = {background: `linear-gradient(transparent 12%, ${alpha(b.accent, 0.3)} 12%, ${alpha(b.accent, 0.3)} 90%, transparent 90%)`, padding: '0 10px', margin: '0 -10px', borderRadius: 8};
  const note = l.first ? (l.speaker ? `notes from ${l.speaker.split(' ')[0]}` : 'read this') : l.role === 'stat' ? 'the number' : l.role === 'quote' ? 'write this down' : `note #${l.i}`;
  return (
    <Page l={l} background={paper} style={{color: ink}}>
      <div style={{...bleed(l), backgroundImage: `linear-gradient(${alpha(ink, 0.07)} 2px, transparent 2px)`, backgroundSize: '100% 96px', backgroundPosition: `0 ${250 + l.T}px`}} />
      <div style={{position: 'absolute', left: 64, top: -l.T, bottom: -l.Bm, width: 3, background: alpha(b.accentInk, 0.3)}} />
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
    </Page>
  );
};

const Tweet: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  const ink = '#0F1419';
  return (
    <Page l={l} background={b.background} style={{color: b.foreground, padding: 64, justifyContent: 'center'}}>
      <div style={{...bleed(l), background: `radial-gradient(circle at 0% 100%, ${alpha(b.foreground, 0.06)}, transparent 50%), radial-gradient(circle at 100% 0%, ${alpha(b.foreground, 0.08)}, transparent 45%)`}} />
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
    </Page>
  );
};

const Photo: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  if (l.role === 'cta') return <Cta l={l} />;
  if (!l.photo) return <Bold l={l} />;
  // The photo is 4:5 with the face near its middle. Slide it up until the face sits about a third of the way down,
  // so the chin ends above the words. The head never leaves the top, and the picture always reaches the dark part.
  // On a story the photo starts at the very top of the picture (T above the layout box), so it is that much taller.
  const ih = Math.max(l.W * 1.25, l.T + l.H * 0.84), iw = ih * 0.8;
  const fy = l.faceY ?? 0.45, fh = l.faceH ?? 0.38;
  const up = Math.round(Math.max(0, Math.min(fy * ih - l.T - l.H * 0.35, (fy - fh * 0.85) * ih - l.T - 40, ih - l.T - l.H * 0.84)));
  return (
    <Page l={l} background={b.background} style={{color: '#fff'}}>
      <Img src={staticFile(l.photo)} style={{position: 'absolute', left: (l.W - iw) / 2, top: -l.T - up, width: iw, height: ih, objectFit: 'cover'}} />
      {l.T > 0 && <div style={{position: 'absolute', left: 0, right: 0, top: -l.T, height: l.T, background: 'rgba(0,0,0,.3)'}} />}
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
    </Page>
  );
};

/** Light pages in the website's own colors: soft white, navy headings, orange only as small marks. */
const Clean: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  if (l.role === 'cta') return <Cta l={l} light />;
  const face = l.first && l.photo;
  return (
    <Page l={l} background={b.paper} style={{color: b.ink}}>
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
    </Page>
  );
};

/** Your photo in its own frame on every page, so the words never sit on your face. */
const Frame: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  if (l.role === 'cta') return <Cta l={l} />;
  if (!l.photo) return <Bold l={l} />;
  return (
    <Page l={l} background={b.deep} style={{color: b.foreground}}>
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
    </Page>
  );
};

/** Very large type. The key words sit in a white block. */
const Poster: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  if (l.role === 'cta') return <Cta l={l} />;
  const dark = l.i % 2 === 0;
  const bg = dark ? b.background : b.deep;
  return (
    <Page l={l} background={bg} style={{color: b.foreground}}>
      <div style={{position: 'absolute', left: 0, top: -l.T, bottom: -l.Bm, width: 18, background: b.accent}} />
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
    </Page>
  );
};

/** Largest type that keeps text inside a w x h box: no word wider than the box and no more lines than fit. */
const sizeFor = (text: string, w: number, h: number, big: number, small: number, lh = 1.08) => {
  const cw = 0.56, longest = Math.max(1, ...text.split(/\s+/).map((x) => x.length));
  return Math.round(Math.max(small, Math.min(big, w / (longest * cw), Math.sqrt((w * h) / (Math.max(1, text.length) * cw * lh * 1.3)))));
};
const Tick: React.FC<{size: number; color: string; weight?: number}> = ({size, color, weight = 3.2}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={weight} strokeLinecap="round" strokeLinejoin="round"><path d="M5 12.8l4.4 4.4L19 7.4" /></svg>
);
/** The one orange button, used on the last page of the new looks. */
const Follow: React.FC<{l: Look; size?: number}> = ({l, size = 46}) => (l.handle ? (
  <div style={{display: 'inline-flex', alignItems: 'center', gap: size * 0.4, background: l.b.accent, color: '#fff', fontSize: size, fontWeight: 800, padding: `${Math.round(size * 0.56)}px ${Math.round(size * 1.1)}px`, borderRadius: 999, whiteSpace: 'nowrap'}}>Follow {l.handle} <Arrow color="#fff" size={size * 0.65} /></div>
) : null);
/** The speaker's face in a circle, cut from the 4:5 photo so the face sits in the middle. Falls back to the square face crop. */
const FaceCircle: React.FC<{l: Look; size: number; zoom?: number; duotone?: boolean; style?: React.CSSProperties}> = ({l, size, zoom = 1.5, duotone, style}) => {
  if (!l.photo && !l.avatar) return null;
  const w = size * zoom, h = w * 1.25;
  const top = Math.max(size - h, Math.min(0, size / 2 - (l.faceY ?? 0.45) * h));
  const tone = duotone ? 'grayscale(1) brightness(1.55) contrast(1.25)' : undefined;
  return (
    <div style={{position: 'relative', flex: 'none', width: size, height: size, borderRadius: '50%', overflow: 'hidden', background: l.b.ink, ...style}}>
      {l.photo ? <Img src={staticFile(l.photo)} style={{position: 'absolute', left: (size - w) / 2, top, width: w, height: h, objectFit: 'cover', filter: tone}} /> : <Img src={staticFile(l.avatar!)} style={{width: '100%', height: '100%', objectFit: 'cover', filter: tone}} />}
      {duotone && <div style={{position: 'absolute', inset: 0, background: l.b.ink, mixBlendMode: 'screen'}} />}
    </div>
  );
};
const label = (l: Look) => (l.role === 'stat' ? 'THE NUMBER' : l.role === 'quote' ? 'WORTH SAVING' : `POINT ${two(l.i)}`);

/** A magazine page: warm paper, thin rules that run from page to page, a large page number and a pull quote. */
const Editorial: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  const paper = '#F6F6F4', ink = b.ink, soft = alpha(ink, 0.6);
  const caps: React.CSSProperties = {fontSize: 26, fontWeight: 700, letterSpacing: '.22em', textTransform: 'uppercase'};
  const under: React.CSSProperties = {background: `linear-gradient(transparent 88%, ${b.accent} 88%, ${b.accent} 96%, transparent 96%)`};
  const inner = !l.first && l.n > 1 && l.role !== 'cta';
  const pull = l.role === 'quote' || l.n < 2;
  const L = l.first || l.n < 2 ? 88 : 0, R = l.last || l.n < 2 ? 88 : 0;
  const byline = (
    <div style={{display: 'flex', alignItems: 'center', gap: 30}}>
      <FaceCircle l={l} size={pull ? 150 : 190} duotone style={{border: `3px solid ${ink}`}} />
      <div><div style={{fontSize: 38, fontWeight: 900}}>{l.speaker || b.name}</div>{l.n > 1 && (l.footer || l.handle) && <div style={{...caps, color: soft, marginTop: 8}}>{l.footer || l.handle}</div>}</div>
    </div>
  );
  return (
    <Page l={l} background={paper} style={{color: ink}}>
      <div style={{position: 'absolute', left: L, right: R, top: 76, height: 6, background: ink}} />
      <div style={{position: 'absolute', left: L, right: R, top: 90, height: 2, background: ink}} />
      <div style={{position: 'absolute', left: 88, right: 88, top: 118, display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
        <Logo height={72} />
        <div style={{...caps, color: soft}}>{l.n > 1 ? `${b.name} · ${two(l.i + 1)}/${two(l.n)}` : b.name}</div>
      </div>
      <div style={{position: 'absolute', left: L, right: R, top: 216, height: 2, background: alpha(ink, 0.25)}} />
      {inner && (
        <div style={{position: 'absolute', left: 88, right: 88, top: 262, display: 'flex', alignItems: 'flex-end', gap: 30}}>
          <div style={{fontFamily: HEAD, fontSize: l.stat ? 130 : 230, lineHeight: 0.8, fontWeight: 800, letterSpacing: '-.04em', color: 'transparent', WebkitTextStroke: `${l.stat ? 3 : 4}px ${ink}`}}>{two(l.i + 1)}</div>
          <div style={{...caps, color: b.accentInk, paddingBottom: 6}}>{label(l)}</div>
          <div style={{flex: 1, height: 2, background: alpha(ink, 0.25), marginBottom: 16}} />
        </div>
      )}
      <div style={{position: 'absolute', left: 88, right: 88, top: inner ? (l.stat ? 410 : 510) : 262, bottom: 196, display: 'flex', flexDirection: 'column', justifyContent: inner ? 'flex-start' : 'center'}}>
        {l.first && <div style={{...caps, color: b.accentInk, marginBottom: 34}}>{l.speaker ? `In ${l.speaker.split(' ')[0]}'s words` : b.name}</div>}
        {pull && l.role !== 'cta' && <div style={{fontFamily: HEAD, fontSize: 230, lineHeight: 0.72, height: 112, fontWeight: 800, color: ink}}>“</div>}
        {l.stat && <div style={{fontFamily: HEAD, fontSize: Math.min(280, 1700 / l.stat.length), fontWeight: 800, letterSpacing: '-.05em', lineHeight: 0.95, marginBottom: 26}}>{l.stat}</div>}
        <div style={{fontFamily: HEAD, fontWeight: 800, lineHeight: 1.1, letterSpacing: TIGHT, textWrap: 'balance' as never, fontSize: l.stat ? sizeFor(l.text, 904, 220, 66, 44, 1.1) : l.role === 'cta' ? sizeFor(l.text, 904, 400, 112, 60, 1.1) : l.first ? sizeFor(l.text, 904, 430, 128, 62, 1.1) : pull ? sizeFor(l.text, 904, 440, 96, 52, 1.1) : sizeFor(l.text, 904, 500, 100, 52, 1.1)}}>
          <Marked text={l.text} mark={l.highlight} style={under} />
        </div>
        {l.role === 'cta' && <div style={{marginTop: 48}}><Follow l={l} /></div>}
        {(l.first || pull || l.role === 'cta') && (l.photo || l.avatar) && <div style={{marginTop: 54, paddingTop: 40, borderTop: `2px solid ${alpha(ink, 0.25)}`}}>{byline}</div>}
      </div>
      <div style={{position: 'absolute', left: L, right: R, bottom: 150, height: 2, background: ink}} />
      <Foot l={l} ink={alpha(ink, 0.7)} hi={b.accentInk} />
    </Page>
  );
};

/** Split a long line into two message bubbles at a comma or full stop, never inside the marked words. Every word stays. */
const bubbles = (text: string, mark?: string) => {
  if (text.length < 50) return [text];
  const a = mark ? text.indexOf(mark) : -1, z = a < 0 ? -1 : a + mark!.length;
  let best = -1, gap = Infinity;
  for (const m of text.matchAll(/[.!?,;:] /g)) {
    const cut = m.index! + 2;
    if ((cut > a && cut < z) || cut < 16 || text.length - cut < 16) continue;
    const d = Math.abs(cut - text.length / 2);
    if (d < gap) { gap = d; best = cut; }
  }
  return best < 0 ? [text] : [text.slice(0, best).trimEnd(), text.slice(best)];
};
/** The line as messages from the speaker on a plain thread. Our own drawing, not any app's screen. */
const Chat: React.FC<{l: Look}> = ({l}) => {
  const {b} = l;
  const ink = b.ink, soft = alpha(ink, 0.6), wide = 860;
  const parts = l.stat || l.first || l.role === 'cta' ? [l.text] : bubbles(l.text, l.highlight);
  const boxH = l.stat ? 300 : parts.length > 1 ? 230 : 560;
  const size = Math.min(...parts.map((t) => sizeFor(t, wide - 100, boxH, l.first || l.role === 'cta' ? 98 : l.stat ? 64 : 84, 44, 1.12)));
  const bubble = (lastOne: boolean): React.CSSProperties => ({alignSelf: 'flex-start', maxWidth: wide, background: ink, color: '#fff', padding: '34px 50px 40px', borderRadius: 52, borderBottomLeftRadius: lastOne ? 12 : 52, fontFamily: HEAD, fontWeight: 800, lineHeight: 1.12, letterSpacing: TIGHT, fontSize: size, textWrap: 'pretty' as never});
  return (
    <Page l={l} background={b.paper} style={{color: ink}}>
      <div style={{position: 'absolute', left: 0, right: 0, top: -l.T, height: 216 + l.T, background: '#fff', borderBottom: `2px solid ${alpha(ink, 0.1)}`, display: 'flex', alignItems: 'center', gap: 26, padding: `${20 + l.T}px 72px 0`}}>
        {l.avatar ? <Img src={staticFile(l.avatar)} style={{width: 108, height: 108, borderRadius: '50%', objectFit: 'cover'}} /> : <div style={{width: 108, height: 108, borderRadius: '50%', background: ink}} />}
        <div style={{flex: 1}}>
          <div style={{fontSize: 42, fontWeight: 900}}>{l.speaker || b.name}</div>
          <div style={{fontSize: 30, fontWeight: 500, color: soft}}>{l.handle || l.footer}</div>
        </div>
        <Logo height={76} />
      </div>
      {l.n > 1 && <div style={{position: 'absolute', left: 0, right: 0, top: 250, display: 'flex', justifyContent: 'center'}}><div style={{fontSize: 26, fontWeight: 700, color: soft, background: alpha(ink, 0.07), padding: '8px 26px', borderRadius: 999}}>{l.i + 1} of {l.n}</div></div>}
      <div style={{position: 'absolute', left: 72, right: 72, top: l.n > 1 ? 320 : 260, bottom: 196, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 16}}>
        {l.stat && (
          <div style={{position: 'relative', alignSelf: 'flex-start', background: '#fff', border: `6px solid ${ink}`, borderRadius: 52, padding: '22px 52px 30px', fontFamily: HEAD, fontWeight: 800, letterSpacing: '-.05em', lineHeight: 1, fontSize: Math.min(210, 1250 / l.stat.length), boxShadow: `0 18px 40px ${alpha(ink, 0.14)}`}}>
            {l.stat}
            <div style={{position: 'absolute', right: -14, top: -14, width: 44, height: 44, borderRadius: '50%', background: b.accent, border: `6px solid ${b.paper}`}} />
          </div>
        )}
        {parts.map((t, k) => <div key={k} style={bubble(k === parts.length - 1)}><Marked text={t} mark={l.highlight} style={{color: b.accentSoft}} /></div>)}
        {l.n > 1 && !l.last && <div style={{alignSelf: 'flex-start', display: 'flex', gap: 12, background: alpha(ink, 0.09), padding: '28px 34px', borderRadius: 44, borderBottomLeftRadius: 12, marginTop: 6}}>{[0.3, 0.45, 0.6].map((o) => <div key={o} style={{width: 20, height: 20, borderRadius: '50%', background: alpha(ink, o)}} />)}</div>}
        {l.role === 'cta' && <div style={{alignSelf: 'flex-end', marginTop: 26}}><Follow l={l} size={44} /></div>}
      </div>
      <div style={{position: 'absolute', left: 72, right: 72, bottom: 64, height: 92, borderRadius: 999, background: '#fff', border: `2px solid ${alpha(ink, 0.14)}`, display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0 40px', fontSize: 30, fontWeight: 700}}>
        <span style={{color: soft}}>{l.n > 1 && !l.last ? l.handle || l.speaker || b.name : l.footer || l.handle}</span>
        {l.n > 1 && !l.last ? <span style={{display: 'flex', alignItems: 'center', gap: 14, letterSpacing: '.14em', fontWeight: 900}}>SWIPE <Arrow color={ink} size={30} /></span> : <span style={{color: soft}}>{l.n > 1 ? l.handle : ''}</span>}
      </div>
    </Page>
  );
};

/** A numbered step on a path that runs from page to page, with a tick for every page already read. */
const Checklist: React.FC<{l: Look}> = ({l}) => {
  const {b, W} = l;
  const ink = b.ink, D = 220, cy = 400, done = l.role === 'cta';
  const node = 44, span = l.n > 1 ? (W - 176 - node) / (l.n - 1) : 0;
  const inBox = W - 176 - 112;
  return (
    <Page l={l} background={b.paper} style={{color: ink}}>
      <div style={{position: 'absolute', top: 76, left: 88, right: 88, display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}><Logo height={80} /><Counter l={l} color={alpha(ink, 0.55)} /></div>
      {l.n > 1 && (
        <div style={{position: 'absolute', left: 88, right: 88, top: 196, height: node}}>
          <div style={{position: 'absolute', left: node / 2, right: node / 2, top: node / 2 - 2, height: 4, background: alpha(ink, 0.15)}} />
          <div style={{position: 'absolute', left: node / 2, width: span * l.i, top: node / 2 - 2, height: 4, background: ink}} />
          {Array.from({length: l.n}, (_, k) => {
            const ticked = k < l.i || (done && k === l.i), here = k === l.i && !done;
            return (
              <div key={k} style={{position: 'absolute', left: k * span, top: 0, width: node, height: node, borderRadius: '50%', boxSizing: 'border-box', display: 'flex', alignItems: 'center', justifyContent: 'center', background: ticked ? ink : '#fff', border: `${here ? 5 : 3}px solid ${ticked || here ? ink : alpha(ink, 0.22)}`}}>
                {ticked ? <Tick size={26} color="#fff" weight={3.6} /> : here ? <div style={{width: 16, height: 16, borderRadius: '50%', background: b.accent}} /> : null}
              </div>
            );
          })}
        </div>
      )}
      {l.n > 1 && <div style={{position: 'absolute', left: l.first ? 88 + D / 2 : 0, right: l.last ? W - 88 - D / 2 : 0, top: cy - 3, height: 6, background: `repeating-linear-gradient(90deg, ${alpha(ink, 0.22)} 0 22px, transparent 22px 44px)`}} />}
      <div style={{position: 'absolute', left: 88, top: cy - D / 2, width: D, height: D, borderRadius: '50%', background: ink, color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: `0 0 0 14px ${b.paper}, 0 24px 50px ${alpha(ink, 0.25)}`}}>
        {done ? <Tick size={130} color="#fff" /> : l.first && (l.photo || l.avatar) ? <FaceCircle l={l} size={D - 16} zoom={1.45} /> : l.first || l.n < 2 ? <div style={{fontFamily: HEAD, fontSize: 250, fontWeight: 800, lineHeight: 0.7, height: 96}}>“</div> : <div style={{fontFamily: HEAD, fontSize: l.i > 9 ? 110 : 140, fontWeight: 800, letterSpacing: '-.04em', lineHeight: 1}}>{l.i}</div>}
      </div>
      {!l.first && !done && <div style={{position: 'absolute', left: 88 + D + 40, top: cy - 19, lineHeight: '38px', fontSize: 28, fontWeight: 800, letterSpacing: '.18em', color: alpha(ink, 0.6), background: b.paper, padding: '0 14px'}}>{l.n > 1 ? (l.role === 'stat' ? 'THE NUMBER' : `STEP ${two(l.i)}`) : 'WORTH SAVING'}</div>}
      <div style={{position: 'absolute', left: 88, right: 88, top: cy + D / 2 + 50, bottom: 190, display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
        <div style={{background: '#fff', borderRadius: 32, border: `2px solid ${alpha(ink, 0.1)}`, boxShadow: `0 20px 50px ${alpha(ink, 0.08)}`, padding: '52px 56px 56px'}}>
          {l.stat && <div style={{fontFamily: HEAD, fontSize: Math.min(230, 1400 / l.stat.length), fontWeight: 800, letterSpacing: '-.05em', lineHeight: 0.95, marginBottom: 26}}>{l.stat}</div>}
          <div style={{display: 'flex', gap: 30, alignItems: 'flex-start'}}>
            {!done && <div style={{flex: 'none', width: 68, height: 68, marginTop: 8, borderRadius: 18, boxSizing: 'border-box', display: 'flex', alignItems: 'center', justifyContent: 'center', background: l.first ? '#fff' : ink, border: `5px solid ${ink}`}}>{!l.first && <Tick size={44} color="#fff" weight={3.4} />}</div>}
            <div style={{fontFamily: HEAD, fontWeight: 800, lineHeight: 1.1, letterSpacing: TIGHT, textWrap: 'balance' as never, fontSize: l.stat ? sizeFor(l.text, inBox - 98, 190, 58, 40, 1.1) : done ? sizeFor(l.text, inBox, 260, 96, 54, 1.1) : sizeFor(l.text, inBox - 98, 400, l.first ? 96 : 84, 46, 1.1)}}>
              <Marked text={l.text} mark={l.highlight} style={{color: b.accentInk}} />
            </div>
          </div>
          {done && <div style={{marginTop: 40}}><Follow l={l} size={42} /></div>}
        </div>
      </div>
      <Foot l={l} ink={alpha(ink, 0.7)} hi={b.accentInk} />
    </Page>
  );
};

/** The speaker on a dark stage with a soft white light behind, the line beside them. No orange glow; the big number is white. */
const Spotlight: React.FC<{l: Look}> = ({l}) => {
  const {b, W, H} = l;
  const top = l.role === 'cta', px = 0.765;
  const ph = H * (top ? 0.5 : l.stat ? 0.47 : 0.52), col = 486;
  const lightY = l.cutout ? Math.round((1 - (ph * 0.62) / H) * 100) : 60;
  const circle = l.stat || top ? 400 : 440;
  return (
    <Page l={l} background={b.deep} style={{color: b.foreground}}>
      {/* On a story the light also reaches up past the layout box, at the same place and size, so it has no edge at the top. It stops where the box ends: the fade at the bottom finishes there. */}
      <div style={l.T + l.Bm > 0
        ? {...bleed(l), bottom: 0, background: `radial-gradient(circle ${Math.round(Math.hypot(W * px, Math.max(H * lightY / 100, H * (1 - lightY / 100))))}px at ${W * px}px ${l.T + (H * lightY) / 100}px, rgba(255,255,255,.44) 0%, rgba(255,255,255,.16) 22%, rgba(255,255,255,0) 54%)`}
        : {position: 'absolute', inset: 0, background: `radial-gradient(circle at ${px * 100}% ${lightY}%, rgba(255,255,255,.44) 0%, rgba(255,255,255,.16) 22%, rgba(255,255,255,0) 54%)`}} />
      {l.cutout ? (
        <>
          <Img src={staticFile(l.cutout)} style={{position: 'absolute', left: W * px - W / 2, bottom: 0, width: W, height: ph, objectFit: 'contain', objectPosition: 'center bottom', filter: 'brightness(1.12) drop-shadow(0 12px 30px rgba(0,0,0,.4))'}} />
          <div style={{position: 'absolute', left: 0, top: 0, bottom: 0, width: W * 0.6, background: `linear-gradient(90deg, ${b.deep} 0%, ${alpha(b.deep, 0.9)} 45%, ${alpha(b.deep, 0)} 100%)`}} />
          <div style={{position: 'absolute', left: 0, right: 0, bottom: 0, height: 340, background: `linear-gradient(${alpha(b.deep, 0)} 0%, ${alpha(b.deep, 0.95)} 58%, ${b.deep} 100%)`}} />
        </>
      ) : (
        <>
        {l.Bm > 0 && <div style={{position: 'absolute', left: 0, right: 0, bottom: 0, height: 340, background: `linear-gradient(${alpha(b.deep, 0)} 0%, ${b.deep} 100%)`}} />}
        <FaceCircle l={l} size={circle} zoom={1.35} style={{position: 'absolute', left: W * px - circle / 2, top: H * 0.6 - circle / 2, background: 'transparent', WebkitMaskImage: 'radial-gradient(circle, #000 60%, transparent 71%)', maskImage: 'radial-gradient(circle, #000 60%, transparent 71%)'}} />
        </>
      )}
      <div style={{position: 'absolute', top: 84, left: 88, right: 88, display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}><Logo height={88} /><Counter l={l} color={alpha(b.foreground, 0.6)} /></div>
      {l.stat && <div style={{position: 'absolute', left: 88, right: 88, top: 226, fontFamily: HEAD, fontSize: Math.min(250, 1600 / l.stat.length), fontWeight: 800, letterSpacing: '-.05em', lineHeight: 0.95, color: '#fff'}}>{l.stat}</div>}
      {top ? (
        <div style={{position: 'absolute', left: 88, right: 88, top: 236}}>
          <div style={{fontFamily: HEAD, fontWeight: 800, lineHeight: 1.06, letterSpacing: TIGHT, textWrap: 'balance' as never, fontSize: sizeFor(l.text, 904, 250, 100, 56)}}>{l.text}</div>
          <div style={{marginTop: 36}}><Follow l={l} size={42} /></div>
        </div>
      ) : (
        <div style={{position: 'absolute', left: 88, width: col, top: l.stat ? 226 + Math.min(250, 1600 / l.stat.length) + 20 : 220, bottom: 200, display: 'flex', flexDirection: 'column', justifyContent: l.stat ? 'flex-start' : 'center'}}>
          {!l.stat && <div style={{display: 'flex', alignItems: 'center', gap: 16, fontSize: 28, fontWeight: 800, letterSpacing: '.18em', color: alpha(b.foreground, 0.65), marginBottom: 30, textTransform: 'uppercase'}}><div style={{flex: 'none', width: 16, height: 16, borderRadius: 8, background: b.accentSoft}} />{l.first || l.n < 2 ? l.speaker || b.name : label(l)}</div>}
          <div style={{fontFamily: HEAD, fontWeight: 800, lineHeight: 1.07, letterSpacing: TIGHT, textWrap: (l.text.length > 60 ? 'pretty' : 'balance') as never, fontSize: Math.min(sizeFor(l.text, col, l.stat ? 520 : 700, 100, 44, 1.07), fit(l.text.length, 100, 50, l.stat ? 20 : 28))}}>
            <Marked text={l.text} mark={l.highlight} style={{color: b.accentSoft}} />
          </div>
        </div>
      )}
      <Foot l={l} ink={alpha(b.foreground, 0.75)} hi={b.accentSoft} />
    </Page>
  );
};

const looks = {bold: Bold, notes: Notes, tweet: Tweet, photo: Photo, clean: Clean, frame: Frame, poster: Poster, editorial: Editorial, chat: Chat, checklist: Checklist, spotlight: Spotlight};

/** One still: a quote card or a carousel page. Rendered by scripts/cards.mjs. */
export const Card: React.FC<CardProps> = (p) => {
  ensureFonts();
  const b = resolveBrand(p.brand);
  const {width, height} = useVideoConfig();
  const n = p.count ?? 1, i = p.index ?? 0;
  const View = looks[p.template ?? 'bold'] ?? Bold;
  // A 9:16 picture is a story: the same look is laid out in the part of the frame the app leaves clear.
  const story = height >= width * 1.6, k = height / 1920;
  const T = story ? Math.round(STORY_SAFE.top * k) : 0, Bm = story ? Math.round(STORY_SAFE.bottom * k) : 0;
  return (
    <BrandContext.Provider value={b}>
      <AbsoluteFill style={{fontFamily: b.font, overflow: 'hidden'}}>
        <div style={{position: 'absolute', left: 0, right: 0, top: T, height: height - T - Bm}}>
          <View l={{...p, role: p.role ?? 'point', b, W: width, H: height - T - Bm, T, Bm, i, n, first: n > 1 && i === 0, last: n > 1 && i === n - 1}} />
        </div>
      </AbsoluteFill>
    </BrandContext.Provider>
  );
};
