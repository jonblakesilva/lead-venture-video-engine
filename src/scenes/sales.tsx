import React from 'react';
import {interpolate} from 'remotion';
import {alpha, onColor, useBrand} from '../brand';
import {Eyebrow, Headline, Panel, Stage, clamp, formatNumber, ramp, rise, useMotion} from '../motion';
import {SceneComponent} from './types';

/** Big number that counts up, with a line that draws underneath. */
export const RevenueCounter: SceneComponent = ({title = 'Revenue', subtitle, metric = 0, prefix = '', suffix = '', values = []}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const p = ramp(frame, 8, 70);
  // Only draw a trend when real values are supplied. Never imply growth that was not in the data.
  const pts = values.length > 1 ? values : [0, 0];
  const trend = values.length > 1;
  const max = Math.max(...pts), min = Math.min(...pts);
  const path = pts.map((v, i) => `${i ? 'L' : 'M'}${(i / (pts.length - 1)) * 900},${200 - ((v - min) / Math.max(1e-6, max - min)) * 180}`).join(' ');
  return (
    <Stage>
      <Eyebrow>{title}</Eyebrow>
      <div style={{fontSize: 210, fontWeight: 900, letterSpacing: -6, lineHeight: 1, color: b.accent, transform: `scale(${0.9 + 0.1 * pop(4)})`, transformOrigin: 'left center'}}>
        {prefix}{formatNumber(metric * p, Number.isInteger(metric) ? 0 : 1)}{suffix}
      </div>
      {trend ? (
      <svg width={936} height={240} viewBox="-18 -10 936 230" style={{marginTop: 36}}>
        <path d={path} fill="none" stroke={alpha(b.foreground, 0.14)} strokeWidth={6} />
        <path d={path} fill="none" stroke={b.accent} strokeWidth={8} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} />
      </svg>
      ) : (
        <div style={{width: 936 * p, height: 10, borderRadius: 5, background: b.accent, marginTop: 40}} />
      )}
      {subtitle && <div style={{fontSize: 40, color: b.muted, marginTop: 20, ...rise(ramp(frame, 50, 70))}}>{subtitle}</div>}
    </Stage>
  );
};

/** Funnel tiers that drop in and narrow toward the bottom. */
export const LeadFunnel: SceneComponent = ({title = 'Lead funnel', items = [], values = []}) => {
  const b = useBrand();
  const {pop} = useMotion();
  const rows = items.slice(0, 4);
  return (
    <Stage>
      <Headline text={title} size={68} />
      <div style={{display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 14}}>
        {rows.map((label, i) => {
          const p = pop(14 + i * 12);
          const top = 936 - i * 150, bottom = 936 - (i + 1) * 150;
          return (
            <div key={i} style={{width: top, height: 150, ...rise(p, -60), position: 'relative'}}>
              <svg width={top} height={150} style={{position: 'absolute', inset: 0}}>
                <polygon points={`0,0 ${top},0 ${top - (top - bottom) / 2},150 ${(top - bottom) / 2},150`} fill={i === rows.length - 1 ? b.accent : alpha(b.accent, 0.16 + i * 0.12)} />
              </svg>
              <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 20, fontSize: 40, fontWeight: 700, color: i === rows.length - 1 ? onColor(b.accent) : b.foreground}}>
                <span>{label}</span>
                {values[i] !== undefined && <span style={{fontWeight: 900}}>{formatNumber(values[i] * Math.min(1, p))}</span>}
              </div>
            </div>
          );
        })}
      </div>
    </Stage>
  );
};

/** Cost and return rows that resolve into a return-on-investment figure. */
export const RoiCalculator: SceneComponent = ({title = 'Return on investment', labels = ['Invested', 'Returned'], values = [0, 0], prefix = '$', subtitle}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const [cost = 0, ret = 0] = values;
  const roi = cost > 0 ? ((ret - cost) / cost) * 100 : 0;
  return (
    <Stage>
      <Eyebrow>{title}</Eyebrow>
      {[cost, ret].map((v, i) => (
        <Panel key={i} style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20, fontSize: 48, ...rise(pop(6 + i * 14))}}>
          <span style={{color: b.muted}}>{labels[i]}</span>
          <span style={{fontWeight: 900}}>{prefix}{formatNumber(v * ramp(frame, 10 + i * 14, 44 + i * 14))}</span>
        </Panel>
      ))}
      <div style={{height: 6, background: b.accent, borderRadius: 3, margin: '12px 0 28px', width: `${ramp(frame, 46, 62) * 100}%`}} />
      <div style={{display: 'flex', alignItems: 'baseline', gap: 24, transform: `scale(${0.8 + 0.2 * pop(60)})`, transformOrigin: 'left center', opacity: ramp(frame, 60, 68)}}>
        <span style={{fontSize: 170, fontWeight: 900, color: b.accent, letterSpacing: -5, lineHeight: 1}}>{formatNumber(roi * ramp(frame, 60, 96))}%</span>
        <span style={{fontSize: 48, fontWeight: 700}}>ROI</span>
      </div>
      {subtitle && <div style={{fontSize: 32, color: b.muted, marginTop: 18}}>{subtitle}</div>}
    </Stage>
  );
};

/** Two bars compared side by side with the change called out. */
export const BeforeAfter: SceneComponent = ({title = 'Before and after', labels = ['Before', 'After'], values = [0, 0], suffix = '', subtitle}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const max = Math.max(1, ...values);
  const change = values[0] > 0 ? ((values[1] - values[0]) / values[0]) * 100 : 0;
  return (
    <Stage>
      <Headline text={title} size={64} />
      <div style={{display: 'flex', gap: 40, alignItems: 'flex-end', height: 560}}>
        {[0, 1].map((i) => {
          const p = ramp(frame, 14 + i * 22, 50 + i * 22);
          return (
            <div key={i} style={{flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'flex-end', height: '100%'}}>
              <div style={{fontSize: 76, fontWeight: 900, color: i ? b.accent : b.foreground, marginBottom: 14}}>{formatNumber((values[i] ?? 0) * p)}{suffix}</div>
              <div style={{width: '100%', height: Math.max(8, ((values[i] ?? 0) / max) * 400 * p), background: i ? b.accent : alpha(b.foreground, 0.22), borderRadius: '22px 22px 0 0'}} />
              <div style={{fontSize: 36, fontWeight: 700, color: b.muted, marginTop: 18, letterSpacing: 3, textTransform: 'uppercase'}}>{labels[i]}</div>
            </div>
          );
        })}
      </div>
      <div style={{alignSelf: 'flex-start', marginTop: 28, padding: '14px 30px', borderRadius: 60, background: b.accent, color: onColor(b.accent), fontSize: 40, fontWeight: 900, transform: `scale(${pop(74)})`}}>
        {change >= 0 ? '+' : ''}{formatNumber(change)}% {subtitle ?? 'change'}
      </div>
    </Stage>
  );
};

/** Plan cards slide in and the recommended plan lifts and glows. */
export const PricingComparison: SceneComponent = ({title = 'Compare plans', labels = [], values = [], items = [], prefix = '$', suffix = '/mo'}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const plans = labels.slice(0, 3);
  const best = plans.length - 1;
  const lift = pop(20 + plans.length * 10);
  return (
    <Stage>
      <Headline text={title} size={64} />
      <div style={{display: 'flex', gap: 24, alignItems: 'stretch'}}>
        {plans.map((name, i) => {
          const on = i === best;
          return (
            <div key={i} style={{flex: 1, ...rise(pop(10 + i * 10), 80)}}>
              <Panel style={{height: 600, transform: on ? `translateY(${-24 * lift}px) scale(${1 + 0.04 * lift})` : undefined, border: `3px solid ${on ? alpha(b.accent, lift) : alpha(b.foreground, 0.1)}`, boxShadow: on ? `0 30px 80px ${alpha(b.accent, 0.28 * lift)}` : undefined, padding: 28}}>
                <div style={{fontSize: 32, fontWeight: 700, color: on ? b.accent : b.muted, textTransform: 'uppercase', letterSpacing: 2}}>{name}</div>
                <div style={{fontSize: 76, fontWeight: 900, margin: '18px 0 26px', letterSpacing: -2}}>{prefix}{formatNumber(values[i] ?? 0)}<span style={{fontSize: 28, color: b.muted, fontWeight: 500}}>{suffix}</span></div>
                {items.slice(0, 2 + i * 2).slice(0, 6).map((x, j) => (
                  <div key={j} style={{fontSize: 26, lineHeight: 1.25, marginBottom: 14, opacity: ramp(frame, 30 + i * 8 + j * 5, 40 + i * 8 + j * 5), display: 'flex', gap: 10}}>
                    <span style={{color: b.accent}}>✓</span><span>{x}</span>
                  </div>
                ))}
              </Panel>
            </div>
          );
        })}
      </div>
    </Stage>
  );
};

/** Client name, three result tiles and a supporting line. */
export const CaseStudy: SceneComponent = ({title = 'Case study', subtitle, labels = [], values = [], suffix = '', quote}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  return (
    <Stage>
      <Eyebrow>Case study</Eyebrow>
      <Headline text={title} size={72} />
      {subtitle && <div style={{fontSize: 36, color: b.muted, marginTop: -12, marginBottom: 36, ...rise(ramp(frame, 12, 26))}}>{subtitle}</div>}
      <div style={{display: 'flex', gap: 22}}>
        {labels.slice(0, 3).map((l, i) => (
          <Panel key={i} style={{flex: 1, padding: 28, borderTop: `8px solid ${b.accent}`, ...rise(pop(22 + i * 10), 70)}}>
            <div style={{fontSize: 80, fontWeight: 900, color: b.accent, letterSpacing: -2}}>{formatNumber((values[i] ?? 0) * ramp(frame, 26 + i * 10, 64 + i * 10))}{suffix}</div>
            <div style={{fontSize: 28, color: b.foreground, marginTop: 8, lineHeight: 1.25}}>{l}</div>
          </Panel>
        ))}
      </div>
      {quote && <div style={{fontSize: 38, fontStyle: 'italic', lineHeight: 1.35, marginTop: 40, paddingLeft: 26, borderLeft: `6px solid ${b.accent}`, ...rise(ramp(frame, 66, 84))}}>{quote}</div>}
    </Stage>
  );
};

/** Review card pops up and the stars fill one at a time. */
export const ReviewPopup: SceneComponent = ({title = 'Customer review', quote = '', author = '', metric = 5}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const p = pop(6, 10);
  const stars = Math.max(0, Math.min(5, Math.round(metric)));
  return (
    <Stage>
      <Eyebrow>{title}</Eyebrow>
      <Panel style={{padding: 52, transform: `scale(${0.7 + 0.3 * p}) rotate(${(1 - p) * -4}deg)`, opacity: Math.min(1, p), boxShadow: `0 40px 100px ${alpha('#000000', 0.45)}`}}>
        <div style={{display: 'flex', gap: 10, marginBottom: 30}}>
          {[0, 1, 2, 3, 4].map((i) => {
            const s = pop(18 + i * 6, 9);
            return (
              <svg key={i} width={76} height={76} viewBox="0 0 24 24" style={{transform: `scale(${i < stars ? s : 1})`}}>
                <path d="M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z" fill={i < stars && s > 0.05 ? b.accent : alpha(b.foreground, 0.16)} />
              </svg>
            );
          })}
        </div>
        <div style={{fontSize: 50, lineHeight: 1.3, fontWeight: 500}}>
          {quote.split(' ').map((w, i) => (
            <span key={i} style={{opacity: interpolate(frame, [44 + i * 2, 50 + i * 2], [0.12, 1], clamp)}}>{w} </span>
          ))}
        </div>
        <div style={{display: 'flex', alignItems: 'center', gap: 18, marginTop: 36, opacity: ramp(frame, 70, 84)}}>
          <div style={{width: 64, height: 64, borderRadius: 32, background: b.accent, color: onColor(b.accent), display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 30, fontWeight: 900}}>{(author || '?').slice(0, 1).toUpperCase()}</div>
          <div style={{fontSize: 34, fontWeight: 700}}>{author}</div>
        </div>
      </Panel>
    </Stage>
  );
};

/** Value stack builds, the total is struck through and the offer price lands. */
export const OfferReveal: SceneComponent = ({title = 'What you get', items = [], values = [], metric = 0, prefix = '$', suffix = '', subtitle}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const rows = items.slice(0, 4);
  const total = rows.reduce((s, _, i) => s + (values[i] ?? 0), 0);
  const at = 16 + rows.length * 10;
  return (
    <Stage>
      <Headline text={title} size={64} />
      {rows.map((x, i) => (
        <div key={i} style={{display: 'flex', justifyContent: 'space-between', fontSize: 40, padding: '18px 0', borderBottom: `2px solid ${alpha(b.foreground, 0.12)}`, ...rise(pop(10 + i * 10), 30)}}>
          <span>{x}</span>
          {values[i] !== undefined && <span style={{color: b.muted, fontWeight: 700}}>{prefix}{formatNumber(values[i])}</span>}
        </div>
      ))}
      <div style={{display: 'flex', alignItems: 'center', gap: 30, marginTop: 40}}>
        {total > 0 && (
          <div style={{position: 'relative', fontSize: 64, fontWeight: 700, color: b.muted, opacity: ramp(frame, at, at + 10)}}>
            {prefix}{formatNumber(total)}
            <div style={{position: 'absolute', left: -6, top: '52%', height: 7, background: '#f87171', borderRadius: 4, width: `${ramp(frame, at + 14, at + 26) * 106}%`, transform: 'rotate(-6deg)'}} />
          </div>
        )}
        <div style={{padding: '18px 44px', borderRadius: 28, background: b.accent, color: onColor(b.accent), fontSize: 110, fontWeight: 900, letterSpacing: -3, transform: `scale(${pop(at + 28, 9)})`}}>
          {prefix}{formatNumber(metric)}{suffix}
        </div>
      </div>
      {subtitle && <div style={{fontSize: 32, color: b.muted, marginTop: 26, opacity: ramp(frame, at + 40, at + 52)}}>{subtitle}</div>}
    </Stage>
  );
};
