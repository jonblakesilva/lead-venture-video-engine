import React from 'react';
import {OffthreadVideo, interpolate, staticFile} from 'remotion';
import {alpha, mix, onColor, useBrand} from '../brand';
import {Captions, Word} from '../Captions';
import {Headline, Stage, StageSize, clamp, inOut, ramp, rise, useMotion, useStage} from '../motion';
import {SceneComponent} from './types';

export type FocusKey = {t: number; x: number; y?: number};
/** Interpolated crop focus (0 to 100 percent) at time t from tracking keyframes. */
export const focusAt = (t: number, keys: FocusKey[] | undefined, x = 50, y = 40) => {
  const k = (keys ?? []).filter((p) => Number.isFinite(p.t) && Number.isFinite(p.x)).sort((a, b) => a.t - b.t);
  if (!k.length) return {x, y};
  if (t <= k[0].t) return {x: k[0].x, y: k[0].y ?? y};
  for (let i = 1; i < k.length; i++)
    if (t <= k[i].t) {
      const p = (t - k[i - 1].t) / Math.max(1e-6, k[i].t - k[i - 1].t);
      return {x: k[i - 1].x + (k[i].x - k[i - 1].x) * p, y: (k[i - 1].y ?? y) + ((k[i].y ?? y) - (k[i - 1].y ?? y)) * p};
    }
  const last = k[k.length - 1];
  return {x: last.x, y: last.y ?? y};
};

const pct = (v: number) => Math.max(0, Math.min(100, v));

/**
 * Convert a subject position (percent of the source frame) into the CSS object-position that
 * centers the crop on it. CSS positions the overflow, not the subject, so a face at 30% of a wide
 * frame needs a smaller value than 30% once the frame is cropped to vertical.
 */
export const cropPosition = (subject: {x: number; y: number}, sourceAspect: number | undefined, boxAspect: number) => {
  if (!sourceAspect || !(sourceAspect > 0) || !(boxAspect > 0)) return subject;
  const axis = (value: number, visible: number) => (visible >= 0.999 ? 50 : pct(((value / 100 - visible / 2) / (1 - visible)) * 100));
  return {x: axis(subject.x, Math.min(1, boxAspect / sourceAspect)), y: axis(subject.y, Math.min(1, sourceAspect / boxAspect))};
};

/** Speaker footage that fills its parent. Shows a neutral stand-in when no footage is supplied. */
export const Footage: React.FC<{
  video?: string; focusX?: number; focusY?: number; zoom?: number; fit?: 'cover' | 'contain';
  blur?: number; muted?: boolean; volume?: number; startFrom?: number; dim?: number; effect?: React.CSSProperties;
}> = ({video, focusX = 50, focusY = 40, zoom = 1, fit = 'cover', blur = 0, muted, volume = 1, startFrom, dim = 0, effect}) => {
  const b = useBrand();
  const style: React.CSSProperties = {
    position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: fit, objectPosition: `${pct(focusX)}% ${pct(focusY)}%`,
    transform: `scale(${zoom})`, transformOrigin: `${pct(focusX)}% ${pct(focusY)}%`, filter: blur ? `blur(${blur}px)` : undefined,
  };
  return (
    <div style={{position: 'absolute', inset: 0, overflow: 'hidden', background: '#05070b', ...effect}}>
      {video ? (
        <OffthreadVideo src={staticFile(video)} style={style} muted={muted} volume={volume} startFrom={startFrom} />
      ) : (
        <div style={{...style, background: `linear-gradient(160deg, ${mix(b.background, '#ffffff', 0.22)}, ${mix(b.background, '#000000', 0.2)})`}}>
          <svg viewBox="0 0 100 100" preserveAspectRatio="xMidYMax meet" style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
            <circle cx={50} cy={46} r={13} fill={alpha(b.foreground, 0.28)} />
            <path d="M18 100 C 20 74, 34 64, 50 64 C 66 64, 80 74, 82 100 Z" fill={alpha(b.foreground, 0.28)} />
          </svg>
        </div>
      )}
      {dim > 0 && <div style={{position: 'absolute', inset: 0, background: `rgba(0,0,0,${dim})`}} />}
    </div>
  );
};

/** Name and title bar. */
export const LowerThirdBar: React.FC<{name: string; title?: string; p: number}> = ({name, title, p}) => {
  const b = useBrand();
  const {w, h} = useStage();
  const u = Math.min(w, h) / 1080;
  const vertical = h > w;
  return (
    <div style={{position: 'absolute', left: w * 0.06, bottom: h * (vertical ? 0.3 : 0.12), display: 'flex', alignItems: 'stretch', fontFamily: b.font, clipPath: `inset(0 ${100 - p * 100}% 0 0)`}}>
      <div style={{width: 14 * u, background: b.accent, borderRadius: 4 * u}} />
      <div style={{background: alpha(b.background, 0.92), color: b.foreground, padding: `${18 * u}px ${32 * u}px`, borderRadius: `0 ${16 * u}px ${16 * u}px 0`, transform: `translateX(${(1 - p) * -40 * u}px)`}}>
        <div style={{fontSize: 52 * u, fontWeight: 900, lineHeight: 1.1}}>{name}</div>
        {title && <div style={{fontSize: 32 * u, color: b.accent, fontWeight: 700, marginTop: 4 * u}}>{title}</div>}
      </div>
    </div>
  );
};

/** Labels that float around the speaker. */
export const FloatingChips: React.FC<{items: string[]; frame: number; pop: (d?: number, damping?: number) => number}> = ({items, frame, pop}) => {
  const b = useBrand();
  const {w, h} = useStage();
  const u = Math.min(w, h) / 1080;
  const spots = [[0.06, 0.16], [0.56, 0.24], [0.08, 0.5], [0.58, 0.58]];
  return (
    <>
      {items.slice(0, 4).map((x, i) => {
        const p = pop(8 + i * 12, 10);
        const bob = Math.sin(frame / 18 + i * 1.7) * 12 * u;
        return (
          <div key={i} style={{position: 'absolute', left: w * spots[i][0], top: h * spots[i][1] + bob, maxWidth: w * 0.38, padding: `${18 * u}px ${28 * u}px`, borderRadius: 26 * u, background: i % 2 ? b.accent : alpha(b.background, 0.92), color: i % 2 ? onColor(b.accent) : b.foreground, border: `${3 * u}px solid ${b.accent}`, fontFamily: b.font, fontSize: 38 * u, fontWeight: 900, lineHeight: 1.15, transform: `scale(${p}) rotate(${(i % 2 ? 3 : -3) * (2 - Math.min(1, p))}deg)`, boxShadow: '0 20px 40px rgba(0,0,0,.4)'}}>
            {x}
          </div>
        );
      })}
    </>
  );
};

const sampleWords = (text: string, start = 0.2, per = 0.34): Word[] => text.split(/\s+/).filter(Boolean).map((w, i) => ({text: w, start: start + i * per, end: start + (i + 1) * per - 0.04}));
const Fill: React.FC<{children: React.ReactNode}> = ({children}) => {
  const {w, h} = useStage();
  return <div style={{position: 'absolute', left: 0, top: 0, width: w, height: h, overflow: 'hidden'}}>{children}</div>;
};

/** Graphics panel above, speaker below, with a divider that wipes across. */
export const SplitScreen: SceneComponent = ({video, focusX, title = 'Key idea', items = []}) => {
  const b = useBrand();
  const {w, h} = useStage();
  const {frame, pop} = useMotion();
  const top = h * 0.48 * inOut(frame, 0, 16);
  return (
    <Fill>
      <div style={{position: 'absolute', left: 0, right: 0, top, bottom: 0}}><Footage video={video} focusX={focusX} /></div>
      <div style={{position: 'absolute', left: 0, top: 0, width: w, height: top, overflow: 'hidden'}}>
        <StageSize.Provider value={{w, h: h * 0.48}}>
          <Stage>
            <Headline text={title} size={66} delay={10} />
            {items.slice(0, 3).map((x, i) => (
              <div key={i} style={{fontSize: 44, fontWeight: 700, marginBottom: 20, display: 'flex', gap: 18, ...rise(pop(20 + i * 8), 30)}}><span style={{color: b.accent}}>→</span>{x}</div>
            ))}
          </Stage>
        </StageSize.Provider>
      </div>
      <div style={{position: 'absolute', left: 0, top: top - 5, height: 10, width: w * inOut(frame, 6, 24), background: b.accent}} />
    </Fill>
  );
};

/** Slow push toward the speaker that snaps tighter on the emphasized line. */
export const PushIn: SceneComponent = ({video, focusX, title = 'This is the part that matters.'}) => {
  const {frame, durationInFrames, fps} = useMotion();
  const snap = Math.round(durationInFrames * 0.55);
  const zoom = interpolate(frame, [0, snap], [1, 1.1], clamp) + (frame >= snap ? 0.16 * ramp(frame, snap, snap + 5) : 0);
  return (
    <Fill>
      <Footage video={video} focusX={focusX} focusY={34} zoom={zoom} />
      <Captions words={sampleWords(title, snap / fps, 0.3)} variant="energy" />
    </Fill>
  );
};

/** Word-by-word captions sized to carry the frame. */
export const KineticCaptions: SceneComponent = ({video, focusX, title = 'Every word lands on the beat.'}) => (
  <Fill>
    <Footage video={video} focusX={focusX} dim={0.25} />
    <Captions words={sampleWords(title, 0.3, 0.42)} variant="stack" bottom={0.4} />
  </Fill>
);

/** Whole frame shown sharp on top of a blurred, enlarged copy. Useful for landscape footage in a vertical frame. */
export const BackgroundBlur: SceneComponent = ({video, focusX, title}) => {
  const b = useBrand();
  const {w, h} = useStage();
  const {frame, pop} = useMotion();
  const p = pop(2, 16);
  const cardW = w * 0.9, cardH = Math.min(h * 0.5, (cardW * 9) / 16);
  return (
    <Fill>
      <Footage video={video} focusX={focusX} zoom={1.25} blur={40} dim={0.35} muted />
      <div style={{position: 'absolute', left: (w - cardW) / 2, top: (h - cardH) / 2, width: cardW, height: cardH, borderRadius: 36, overflow: 'hidden', transform: `scale(${0.9 + 0.1 * p})`, opacity: Math.min(1, p), boxShadow: '0 40px 100px rgba(0,0,0,.6)', border: `4px solid ${alpha(b.foreground, 0.2)}`}}>
        <Footage video={video} focusX={focusX} />
      </div>
      {title && <div style={{position: 'absolute', left: w * 0.06, right: w * 0.06, top: (h - cardH) / 2 - 170, textAlign: 'center', fontFamily: b.font, color: b.foreground, fontSize: 64, fontWeight: 900, ...rise(ramp(frame, 10, 24))}}>{title}</div>}
    </Fill>
  );
};

/** Labels pop in and float around the speaker. */
export const FloatingGraphics: SceneComponent = ({video, focusX, items = []}) => {
  const {frame, pop} = useMotion();
  return (
    <Fill>
      <Footage video={video} focusX={focusX} />
      <FloatingChips items={items} frame={frame} pop={pop} />
    </Fill>
  );
};

/** Attention reset: a full-screen statement wipes over the speaker and clears again. */
export const FullScreen: SceneComponent = ({video, focusX, title = 'Stop scrolling.', subtitle}) => {
  const b = useBrand();
  const {w, h} = useStage();
  const {frame, durationInFrames} = useMotion();
  const inP = inOut(frame, 10, 24), outP = inOut(frame, durationInFrames - 26, durationInFrames - 12);
  const u = Math.min(w, h) / 1080;
  return (
    <Fill>
      <Footage video={video} focusX={focusX} zoom={1 + 0.06 * outP} />
      <div style={{position: 'absolute', inset: 0, background: b.accent, clipPath: `inset(${outP * 100}% 0 ${100 - inP * 100}% 0)`, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: onColor(b.accent), fontFamily: b.font, textAlign: 'center', padding: w * 0.08, boxSizing: 'border-box'}}>
        <div style={{fontSize: 150 * u, fontWeight: 900, lineHeight: 1, letterSpacing: -4 * u, transform: `scale(${0.8 + 0.2 * ramp(frame, 16, 30)})`}}>{title}</div>
        {subtitle && <div style={{fontSize: 52 * u, fontWeight: 700, marginTop: 30 * u, opacity: ramp(frame, 28, 40)}}>{subtitle}</div>}
      </div>
    </Fill>
  );
};

/** Name and title slide in beside an accent bar, hold, then leave. */
export const LowerThird: SceneComponent = ({video, focusX, title = 'Speaker name', subtitle = 'Title, Company'}) => {
  const {frame, durationInFrames} = useMotion();
  const p = inOut(frame, 10, 26) * (1 - inOut(frame, durationInFrames - 22, durationInFrames - 8));
  return (
    <Fill>
      <Footage video={video} focusX={focusX} />
      <LowerThirdBar name={title} title={subtitle} p={p} />
    </Fill>
  );
};

/** The speaker shrinks into a corner bubble while the lesson takes the frame. */
export const PictureInPicture: SceneComponent = ({video, focusX, title = 'On screen now', items = []}) => {
  const b = useBrand();
  const {w, h} = useStage();
  const {frame, pop} = useMotion();
  const p = inOut(frame, 8, 30);
  const size = Math.min(w, h) * 0.34;
  const margin = Math.min(w, h) * 0.05;
  const width = w + (size - w) * p, height = h + (size - h) * p;
  return (
    <Fill>
      <div style={{opacity: p}}>
        <Stage>
          <Headline text={title} size={72} delay={18} />
          {items.slice(0, 3).map((x, i) => (
            <div key={i} style={{fontSize: 46, fontWeight: 700, marginBottom: 22, display: 'flex', gap: 18, ...rise(pop(30 + i * 8), 30)}}><span style={{color: b.accent}}>{i + 1}.</span>{x}</div>
          ))}
        </Stage>
      </div>
      <div style={{position: 'absolute', left: (w - width - margin) * p, top: (h - height - margin * (h > w ? 6 : 1)) * p, width, height, borderRadius: p * size, overflow: 'hidden', border: `${6 * p}px solid ${b.accent}`, boxSizing: 'border-box', boxShadow: `0 20px 60px rgba(0,0,0,${0.5 * p})`}}>
        <Footage video={video} focusX={focusX} focusY={30} />
      </div>
    </Fill>
  );
};
