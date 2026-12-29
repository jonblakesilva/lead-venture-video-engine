import React from 'react';
import {Easing, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {alpha, useBrand} from './brand';

/** Size of the area a scene is drawn in. Defaults to the full composition. */
export const StageSize = React.createContext<{w: number; h: number} | null>(null);
export const useStage = () => {
  const {width, height} = useVideoConfig();
  return React.useContext(StageSize) ?? {w: width, h: height};
};

export const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
/** Eased 0..1 ramp between two frames. */
export const ramp = (f: number, a: number, b: number, from = 0, to = 1) =>
  interpolate(f, [a, b], [from, to], {...clamp, easing: Easing.out(Easing.cubic)});
export const inOut = (f: number, a: number, b: number, from = 0, to = 1) =>
  interpolate(f, [a, b], [from, to], {...clamp, easing: Easing.inOut(Easing.cubic)});

/** Spring helpers bound to the current frame. */
export const useMotion = () => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const pop = (delay = 0, damping = 13) => spring({frame: frame - delay, fps, config: {damping, mass: 0.7}});
  const soft = (delay = 0) => spring({frame: frame - delay, fps, config: {damping: 200}});
  return {frame, fps, durationInFrames, t: frame / fps, pop, soft};
};

/** Style for an element that rises and fades in. */
export const rise = (p: number, dist = 40): React.CSSProperties => ({
  opacity: Math.min(1, Math.max(0, p)),
  transform: `translateY(${(1 - p) * dist}px)`,
});

/**
 * Scene canvas. Every scene is designed on a 1080x1080 square that is scaled and centered in the
 * available area, so the same scene works in vertical, square, landscape and split panels and
 * always stays inside platform safe zones.
 */
export const Stage: React.FC<{children: React.ReactNode; bare?: boolean; center?: boolean; pad?: number}> = ({children, bare, center, pad = 72}) => {
  const b = useBrand();
  const {w, h} = useStage();
  const frame = useCurrentFrame();
  const s = Math.min(w / 1080, h / 1080);
  const drift = Math.sin(frame / 50) * 4;
  return (
    <div style={{position: 'absolute', left: 0, top: 0, width: w, height: h, overflow: 'hidden', background: bare ? 'transparent' : b.background}}>
      {!bare && (
        <>
          <div style={{position: 'absolute', inset: 0, background: `radial-gradient(circle at ${78 + drift}% 12%, ${alpha(b.accent, 0.2)}, transparent 46%)`}} />
          <div style={{position: 'absolute', inset: 0, background: `radial-gradient(circle at ${8 - drift}% 96%, ${alpha(b.foreground, 0.07)}, transparent 42%)`, WebkitMaskImage: 'linear-gradient(#000 55%, transparent)', maskImage: 'linear-gradient(#000 55%, transparent)'}} />
        </>
      )}
      <div
        style={{
          position: 'absolute', left: (w - 1080 * s) / 2, top: (h - 1080 * s) / 2, width: 1080, height: 1080,
          transform: `scale(${s})`, transformOrigin: 'top left', boxSizing: 'border-box', padding: pad,
          display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: center ? 'center' : 'stretch',
          textAlign: center ? 'center' : 'left', color: b.foreground, fontFamily: b.font,
        }}
      >
        {children}
      </div>
    </div>
  );
};

/** Small uppercase label above a headline. */
export const Eyebrow: React.FC<{children: React.ReactNode}> = ({children}) => {
  const b = useBrand();
  const {frame} = useMotion();
  return (
    <div style={{fontSize: 28, fontWeight: 700, letterSpacing: 5, color: b.accent, textTransform: 'uppercase', marginBottom: 20, opacity: ramp(frame, 0, 10)}}>
      {children}
    </div>
  );
};

/** Headline that rises in word by word. */
export const Headline: React.FC<{text: string; size?: number; delay?: number; style?: React.CSSProperties}> = ({text, size = 76, delay = 0, style}) => {
  const {pop} = useMotion();
  return (
    <div style={{fontSize: size, fontWeight: 900, lineHeight: 1.06, letterSpacing: -1.5, marginBottom: 36, ...style}}>
      {text.split(/\s+/).filter(Boolean).map((word, i) => {
        const p = pop(delay + i * 3, 16);
        return (
          <span key={i} style={{display: 'inline-block', marginRight: '0.25em', ...rise(p, 34)}}>{word}</span>
        );
      })}
    </div>
  );
};

/** Rounded panel in the brand panel color. */
export const Panel: React.FC<{children?: React.ReactNode; style?: React.CSSProperties}> = ({children, style}) => {
  const b = useBrand();
  return (
    <div style={{background: b.panel, borderRadius: 28, padding: 32, border: `1px solid ${alpha(b.foreground, 0.1)}`, boxSizing: 'border-box', ...style}}>
      {children}
    </div>
  );
};

export const formatNumber = (n: number, decimals = 0) =>
  n.toLocaleString('en-US', {minimumFractionDigits: decimals, maximumFractionDigits: decimals});

/** Check mark drawn with a stroke animation. */
export const Check: React.FC<{p: number; size?: number; color?: string}> = ({p, size = 44, color}) => {
  const b = useBrand();
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" style={{flexShrink: 0}}>
      <path d="M4 12.5 L10 18 L20 6" fill="none" stroke={color ?? b.accent} strokeWidth={3.2} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={26} strokeDashoffset={26 * (1 - Math.min(1, Math.max(0, p)))} />
    </svg>
  );
};
export const Cross: React.FC<{p: number; size?: number; color?: string}> = ({p, size = 44, color = '#f87171'}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" style={{flexShrink: 0, opacity: Math.min(1, Math.max(0, p)), transform: `scale(${0.6 + 0.4 * Math.min(1, p)})`}}>
    <path d="M6 6 L18 18 M18 6 L6 18" fill="none" stroke={color} strokeWidth={3.2} strokeLinecap="round" />
  </svg>
);
