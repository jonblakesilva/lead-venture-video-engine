import React from 'react';
import {alpha, mix, onColor, useBrand} from '../brand';
import {Logo} from '../Logo';
import {Stage, formatNumber, inOut, ramp, useMotion, useStage} from '../motion';
import {SceneComponent, SceneData} from './types';

/**
 * Overlays float over the speaker instead of replacing the picture. They have no background, enter
 * with a spring and fade out on their own. Use them with mode "float" in a short, or as a full
 * overlay in a long video. position: top, bottom, left, right or center.
 */
const HAND = 'Caveat, cursive';
const HEAD = "'Bricolage Grotesque', Inter, sans-serif";

const useFloat = () => {
  const {frame, durationInFrames, pop, soft} = useMotion();
  const out = 1 - inOut(frame, durationInFrames - 10, durationInFrames - 2);
  return {frame, durationInFrames, pop, soft, out};
};
const Float: React.FC<{position?: SceneData['position']; wide?: number; narrow?: number; children: React.ReactNode}> = ({position, wide = 780, narrow = 640, children}) => {
  const b = useBrand();
  const {w, h} = useStage();
  const {out} = useFloat();
  // Phones are small, so overlays are drawn a quarter larger on vertical video.
  // The 4:5 feed frame (and the square cut from it) is tall but much shorter than 9:16: the face sits nearer the top, so there
  // the overlay keeps its plain size and starts just under the logo. Nothing changes on a 9:16 frame.
  const tall = h > w * 1.2, feed = tall && h < w * 1.6, u = (Math.min(w, h) / 1080) * (tall && !feed ? 1.25 : 1);
  const spot = position ?? (tall ? 'top' : 'right');
  const width = Math.min(tall ? wide : narrow, (w * 0.92) / u);
  const left = spot === 'left' ? w * 0.05 : spot === 'right' ? w - w * 0.05 - width * u : (w - width * u) / 2;
  const place: React.CSSProperties = spot === 'top' ? {top: h * (feed ? 0.135 : tall ? 0.12 : 0.08), transformOrigin: 'left top', transform: `scale(${u})`}
    : spot === 'bottom' ? {bottom: h * (tall ? 0.3 : 0.1), transformOrigin: 'left bottom', transform: `scale(${u})`}
    : {top: h / 2, transformOrigin: 'left center', transform: `translateY(-50%) scale(${u})`};
  return <div style={{position: 'absolute', left, width, opacity: out, color: b.foreground, fontFamily: b.font, display: 'flex', flexDirection: 'column', alignItems: spot === 'left' ? 'flex-start' : spot === 'right' ? 'flex-end' : 'center', ...place}}>{children}</div>;
};
const Glass: React.FC<{children: React.ReactNode; p: number; style?: React.CSSProperties; tilt?: number}> = ({children, p, style, tilt = 0}) => {
  const b = useBrand();
  return (
    <div style={{background: alpha(b.background, 0.88), border: `2px solid ${alpha(b.foreground, 0.16)}`, borderRadius: 34, padding: '30px 38px', boxShadow: `0 30px 70px rgba(0,0,0,.5), 0 0 0 1px ${alpha(b.accent, 0.25)}`, backdropFilter: 'blur(14px)',
      opacity: Math.min(1, p * 1.4), transform: `translateY(${(1 - p) * 36}px) scale(${0.9 + 0.1 * p}) rotate(${tilt * (1 - Math.min(1, p))}deg)`, ...style}}>
      {children}
    </div>
  );
};
const Kicker: React.FC<{children: React.ReactNode}> = ({children}) => {
  const b = useBrand();
  return <div style={{display: 'flex', alignItems: 'center', gap: 12, color: b.accent, fontSize: 26, fontWeight: 900, letterSpacing: '.16em', textTransform: 'uppercase'}}><span style={{width: 12, height: 12, borderRadius: 6, background: b.accent}} />{children}</div>;
};

/** A glass card with one number that counts up. */
export const StatPop: SceneComponent = ({title = 'Result', subtitle, metric = 0, prefix = '', suffix = '', position}) => {
  const b = useBrand();
  const {frame, pop} = useFloat();
  const p = ramp(frame, 6, 38);
  return (
    <Float position={position} wide={680} narrow={560}>
      <Glass p={pop(0)} tilt={-4}>
        <Kicker>{title}</Kicker>
        <div style={{fontFamily: HEAD, fontSize: 150, fontWeight: 800, letterSpacing: '-.04em', lineHeight: 1, color: b.accent, margin: '10px 0 6px'}}>{prefix}{formatNumber(metric * p, Number.isInteger(metric) ? 0 : 1)}{suffix}</div>
        <div style={{height: 8, borderRadius: 4, background: alpha(b.foreground, 0.14)}}><div style={{height: 8, borderRadius: 4, background: b.accent, width: `${p * 100}%`}} /></div>
        {subtitle && <div style={{fontSize: 32, fontWeight: 700, marginTop: 16, opacity: ramp(frame, 26, 40)}}>{subtitle}</div>}
      </Glass>
    </Float>
  );
};

/** One or two words slam in on an accent block. */
export const KeywordPill: SceneComponent = ({title, keyword = 'Keyword', position}) => {
  const b = useBrand();
  const {frame, pop} = useFloat();
  const wipe = inOut(frame, 2, 14);
  return (
    <Float position={position}>
      {title && <div style={{fontSize: 38, fontWeight: 900, textShadow: '0 3px 16px rgba(0,0,0,.7)', marginBottom: 14, opacity: ramp(frame, 0, 10)}}>{title}</div>}
      <div style={{position: 'relative', transform: `rotate(-2.5deg) scale(${0.86 + 0.14 * pop(2, 9)})`}}>
        <div style={{position: 'absolute', inset: 0, background: b.accent, borderRadius: 22, clipPath: `inset(0 ${100 - wipe * 100}% 0 0)`, boxShadow: '0 24px 50px rgba(0,0,0,.45)'}} />
        <div style={{position: 'relative', fontFamily: HEAD, fontSize: keyword.length > 14 ? 92 : 128, fontWeight: 800, letterSpacing: '-.03em', lineHeight: 1, padding: '22px 40px 28px', color: onColor(b.accent), clipPath: `inset(0 ${100 - wipe * 100}% 0 0)`}}>{keyword}</div>
      </div>
    </Float>
  );
};

/** A handwritten note with an arrow that draws toward the speaker. */
export const CalloutArrow: SceneComponent = ({title = 'This part', subtitle, position}) => {
  const b = useBrand();
  const {frame} = useFloat();
  const draw = inOut(frame, 10, 30);
  return (
    <Float position={position} wide={760} narrow={560}>
      <div style={{fontFamily: HAND, fontSize: 104, lineHeight: 0.95, color: b.accent, transform: 'rotate(-4deg)', textShadow: '0 4px 0 rgba(0,0,0,.55), 0 0 26px rgba(0,0,0,.6)', clipPath: `inset(-20% ${100 - inOut(frame, 0, 16) * 100}% -20% -5%)`}}>{title}</div>
      {subtitle && <div style={{fontSize: 34, fontWeight: 700, marginTop: 10, textShadow: '0 3px 14px rgba(0,0,0,.8)', opacity: ramp(frame, 14, 26)}}>{subtitle}</div>}
      <svg width={220} height={200} viewBox="0 0 220 200" fill="none" stroke={b.accent} strokeWidth={10} strokeLinecap="round" strokeLinejoin="round" style={{marginTop: 8, filter: 'drop-shadow(0 4px 0 rgba(0,0,0,.5))'}}>
        <path d="M30 10c-18 70 20 130 110 150" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - draw} />
        <path d="M104 128l40 34-50 16" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - inOut(frame, 26, 36)} />
      </svg>
    </Float>
  );
};

/** Text messages that arrive one at a time, with typing dots before each reply. */
export const TextBubble: SceneComponent = ({title, items = [], position}) => {
  const b = useBrand();
  const {frame, pop} = useFloat();
  const rows = items.slice(0, 3), gap = 30;
  return (
    <Float position={position} wide={780} narrow={620}>
      <div style={{width: '100%', display: 'flex', flexDirection: 'column', gap: 16}}>
        {title && <div style={{alignSelf: 'center', fontSize: 26, fontWeight: 700, background: alpha(b.background, 0.8), padding: '8px 22px', borderRadius: 30, opacity: ramp(frame, 0, 8)}}>{title}</div>}
        {rows.map((x, i) => {
          const at = 6 + i * gap, mine = i % 2 === 0, p = pop(at, 12);
          const typing = !mine && frame >= at - 16 && frame < at;
          if (frame < at && !typing) return null;
          return (
            <div key={i} style={{alignSelf: mine ? 'flex-end' : 'flex-start', maxWidth: '82%', background: mine ? b.accent : '#fff', color: mine ? onColor(b.accent) : '#111', fontSize: 38, fontWeight: 700, lineHeight: 1.25, padding: '22px 30px', borderRadius: 34, borderBottomRightRadius: mine ? 8 : 34, borderBottomLeftRadius: mine ? 34 : 8,
              boxShadow: '0 18px 40px rgba(0,0,0,.4)', transformOrigin: mine ? 'right bottom' : 'left bottom', transform: typing ? undefined : `scale(${0.6 + 0.4 * p})`, opacity: typing ? 1 : Math.min(1, p * 1.5)}}>
              {typing ? <span style={{display: 'flex', gap: 10, padding: '8px 4px'}}>{[0, 1, 2].map((k) => <span key={k} style={{width: 16, height: 16, borderRadius: 8, background: '#9aa0a6', opacity: 0.4 + 0.6 * Math.abs(Math.sin((frame + k * 4) / 5))}} />)}</span> : x}
            </div>
          );
        })}
      </div>
    </Float>
  );
};

const Star: React.FC<{p: number; color: string}> = ({p, color}) => (
  <svg width={84} height={84} viewBox="0 0 24 24" style={{transform: `scale(${0.4 + 0.6 * p}) rotate(${(1 - p) * -40}deg)`, opacity: Math.min(1, p * 1.6)}}><path d="M12 2l2.9 6.3 6.9.8-5.1 4.7 1.4 6.8L12 17.2 5.9 20.6l1.4-6.8L2.2 9.1l6.9-.8z" fill={color} /></svg>
);
/** Five stars land, then a review count climbs from one number to another. */
export const ReviewStars: SceneComponent = ({title = 'Google reviews', subtitle, values = [0, 0], position}) => {
  const b = useBrand();
  const {frame, pop} = useFloat();
  const [from, to] = [values[0] ?? 0, values[1] ?? values[0] ?? 0];
  const n = from + (to - from) * ramp(frame, 24, 64);
  return (
    <Float position={position} wide={760} narrow={600}>
      <Glass p={pop(0)}>
        <div style={{display: 'flex', gap: 6, marginBottom: 12}}>{[0, 1, 2, 3, 4].map((i) => <Star key={i} p={pop(4 + i * 4, 9)} color="#FBBF24" />)}</div>
        <div style={{display: 'flex', alignItems: 'baseline', gap: 20}}>
          <div style={{fontFamily: HEAD, fontSize: 140, fontWeight: 800, letterSpacing: '-.04em', lineHeight: 1}}>{formatNumber(n)}</div>
          <div style={{fontSize: 36, fontWeight: 700, color: b.muted}}>{title}</div>
        </div>
        {to !== from && <div style={{fontSize: 30, fontWeight: 700, color: b.accent, marginTop: 8}}>up from {formatNumber(from)}{subtitle ? ` ${subtitle}` : ''}</div>}
      </Glass>
    </Float>
  );
};

/** Steps along a line. The active step moves forward as the speaker goes. */
export const ProgressSteps: SceneComponent = ({title, items = [], position}) => {
  const b = useBrand();
  const {frame, durationInFrames, pop} = useFloat();
  const rows = items.slice(0, 4), per = Math.max(12, (durationInFrames - 20) / Math.max(1, rows.length));
  const active = Math.min(rows.length - 1, Math.floor(Math.max(0, frame - 8) / per));
  return (
    <Float position={position} wide={780} narrow={760}>
      <Glass p={pop(0)} style={{width: '100%', boxSizing: 'border-box'}}>
        {title && <div style={{marginBottom: 22}}><Kicker>{title}</Kicker></div>}
        <div style={{display: 'flex', alignItems: 'flex-start'}}>
          {rows.map((x, i) => {
            const on = i <= active, now = i === active;
            return (
              <div key={i} style={{flex: 1, textAlign: 'center', position: 'relative'}}>
                {i > 0 && <div style={{position: 'absolute', right: '50%', top: 33, width: '100%', height: 6, background: alpha(b.foreground, 0.16)}}><div style={{height: 6, background: b.accent, width: `${i <= active ? 100 : i === active + 1 ? ramp(frame, 8 + active * per + per * 0.6, 8 + (active + 1) * per) * 100 : 0}%`}} /></div>}
                <div style={{position: 'relative', margin: '0 auto', width: 72, height: 72, borderRadius: 36, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 34, fontWeight: 900, background: on ? b.accent : mix(b.background, b.foreground, 0.16), color: on ? onColor(b.accent) : b.muted, transform: `scale(${now ? 1.14 : 1})`, boxShadow: now ? `0 0 0 10px ${alpha(b.accent, 0.25)}` : undefined}}>{i + 1}</div>
                <div style={{fontSize: 28, fontWeight: 700, lineHeight: 1.2, marginTop: 16, padding: '0 8px', color: on ? b.foreground : b.muted}}>{x}</div>
              </div>
            );
          })}
        </div>
      </Glass>
    </Float>
  );
};

/** The old price gets crossed out and the new one lands. */
export const PriceSlash: SceneComponent = ({title = 'Price', subtitle, values = [0, 0], prefix = '$', suffix = '', position}) => {
  const b = useBrand();
  const {frame, pop} = useFloat();
  const strike = inOut(frame, 14, 26);
  return (
    <Float position={position} wide={720} narrow={560}>
      <Glass p={pop(0)} tilt={3}>
        <Kicker>{title}</Kicker>
        <div style={{display: 'flex', alignItems: 'center', gap: 30, marginTop: 10}}>
          <div style={{position: 'relative', fontFamily: HEAD, fontSize: 84, fontWeight: 800, color: b.muted}}>
            {prefix}{formatNumber(values[0] ?? 0)}
            <div style={{position: 'absolute', left: -8, top: '52%', height: 10, borderRadius: 5, background: '#f87171', width: `calc(${strike * 100}% + ${16 * strike}px)`, transform: 'rotate(-8deg)', transformOrigin: 'left'}} />
          </div>
          <div style={{fontFamily: HEAD, fontSize: 150, fontWeight: 800, letterSpacing: '-.04em', lineHeight: 1, color: b.accent, transform: `scale(${pop(24, 8)})`, transformOrigin: 'left center'}}>{prefix}{formatNumber(values[1] ?? 0)}<span style={{fontSize: 44, color: b.foreground}}>{suffix}</span></div>
        </div>
        {subtitle && <div style={{fontSize: 32, fontWeight: 700, marginTop: 12, opacity: ramp(frame, 32, 44)}}>{subtitle}</div>}
      </Glass>
    </Float>
  );
};

/** A month that fills up with booked days. */
export const CalendarFill: SceneComponent = ({title = 'This month', subtitle = 'days booked', metric = 12, position}) => {
  const b = useBrand();
  const {frame, pop} = useFloat();
  const total = Math.max(0, Math.min(28, Math.round(metric)));
  // A fixed scatter, so the same days fill on every render.
  const order = Array.from({length: 28}, (_, i) => (i * 11 + 5) % 28);
  const filled = Math.round(total * ramp(frame, 8, 8 + total * 2.2));
  return (
    <Float position={position} wide={620} narrow={520}>
      <Glass p={pop(0)}>
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 18}}><Kicker>{title}</Kicker><div style={{fontSize: 30, fontWeight: 900}}><span style={{color: b.accent, fontSize: 46}}>{filled}</span> {subtitle}</div></div>
        <div style={{display: 'grid', gridTemplateColumns: 'repeat(7, 1fr)', gap: 10}}>
          {Array.from({length: 28}, (_, i) => {
            const rank = order.indexOf(i), on = rank < filled, fresh = rank === filled - 1;
            return <div key={i} style={{aspectRatio: '1', borderRadius: 12, background: on ? b.accent : alpha(b.foreground, 0.1), transform: `scale(${fresh ? 1.18 : 1})`, display: 'flex', alignItems: 'center', justifyContent: 'center', color: on ? onColor(b.accent) : alpha(b.foreground, 0.4), fontSize: 22, fontWeight: 900}}>{on ? '✓' : i + 1}</div>;
          })}
        </div>
      </Glass>
    </Float>
  );
};

/** Phone-style alerts that drop in from the top and stack. */
export const ToastStack: SceneComponent = ({items = [], labels = [], position}) => {
  const b = useBrand();
  const {frame, pop} = useFloat();
  const rows = items.slice(0, 3), gap = 24;
  const shown = rows.filter((_, i) => frame >= 4 + i * gap).length;
  return (
    <Float position={position} wide={780} narrow={620}>
      <div style={{width: '100%', position: 'relative', height: 150 + (shown - 1) * 26}}>
        {rows.map((x, i) => {
          const p = pop(4 + i * gap, 12), depth = Math.max(0, shown - 1 - i);
          if (frame < 4 + i * gap) return null;
          return (
            <div key={i} style={{position: 'absolute', left: 0, right: 0, top: 0, zIndex: i, display: 'flex', alignItems: 'center', gap: 22, background: 'rgba(250,250,250,.96)', color: '#111', borderRadius: 34, padding: '22px 26px', boxShadow: '0 24px 50px rgba(0,0,0,.45)',
              transform: `translateY(${(1 - p) * -160 + (shown - 1 - depth) * 26}px) scale(${1 - depth * 0.05})`, opacity: Math.min(1, p * 1.6) * (1 - depth * 0.18)}}>
              <div style={{width: 76, height: 76, borderRadius: 20, background: b.accent, flexShrink: 0, display: 'flex', alignItems: 'center', justifyContent: 'center'}}><div style={{width: 30, height: 30, borderRadius: 15, background: onColor(b.accent)}} /></div>
              <div style={{flex: 1}}><div style={{fontSize: 34, fontWeight: 900, lineHeight: 1.2}}>{x}</div>{labels[i] && <div style={{fontSize: 26, color: '#555', fontWeight: 500}}>{labels[i]}</div>}</div>
              <div style={{fontSize: 24, color: '#777', alignSelf: 'flex-start'}}>now</div>
            </div>
          );
        })}
      </div>
    </Float>
  );
};

/** A line that draws left to right with a marker for each milestone. */
export const TimelineBar: SceneComponent = ({title, items = [], labels = [], position}) => {
  const b = useBrand();
  const {frame, pop} = useFloat();
  const rows = items.slice(0, 4), line = inOut(frame, 6, 16 + rows.length * 16);
  return (
    <Float position={position} wide={780} narrow={760}>
      <Glass p={pop(0)} style={{width: '100%', boxSizing: 'border-box', padding: '30px 44px 34px'}}>
        {title && <Kicker>{title}</Kicker>}
        <div style={{position: 'relative', height: 190, marginTop: 14}}>
          <div style={{position: 'absolute', left: 0, right: 0, top: 86, height: 8, borderRadius: 4, background: alpha(b.foreground, 0.15)}}><div style={{height: 8, borderRadius: 4, background: b.accent, width: `${line * 100}%`}} /></div>
          {rows.map((x, i) => {
            const at = rows.length > 1 ? i / (rows.length - 1) : 0.5, p = pop(8 + at * rows.length * 16, 10);
            return (
              <div key={i} style={{position: 'absolute', left: `${11 + at * 78}%`, top: 0, width: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', opacity: Math.min(1, p * 1.5)}}>
                <div style={{fontFamily: HEAD, fontSize: 40, fontWeight: 800, color: b.accent, whiteSpace: 'nowrap', height: 62, transform: `translateY(${(1 - p) * 14}px)`}}>{labels[i] ?? ''}</div>
                <div style={{width: 34, height: 34, borderRadius: 17, margin: '9px 0', background: b.accent, border: `6px solid ${b.background}`, boxSizing: 'content-box', transform: `scale(${p})`}} />
                <div style={{fontSize: 27, fontWeight: 700, whiteSpace: 'nowrap', marginTop: 6}}>{x}</div>
              </div>
            );
          })}
        </div>
      </Glass>
    </Float>
  );
};

/** Dims the picture except one box, for pointing at part of a screen recording. values: left, top, width, height in percent. */
export const Spotlight: SceneComponent = ({title, values = [30, 30, 40, 30]}) => {
  const b = useBrand();
  const {w, h} = useStage();
  const {frame, out} = useFloat();
  const p = inOut(frame, 0, 14) * out;
  const [x, y, bw, bh] = [0, 1, 2, 3].map((i) => Math.max(0, Math.min(100, values[i] ?? 0)));
  const u = Math.min(w, h) / 1080;
  return (
    <div style={{position: 'absolute', inset: 0, overflow: 'hidden'}}>
      <div style={{position: 'absolute', left: `${x}%`, top: `${y}%`, width: `${bw}%`, height: `${bh}%`, borderRadius: 22 * u, boxShadow: `0 0 0 ${Math.max(w, h) * 2}px rgba(0,0,0,${0.62 * p})`, outline: `${6 * u}px solid ${alpha(b.accent, p)}`, transform: `scale(${1.08 - 0.08 * p})`}} />
      {title && <div style={{position: 'absolute', left: `${x}%`, top: `calc(${y}% - ${76 * u}px)`, background: b.accent, color: onColor(b.accent), fontFamily: b.font, fontSize: 34 * u, fontWeight: 900, padding: `${10 * u}px ${22 * u}px`, borderRadius: 14 * u, opacity: p, transform: `translateY(${(1 - p) * 14 * u}px)`}}>{title}</div>}
    </div>
  );
};

/** Chapter title: a big number, a wipe and the title. */
export const ChapterCard: SceneComponent = ({title = 'Chapter title', subtitle, metric = 1}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const wipe = inOut(frame, 6, 24);
  return (
    <Stage>
      <div style={{fontFamily: HEAD, fontSize: 420, fontWeight: 800, lineHeight: 0.8, letterSpacing: '-.05em', color: 'transparent', WebkitTextStroke: `6px ${alpha(b.accent, 0.9)}`, transform: `translateX(${(1 - pop(0, 16)) * -80}px)`, opacity: Math.min(1, pop(0, 16) * 1.5)}}>{String(Math.round(metric)).padStart(2, '0')}</div>
      <div style={{height: 14, borderRadius: 7, background: b.accent, width: 936 * wipe, margin: '40px 0 34px'}} />
      <div style={{fontFamily: HEAD, fontSize: title.length > 26 ? 84 : 112, fontWeight: 800, lineHeight: 1.02, letterSpacing: '-.03em', clipPath: `inset(0 ${100 - inOut(frame, 14, 34) * 100}% 0 0)`}}>{title}</div>
      {subtitle && <div style={{fontSize: 44, fontWeight: 700, color: b.muted, marginTop: 22, opacity: ramp(frame, 30, 44)}}>{subtitle}</div>}
    </Stage>
  );
};

/** Opening sting: a ring opens, the logo lands and the name wipes in. */
export const LogoSting: SceneComponent = ({title, subtitle}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const ring = inOut(frame, 0, 26);
  const name = title ?? b.name;
  return (
    <Stage center>
      <div style={{position: 'relative', width: 420, height: 420, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
        <div style={{position: 'absolute', inset: 0, borderRadius: '50%', border: `${22 - 14 * ring}px solid ${b.accent}`, transform: `scale(${0.3 + 0.7 * ring})`, opacity: 1 - inOut(frame, 30, 48) * 0.65}} />
        <div style={{position: 'absolute', inset: 40, borderRadius: '50%', background: alpha(b.accent, 0.16), transform: `scale(${pop(8, 10)})`}} />
        <div style={{transform: `scale(${pop(10, 8)})`}}>{b.logo ? <Logo height={190} /> : <div style={{fontFamily: HEAD, fontSize: 220, fontWeight: 800, color: b.accent}}>{name[0]}</div>}</div>
      </div>
      <div style={{fontFamily: HEAD, fontSize: name.length > 16 ? 88 : 120, fontWeight: 800, letterSpacing: '-.03em', lineHeight: 1, marginTop: 44, clipPath: `inset(0 ${50 - inOut(frame, 22, 42) * 50}% 0 ${50 - inOut(frame, 22, 42) * 50}%)`}}>{name}</div>
      {subtitle && <div style={{fontSize: 46, fontWeight: 700, color: b.muted, marginTop: 20, opacity: ramp(frame, 40, 54)}}>{subtitle}</div>}
    </Stage>
  );
};
