import React from 'react';
import {Img, interpolate, staticFile} from 'remotion';
import {alpha, onColor, useBrand} from '../brand';
import {Eyebrow, Headline, Panel, Stage, clamp, formatNumber, inOut, ramp, rise, useMotion} from '../motion';
import {SceneComponent} from './types';

const WindowBar: React.FC<{children?: React.ReactNode}> = ({children}) => {
  const b = useBrand();
  return (
    <div style={{display: 'flex', alignItems: 'center', gap: 12, padding: '18px 24px', background: alpha(b.foreground, 0.07), borderBottom: `1px solid ${alpha(b.foreground, 0.1)}`}}>
      {['#f87171', '#fbbf24', '#34d399'].map((c) => <div key={c} style={{width: 18, height: 18, borderRadius: 9, background: c}} />)}
      {children}
    </div>
  );
};
const windowStyle = (panel: string): React.CSSProperties => ({background: panel, borderRadius: 26, overflow: 'hidden', boxShadow: '0 40px 100px rgba(0,0,0,.5)'});
const Cursor: React.FC<{x: number; y: number; press: number}> = ({x, y, press}) => (
  <svg width={54} height={54} viewBox="0 0 24 24" style={{position: 'absolute', left: x, top: y, transform: `scale(${1 - 0.2 * press})`, filter: 'drop-shadow(0 4px 6px rgba(0,0,0,.5))'}}>
    <path d="M4 2l14 9-6 1.5 3.5 7-3 1.5-3.5-7L4 18z" fill="#fff" stroke="#111" strokeWidth={1.2} />
  </svg>
);

/** Browser window: the address types in, the page loads and the cursor clicks the button. */
export const BrowserMockup: SceneComponent = ({title = 'Your website', url = 'example.com', subtitle = 'Get a free quote', items = []}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const typed = url.slice(0, Math.round(ramp(frame, 8, 34) * url.length));
  const load = (i: number) => ramp(frame, 36 + i * 6, 50 + i * 6);
  const move = inOut(frame, 62, 86);
  const press = frame >= 88 && frame < 94 ? 1 : 0;
  return (
    <Stage>
      <div style={{...windowStyle(b.panel), ...rise(pop(0), 60)}}>
        <WindowBar>
          <div style={{flex: 1, marginLeft: 14, background: alpha(b.background, 0.7), borderRadius: 14, padding: '10px 22px', fontSize: 28, fontFamily: b.mono, color: b.muted}}>
            {typed}<span style={{opacity: frame % 20 < 10 && frame < 40 ? 1 : 0}}>|</span>
          </div>
        </WindowBar>
        <div style={{padding: 44, height: 700, position: 'relative', boxSizing: 'border-box'}}>
          <div style={{fontSize: 66, fontWeight: 900, lineHeight: 1.08, ...rise(load(0))}}>{title}</div>
          {(items.length ? items : ['', '']).slice(0, 3).map((x, i) => (
            <div key={i} style={{marginTop: 22, opacity: load(i + 1)}}>
              {x ? <div style={{fontSize: 32, color: b.muted}}>{x}</div> : <div style={{height: 22, borderRadius: 11, background: alpha(b.foreground, 0.12), width: `${80 - i * 18}%`}} />}
            </div>
          ))}
          <div style={{display: 'inline-block', marginTop: 44, padding: '22px 44px', borderRadius: 18, background: b.accent, color: onColor(b.accent), fontSize: 38, fontWeight: 900, opacity: load(4), transform: `scale(${1 - 0.06 * press})`, boxShadow: press ? `0 0 0 14px ${alpha(b.accent, 0.3)}` : undefined}}>{subtitle}</div>
          <Cursor x={760 - move * 560} y={600 - move * 190} press={press} />
        </div>
      </div>
    </Stage>
  );
};

/** Pipeline board: stage totals count up and one deal moves across to the last stage. */
export const CrmDashboard: SceneComponent = ({title = 'Pipeline', labels = ['New', 'Quoted', 'Booked'], values = [], items = ['New lead'], prefix = ''}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const cols = labels.slice(0, 3);
  const travel = inOut(frame, 54, 92);
  const colW = 300, gap = 18;
  return (
    <Stage>
      <Headline text={title} size={64} />
      <div style={{display: 'flex', gap, position: 'relative'}}>
        {cols.map((c, i) => (
          <Panel key={i} style={{width: colW, height: 620, padding: 22, ...rise(pop(8 + i * 8), 50)}}>
            <div style={{fontSize: 26, fontWeight: 700, color: b.muted, textTransform: 'uppercase', letterSpacing: 2}}>{c}</div>
            <div style={{fontSize: 56, fontWeight: 900, margin: '6px 0 20px', color: i === cols.length - 1 ? b.accent : b.foreground}}>{prefix}{formatNumber((values[i] ?? 0) * ramp(frame, 14 + i * 8, 46 + i * 8))}</div>
            {[0, 1].slice(0, 2 - (i % 2)).map((j) => (
              <div key={j} style={{height: 86, borderRadius: 16, background: alpha(b.foreground, 0.07), marginBottom: 14, opacity: ramp(frame, 24 + i * 6 + j * 6, 36 + i * 6 + j * 6)}} />
            ))}
          </Panel>
        ))}
        <div style={{position: 'absolute', left: 22 + travel * (colW + gap) * (cols.length - 1), top: 390 - Math.sin(travel * Math.PI) * 60, width: colW - 44, padding: 20, boxSizing: 'border-box', borderRadius: 16, background: b.accent, color: onColor(b.accent), fontSize: 28, fontWeight: 700, transform: `rotate(${Math.sin(travel * Math.PI) * 5}deg) scale(${pop(40)})`, boxShadow: '0 20px 40px rgba(0,0,0,.4)'}}>
          {items[0]}
        </div>
      </div>
    </Stage>
  );
};

/** Chat thread: the question appears, dots pulse and the answer streams in. */
export const AiChat: SceneComponent = ({title = 'Assistant', items = ['Question', 'Answer']}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const answer = items[1] ?? '';
  const shown = Math.round(ramp(frame, 54, 54 + Math.max(20, answer.length * 0.55)) * answer.length);
  const bubble: React.CSSProperties = {maxWidth: 760, padding: '26px 34px', borderRadius: 34, fontSize: 40, lineHeight: 1.3};
  return (
    <Stage>
      <Eyebrow>{title}</Eyebrow>
      <div style={{display: 'flex', flexDirection: 'column', gap: 26}}>
        <div style={{...bubble, alignSelf: 'flex-end', background: b.accent, color: onColor(b.accent), fontWeight: 700, borderBottomRightRadius: 8, transformOrigin: 'bottom right', transform: `scale(${pop(6)})`}}>{items[0]}</div>
        {frame >= 28 && (
          <div style={{...bubble, alignSelf: 'flex-start', background: b.panel, borderBottomLeftRadius: 8, transformOrigin: 'bottom left', transform: `scale(${pop(28)})`, minHeight: 52}}>
            {frame < 54 ? (
              <div style={{display: 'flex', gap: 12, padding: '14px 6px'}}>
                {[0, 1, 2].map((i) => <div key={i} style={{width: 20, height: 20, borderRadius: 10, background: b.muted, transform: `translateY(${Math.sin((frame - i * 4) / 3) * 7}px)`}} />)}
              </div>
            ) : (
              <span>{answer.slice(0, shown)}<span style={{color: b.accent, opacity: shown < answer.length ? 1 : 0}}>▍</span></span>
            )}
          </div>
        )}
        {items.slice(2, 4).map((x, i) => {
          const at = 60 + Math.max(20, answer.length * 0.55) + i * 10;
          return <div key={i} style={{alignSelf: 'flex-start', padding: '14px 28px', borderRadius: 40, border: `2px solid ${b.accent}`, color: b.accent, fontSize: 30, fontWeight: 700, ...rise(ramp(frame, at, at + 10), 20)}}>{x}</div>;
        })}
      </div>
    </Stage>
  );
};

/** Connected steps: each node lights up as a pulse travels down the line. */
export const WorkflowDiagram: SceneComponent = ({title = 'How it works', items = []}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const nodes = items.slice(0, 4);
  const span = 26;
  const head = interpolate(frame, [16, 16 + span * Math.max(1, nodes.length - 1)], [0, nodes.length - 1], clamp);
  const rowH = 176;
  return (
    <Stage>
      <Headline text={title} size={64} />
      <div style={{position: 'relative', height: nodes.length * rowH}}>
        <div style={{position: 'absolute', left: 52, top: 60, width: 6, height: (nodes.length - 1) * rowH, background: alpha(b.foreground, 0.14), borderRadius: 3}} />
        <div style={{position: 'absolute', left: 52, top: 60, width: 6, height: head * rowH, background: b.accent, borderRadius: 3}} />
        <div style={{position: 'absolute', left: 40, top: 48 + head * rowH, width: 30, height: 30, borderRadius: 15, background: b.accent, boxShadow: `0 0 0 ${10 + Math.sin(frame / 4) * 5}px ${alpha(b.accent, 0.25)}`}} />
        {nodes.map((x, i) => {
          const on = head >= i - 0.05;
          const p = pop(8 + i * 6);
          return (
            <div key={i} style={{position: 'absolute', left: 0, top: i * rowH, display: 'flex', alignItems: 'center', gap: 30, ...rise(p, 30)}}>
              <div style={{width: 110, height: 110, borderRadius: 30, background: on ? b.accent : b.panel, color: on ? onColor(b.accent) : b.muted, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 48, fontWeight: 900, transform: `scale(${on ? 1 + 0.08 * Math.max(0, 1 - Math.abs(head - i) * 3) : 1})`, zIndex: 1}}>{i + 1}</div>
              <div style={{fontSize: 46, fontWeight: 700, width: 780, color: on ? b.foreground : b.muted}}>{x}</div>
            </div>
          );
        })}
      </div>
    </Stage>
  );
};

/** Tilted device frame with a page that scrolls. Uses an approved screenshot when one is supplied. */
export const WebsiteShowcase: SceneComponent = ({title = 'The new site', url = 'example.com', image, items = []}) => {
  const b = useBrand();
  const {frame, pop, durationInFrames} = useMotion();
  const scroll = inOut(frame, 24, Math.max(60, durationInFrames - 16));
  const p = pop(4, 18);
  return (
    <Stage>
      <Eyebrow>{title}</Eyebrow>
      <div style={{perspective: 1800}}>
        <div style={{...windowStyle(b.panel), transform: `rotateY(${(1 - p) * -24 - 6}deg) rotateX(${4}deg) scale(${0.9 + 0.1 * p})`, opacity: Math.min(1, p)}}>
          <WindowBar><div style={{marginLeft: 14, fontSize: 26, fontFamily: b.mono, color: b.muted}}>{url}</div></WindowBar>
          <div style={{height: 760, overflow: 'hidden', position: 'relative'}}>
            {image ? (
              <Img src={staticFile(image)} style={{width: '100%', display: 'block', transform: `translateY(${-scroll * 55}%)`}} />
            ) : (
              <div style={{transform: `translateY(${-scroll * 900}px)`, padding: 40}}>
                {[0, 1, 2, 3, 4].map((i) => (
                  <div key={i} style={{marginBottom: 44}}>
                    <div style={{fontSize: 48, fontWeight: 900, marginBottom: 16}}>{items[i] ?? ''}</div>
                    {!items[i] && <div style={{height: 40, width: '60%', borderRadius: 12, background: alpha(b.foreground, 0.16), marginBottom: 16}} />}
                    <div style={{height: 200, borderRadius: 22, background: i % 2 ? alpha(b.accent, 0.22) : alpha(b.foreground, 0.08)}} />
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </Stage>
  );
};

/** One line typed out at full size with a blinking caret, then the key phrase is highlighted. */
export const TypingAnimation: SceneComponent = ({title = 'Type your message here', keyword, subtitle}) => {
  const b = useBrand();
  const {frame} = useMotion();
  const end = 10 + title.length * 1.6;
  const n = Math.round(ramp(frame, 10, end) * title.length);
  const text = title.slice(0, n);
  const k = keyword && title.includes(keyword) ? title.indexOf(keyword) : -1;
  const hl = ramp(frame, end + 8, end + 22);
  const parts = k >= 0 ? [text.slice(0, k), text.slice(k, k + keyword!.length), text.slice(k + keyword!.length)] : [text, '', ''];
  return (
    <Stage>
      <div style={{fontSize: 96, fontWeight: 900, lineHeight: 1.12, letterSpacing: -2}}>
        {parts[0]}
        <span style={{backgroundImage: `linear-gradient(${b.accent},${b.accent})`, backgroundRepeat: 'no-repeat', backgroundSize: `${hl * 100}% 100%`, color: hl > 0.5 ? onColor(b.accent) : b.foreground, padding: '0 6px', margin: '0 -6px', borderRadius: 10}}>{parts[1]}</span>
        {parts[2]}
        <span style={{display: 'inline-block', width: 10, height: 92, marginLeft: 8, verticalAlign: 'text-bottom', background: b.accent, opacity: n < title.length || frame % 30 < 15 ? 1 : 0}} />
      </div>
      {subtitle && <div style={{fontSize: 40, color: b.muted, marginTop: 36, ...rise(ramp(frame, end + 24, end + 38))}}>{subtitle}</div>}
    </Stage>
  );
};

/** Editor window where lines reveal one by one and the key line is highlighted. */
export const CodeReveal: SceneComponent = ({title = 'example.js', code = '', metric}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const lines = code.split('\n').slice(0, 11);
  const key = metric !== undefined ? Math.round(metric) - 1 : -1;
  const done = 10 + lines.length * 7;
  const tint = (line: string) => (/^\s*(\/\/|#)/.test(line) ? b.muted : b.foreground);
  return (
    <Stage>
      <div style={{...windowStyle(b.panel), ...rise(pop(0), 60)}}>
        <WindowBar><div style={{marginLeft: 14, fontSize: 26, fontFamily: b.mono, color: b.muted}}>{title}</div></WindowBar>
        <div style={{padding: '34px 0', fontFamily: b.mono, fontSize: 32, lineHeight: 1.75, minHeight: 620}}>
          {lines.map((line, i) => {
            const chars = Math.round(ramp(frame, 10 + i * 7, 22 + i * 7) * line.length);
            const on = i === key ? ramp(frame, done + 6, done + 18) : 0;
            return (
              <div key={i} style={{display: 'flex', background: alpha(b.accent, 0.2 * on), borderLeft: `6px solid ${alpha(b.accent, on)}`, paddingLeft: 22}}>
                <span style={{width: 56, color: alpha(b.foreground, 0.3), flexShrink: 0}}>{i + 1}</span>
                <span style={{whiteSpace: 'pre', color: tint(line)}}>{line.slice(0, chars)}</span>
              </div>
            );
          })}
        </div>
      </div>
    </Stage>
  );
};

/** Notifications drop in and stack, with a bell that rings on each arrival. */
export const Notification: SceneComponent = ({title = 'New activity', items = [], labels = []}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const rows = items.slice(0, 4);
  const latest = Math.max(0, ...rows.map((_, i) => (frame >= 12 + i * 20 ? frame - (12 + i * 20) : -1)).filter((v) => v >= 0).slice(-1));
  const ring = latest < 14 ? Math.sin(latest * 1.4) * (14 - latest) * 1.6 : 0;
  return (
    <Stage>
      <div style={{display: 'flex', alignItems: 'center', gap: 24, marginBottom: 40}}>
        <svg width={84} height={84} viewBox="0 0 24 24" style={{transform: `rotate(${ring}deg)`, transformOrigin: '50% 10%'}}>
          <path d="M12 2a6 6 0 0 0-6 6v4l-2 4h16l-2-4V8a6 6 0 0 0-6-6zm-2.5 17a2.5 2.5 0 0 0 5 0z" fill={b.accent} />
        </svg>
        <div style={{fontSize: 60, fontWeight: 900}}>{title}</div>
      </div>
      {rows.map((x, i) => {
        const p = pop(12 + i * 20, 11);
        return (
          <Panel key={i} style={{display: 'flex', alignItems: 'center', gap: 24, marginBottom: 20, padding: 28, opacity: Math.min(1, p), transform: `translateY(${(1 - p) * -90}px) scale(${0.92 + 0.08 * p})`, boxShadow: '0 20px 50px rgba(0,0,0,.35)'}}>
            <div style={{width: 74, height: 74, borderRadius: 20, background: alpha(b.accent, 0.2), display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0}}>
              <div style={{width: 26, height: 26, borderRadius: 13, background: b.accent}} />
            </div>
            <div style={{flex: 1}}>
              <div style={{fontSize: 38, fontWeight: 700, lineHeight: 1.2}}>{x}</div>
              {labels[i] && <div style={{fontSize: 28, color: b.muted, marginTop: 6}}>{labels[i]}</div>}
            </div>
          </Panel>
        );
      })}
    </Stage>
  );
};
