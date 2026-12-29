import React from 'react';
import {interpolate} from 'remotion';
import {alpha, onColor, useBrand} from '../brand';
import {Check, Cross, Eyebrow, Headline, Panel, Stage, clamp, formatNumber, ramp, rise, useMotion} from '../motion';
import {SceneComponent} from './types';

/** Oversized numerals with points that light up in turn. */
export const NumberedList: SceneComponent = ({title = 'Key points', items = []}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const rows = items.slice(0, 4);
  const active = Math.min(rows.length - 1, Math.floor(Math.max(0, frame - 16) / 24));
  return (
    <Stage>
      <Headline text={title} size={66} />
      {rows.map((x, i) => {
        const p = pop(12 + i * 8);
        const on = i === active;
        return (
          <div key={i} style={{display: 'flex', alignItems: 'center', gap: 34, marginBottom: 26, ...rise(p, 40), opacity: Math.min(1, p) * (on ? 1 : 0.5)}}>
            <div style={{fontSize: 130, fontWeight: 900, lineHeight: 0.9, width: 130, color: on ? b.accent : 'transparent', WebkitTextStroke: `3px ${b.accent}`, transform: `scale(${on ? 1.08 : 1})`}}>{i + 1}</div>
            <div style={{fontSize: 46, fontWeight: 700, lineHeight: 1.2, flex: 1}}>{x}</div>
          </div>
        );
      })}
    </Stage>
  );
};

/** Vertical bars grow from a baseline with value labels and a source line. */
export const BarChart: SceneComponent = ({title = 'Chart', labels = [], values = [], suffix = '', prefix = '', subtitle}) => {
  const b = useBrand();
  const {frame} = useMotion();
  const n = Math.min(5, labels.length);
  const max = Math.max(1, ...values.slice(0, n));
  const top = values.indexOf(Math.max(...values.slice(0, n)));
  return (
    <Stage>
      <Headline text={title} size={60} />
      <div style={{display: 'flex', alignItems: 'flex-end', gap: 28, height: 560, borderBottom: `4px solid ${alpha(b.foreground, 0.3)}`}}>
        {labels.slice(0, n).map((l, i) => {
          const p = ramp(frame, 12 + i * 8, 48 + i * 8);
          return (
            <div key={i} style={{flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'flex-end', height: '100%'}}>
              <div style={{fontSize: 44, fontWeight: 900, marginBottom: 10, color: i === top ? b.accent : b.foreground, opacity: p}}>{prefix}{formatNumber((values[i] ?? 0) * p)}{suffix}</div>
              <div style={{width: '100%', height: ((values[i] ?? 0) / max) * 450 * p, background: i === top ? b.accent : alpha(b.foreground, 0.24), borderRadius: '16px 16px 0 0'}} />
            </div>
          );
        })}
      </div>
      <div style={{display: 'flex', gap: 28, marginTop: 16}}>
        {labels.slice(0, n).map((l, i) => <div key={i} style={{flex: 1, textAlign: 'center', fontSize: 28, color: b.muted, lineHeight: 1.2}}>{l}</div>)}
      </div>
      {subtitle && <div style={{fontSize: 24, color: b.muted, marginTop: 26, opacity: 0.8}}>Source: {subtitle}</div>}
    </Stage>
  );
};

/** Stepper: a progress rail fills and one large step card is shown at a time. */
export const StepGuide: SceneComponent = ({title = 'Step by step', items = []}) => {
  const b = useBrand();
  const {frame, durationInFrames} = useMotion();
  const steps = items.slice(0, 5);
  const per = Math.max(18, Math.floor((durationInFrames - 10) / Math.max(1, steps.length)));
  const idx = Math.min(steps.length - 1, Math.floor(frame / per));
  const local = frame - idx * per;
  const enter = ramp(local, 0, 10);
  return (
    <Stage>
      <Eyebrow>{title}</Eyebrow>
      <div style={{display: 'flex', alignItems: 'center', marginBottom: 56}}>
        {steps.map((_, i) => (
          <React.Fragment key={i}>
            <div style={{width: 70, height: 70, borderRadius: 35, background: i <= idx ? b.accent : b.panel, color: i <= idx ? onColor(b.accent) : b.muted, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 32, fontWeight: 900, transform: `scale(${i === idx ? 1 + 0.15 * (1 - enter) + 0.08 : 1})`, flexShrink: 0}}>{i + 1}</div>
            {i < steps.length - 1 && (
              <div style={{flex: 1, height: 8, background: b.panel, margin: '0 10px', borderRadius: 4, overflow: 'hidden'}}>
                <div style={{height: '100%', background: b.accent, width: `${i < idx ? 100 : i === idx ? interpolate(local, [per - 10, per], [0, 100], clamp) : 0}%`}} />
              </div>
            )}
          </React.Fragment>
        ))}
      </div>
      <Panel style={{padding: 56, minHeight: 440, display: 'flex', flexDirection: 'column', justifyContent: 'center', opacity: enter, transform: `translateX(${(1 - enter) * 120}px)`}}>
        <div style={{fontSize: 34, fontWeight: 700, color: b.accent, letterSpacing: 4, marginBottom: 18}}>STEP {idx + 1} OF {steps.length}</div>
        <div style={{fontSize: 68, fontWeight: 900, lineHeight: 1.12}}>{steps[idx]}</div>
      </Panel>
    </Stage>
  );
};

const cell = (v: string, p: number, accent: string) => {
  const s = v.trim().toLowerCase();
  if (s === 'yes') return <Check p={p} size={52} color={accent} />;
  if (s === 'no') return <Cross p={p} size={46} />;
  return <span style={{opacity: p}}>{v}</span>;
};
/** Two-column table. Rows are written "Label|left|right"; use yes or no for a check or a cross. */
export const ComparisonTable: SceneComponent = ({title = 'Compare', labels = ['Option A', 'Option B'], items = []}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const rows = items.slice(0, 5).map((r) => r.split('|'));
  const col = pop(6 + rows.length * 9 + 16);
  return (
    <Stage>
      <Headline text={title} size={60} />
      <div style={{position: 'relative'}}>
        <div style={{position: 'absolute', right: 0, top: -14, bottom: -14, width: 230, borderRadius: 26, border: `4px solid ${b.accent}`, background: alpha(b.accent, 0.1), opacity: Math.min(1, col), transform: `scaleY(${0.9 + 0.1 * col})`}} />
        <div style={{display: 'flex', fontSize: 30, fontWeight: 900, textTransform: 'uppercase', letterSpacing: 2, paddingBottom: 18, position: 'relative'}}>
          <div style={{flex: 1}} />
          <div style={{width: 230, textAlign: 'center', color: b.muted}}>{labels[0]}</div>
          <div style={{width: 230, textAlign: 'center', color: b.accent}}>{labels[1]}</div>
        </div>
        {rows.map((r, i) => {
          const p = ramp(frame, 10 + i * 9, 20 + i * 9);
          return (
            <div key={i} style={{display: 'flex', alignItems: 'center', minHeight: 104, borderTop: `2px solid ${alpha(b.foreground, 0.12)}`, fontSize: 36, position: 'relative', ...rise(p, 20)}}>
              <div style={{flex: 1, fontWeight: 700, paddingRight: 16}}>{r[0]}</div>
              <div style={{width: 230, display: 'flex', justifyContent: 'center', color: b.muted}}>{cell(r[1] ?? '', ramp(frame, 16 + i * 9, 28 + i * 9), b.muted)}</div>
              <div style={{width: 230, display: 'flex', justifyContent: 'center', fontWeight: 900}}>{cell(r[2] ?? '', ramp(frame, 20 + i * 9, 32 + i * 9), b.accent)}</div>
            </div>
          );
        })}
      </div>
    </Stage>
  );
};

/** The myth card gets stamped out, then flips over to the fact. items = [myth, fact]. */
export const MythVsFact: SceneComponent = ({items = ['Myth', 'Fact'], labels = ['Myth', 'Fact']}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const flip = ramp(frame, 52, 72);
  const back = flip > 0.5;
  const stamp = pop(26, 8);
  return (
    <Stage>
      <div style={{perspective: 1600}}>
        <div style={{transform: `rotateY(${flip * 180}deg) scale(${pop(2, 16)})`, transformStyle: 'preserve-3d'}}>
          <div style={{transform: back ? 'rotateY(180deg)' : undefined, background: back ? b.accent : b.panel, color: back ? onColor(b.accent) : b.foreground, borderRadius: 40, padding: 64, minHeight: 640, boxSizing: 'border-box', display: 'flex', flexDirection: 'column', justifyContent: 'center', position: 'relative', boxShadow: '0 40px 90px rgba(0,0,0,.45)'}}>
            <div style={{fontSize: 40, fontWeight: 900, letterSpacing: 8, textTransform: 'uppercase', marginBottom: 26, color: back ? onColor(b.accent) : '#f87171'}}>{back ? labels[1] : labels[0]}</div>
            <div style={{fontSize: 70, fontWeight: 900, lineHeight: 1.14, opacity: back ? 1 : 1 - 0.45 * Math.min(1, stamp)}}>{back ? items[1] : items[0]}</div>
            {!back && frame >= 26 && (
              <div style={{position: 'absolute', right: 50, bottom: 50, border: '10px solid #f87171', color: '#f87171', borderRadius: 20, padding: '8px 28px', fontSize: 64, fontWeight: 900, letterSpacing: 4, transform: `rotate(-12deg) scale(${3 - 2 * Math.min(1, stamp)})`, opacity: Math.min(1, stamp)}}>FALSE</div>
            )}
          </div>
        </div>
      </div>
    </Stage>
  );
};

/** Light board with marker-style strokes: the underline and the circle draw themselves. */
export const Whiteboard: SceneComponent = ({title = 'The idea', items = [], keyword}) => {
  const b = useBrand();
  const {frame} = useMotion();
  const ink = '#1f2937';
  const rows = items.slice(0, 4);
  const circleAt = 30 + rows.length * 14;
  return (
    <Stage pad={48}>
      <div style={{background: '#f8f6f0', borderRadius: 30, padding: 60, height: 984, boxSizing: 'border-box', color: ink, border: '14px solid #d6d3cb', position: 'relative', transform: `rotate(${-0.6 + ramp(frame, 0, 20) * 0.6}deg)`}}>
        <div style={{fontSize: 74, fontWeight: 900, lineHeight: 1.1, display: 'inline-block'}}>{title}</div>
        <svg width={860} height={30} viewBox="0 0 860 30" style={{display: 'block', margin: '6px 0 40px'}}>
          <path d="M6 16 C 180 2, 320 28, 500 12 S 760 8, 852 18" fill="none" stroke={b.accent} strokeWidth={10} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - ramp(frame, 8, 26)} />
        </svg>
        {rows.map((x, i) => {
          const p = ramp(frame, 26 + i * 14, 40 + i * 14);
          return (
            <div key={i} style={{display: 'flex', alignItems: 'center', gap: 24, fontSize: 48, fontWeight: 700, marginBottom: 30}}>
              <svg width={56} height={30} viewBox="0 0 56 30"><path d="M2 15 H44 M32 4 L46 15 L32 26" fill="none" stroke={ink} strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} /></svg>
              <span style={{clipPath: `inset(0 ${100 - p * 100}% 0 0)`}}>{x}</span>
            </div>
          );
        })}
        {keyword && (
          <div style={{position: 'absolute', right: 60, bottom: 70, fontSize: 60, fontWeight: 900, padding: '26px 50px', opacity: ramp(frame, circleAt, circleAt + 8)}}>
            {keyword}
            <svg viewBox="0 0 300 120" preserveAspectRatio="none" style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
              <path d="M150 8 C 40 4, 6 40, 12 66 C 20 110, 250 122, 286 70 C 304 30, 220 0, 120 12" fill="none" stroke={b.accent} strokeWidth={7} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - ramp(frame, circleAt + 6, circleAt + 28)} vectorEffect="non-scaling-stroke" />
            </svg>
          </div>
        )}
      </div>
    </Stage>
  );
};

/** Exact quote set large, revealed word by word, with attribution. */
export const Quote: SceneComponent = ({quote = '', author, subtitle}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const words = quote.split(/\s+/).filter(Boolean);
  const size = words.length > 26 ? 50 : words.length > 14 ? 62 : 78;
  const end = 14 + words.length * 3;
  return (
    <Stage>
      <div style={{fontSize: 300, fontWeight: 900, color: b.accent, lineHeight: 0.7, height: 150, transform: `scale(${pop(0, 10)})`, transformOrigin: 'left top'}}>“</div>
      <div style={{fontSize: size, fontWeight: 700, lineHeight: 1.25, letterSpacing: -0.5}}>
        {words.map((w, i) => {
          const p = ramp(frame, 12 + i * 3, 22 + i * 3);
          return <span key={i} style={{display: 'inline-block', marginRight: '0.26em', opacity: 0.1 + 0.9 * p, transform: `translateY(${(1 - p) * 14}px)`}}>{w}</span>;
        })}
      </div>
      {(author || subtitle) && (
        <div style={{display: 'flex', alignItems: 'center', gap: 22, marginTop: 44, opacity: ramp(frame, end, end + 12)}}>
          <div style={{width: 90 * ramp(frame, end, end + 14), height: 8, background: b.accent, borderRadius: 4}} />
          <div>
            <div style={{fontSize: 38, fontWeight: 900}}>{author}</div>
            {subtitle && <div style={{fontSize: 28, color: b.muted}}>{subtitle}</div>}
          </div>
        </div>
      )}
    </Stage>
  );
};

/** Boxes tick off one at a time while a progress count climbs. */
export const Checklist: SceneComponent = ({title = 'Checklist', items = []}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const rows = items.slice(0, 5);
  const at = (i: number) => 26 + i * 16;
  const done = rows.filter((_, i) => frame >= at(i) + 6).length;
  return (
    <Stage>
      <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end'}}>
        <Headline text={title} size={64} style={{marginBottom: 20}} />
        <div style={{fontSize: 44, fontWeight: 900, color: b.accent, marginBottom: 24}}>{done}/{rows.length}</div>
      </div>
      <div style={{height: 12, background: b.panel, borderRadius: 6, marginBottom: 36, overflow: 'hidden'}}>
        <div style={{height: '100%', borderRadius: 6, background: b.accent, width: `${(rows.length ? done / rows.length : 0) * 100}%`}} />
      </div>
      {rows.map((x, i) => {
        const c = ramp(frame, at(i), at(i) + 10);
        const bump = frame >= at(i) && frame < at(i) + 8 ? Math.sin(((frame - at(i)) / 8) * Math.PI) * 0.04 : 0;
        return (
          <Panel key={i} style={{display: 'flex', alignItems: 'center', gap: 26, padding: '22px 28px', marginBottom: 16, ...rise(pop(6 + i * 5), 30), transform: `scale(${1 + bump})`, borderColor: c > 0.5 ? alpha(b.accent, 0.6) : alpha(b.foreground, 0.1)}}>
            <div style={{width: 60, height: 60, borderRadius: 16, border: `4px solid ${c > 0 ? b.accent : alpha(b.foreground, 0.35)}`, background: alpha(b.accent, 0.18 * c), display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0}}>
              <Check p={c} size={42} />
            </div>
            <div style={{fontSize: 40, fontWeight: 700, lineHeight: 1.2, opacity: 1 - 0.3 * c}}>{x}</div>
          </Panel>
        );
      })}
    </Stage>
  );
};
