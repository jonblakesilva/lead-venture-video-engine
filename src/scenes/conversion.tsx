import React from 'react';
import {Img, staticFile} from 'remotion';
import QRCode from 'qrcode';
import {alpha, mix, onColor, useBrand} from '../brand';
import {Logo} from '../Logo';
import {Eyebrow, Headline, Panel, Stage, formatNumber, inOut, ramp, rise, useMotion} from '../motion';
import {SceneComponent} from './types';

/** Comment prompt: the keyword types into a comment field and the send button pulses. */
export const CommentKeyword: SceneComponent = ({title = 'Want the guide?', keyword = 'GUIDE', subtitle = 'Comment the word below'}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const n = Math.round(ramp(frame, 36, 36 + keyword.length * 4) * keyword.length);
  const sent = frame >= 44 + keyword.length * 4;
  return (
    <Stage center>
      <Headline text={title} size={84} />
      <div style={{fontSize: 40, color: b.muted, marginBottom: 40, ...rise(ramp(frame, 14, 28))}}>{subtitle}</div>
      <div style={{fontSize: 150, fontWeight: 900, color: onColor(b.accent), background: b.accent, padding: '10px 56px', borderRadius: 34, letterSpacing: 4, transform: `scale(${pop(20, 8)}) rotate(${-3 + Math.sin(frame / 12) * 1.5}deg)`, boxShadow: `0 30px 80px ${alpha(b.accent, 0.4)}`}}>{keyword}</div>
      <Panel style={{display: 'flex', alignItems: 'center', gap: 20, width: 860, marginTop: 64, padding: '20px 26px', borderRadius: 60, ...rise(ramp(frame, 28, 40))}}>
        <div style={{width: 64, height: 64, borderRadius: 32, background: alpha(b.foreground, 0.2)}} />
        <div style={{flex: 1, textAlign: 'left', fontSize: 40, fontWeight: 700}}>{keyword.slice(0, n)}<span style={{color: b.accent, opacity: !sent && frame % 16 < 8 ? 1 : 0}}>|</span></div>
        <div style={{padding: '12px 30px', borderRadius: 40, background: sent ? b.accent : alpha(b.foreground, 0.14), color: sent ? onColor(b.accent) : b.muted, fontSize: 30, fontWeight: 900, transform: `scale(${sent ? 1 + 0.12 * Math.max(0, 1 - (frame - 44 - keyword.length * 4) / 8) : 1})`}}>{sent ? 'Sent' : 'Post'}</div>
      </Panel>
    </Stage>
  );
};

/** Profile ring spins up and the follow button is pressed. */
export const FollowPrompt: SceneComponent = ({title = '@yourhandle', subtitle = 'Follow for more', image}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const pressed = frame >= 56;
  const press = pressed ? Math.max(0, 1 - (frame - 56) / 8) : 0;
  return (
    <Stage center>
      <div style={{position: 'relative', width: 340, height: 340, transform: `scale(${pop(2, 11)})`}}>
        <div style={{position: 'absolute', inset: 0, borderRadius: '50%', background: `conic-gradient(from ${frame * 5}deg, ${b.accent}, ${alpha(b.accent, 0.1)}, ${b.accent})`}} />
        <div style={{position: 'absolute', inset: 14, borderRadius: '50%', background: b.panel, overflow: 'hidden', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 150, fontWeight: 900, color: b.accent}}>
          {image ? <Img src={staticFile(image)} style={{width: '100%', height: '100%', objectFit: 'cover'}} /> : title.replace('@', '').slice(0, 1).toUpperCase()}
        </div>
      </div>
      <div style={{fontSize: 68, fontWeight: 900, marginTop: 40, ...rise(pop(14))}}>{title}</div>
      <div style={{fontSize: 40, color: b.muted, marginTop: 10, ...rise(pop(20))}}>{subtitle}</div>
      <div style={{marginTop: 50, padding: '26px 90px', borderRadius: 70, fontSize: 50, fontWeight: 900, background: pressed ? 'transparent' : b.accent, color: pressed ? b.accent : onColor(b.accent), border: `5px solid ${b.accent}`, transform: `scale(${pop(30, 10) * (1 - 0.08 * press)})`, boxShadow: `0 0 0 ${press * 26}px ${alpha(b.accent, 0.25 * press)}`}}>
        {pressed ? 'Following ✓' : 'Follow'}
      </div>
    </Stage>
  );
};

/** A document slides up out of a tray with a light sweep across it. */
export const ResourceReveal: SceneComponent = ({title = 'Free checklist', subtitle = 'Free download', items = [], image}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const up = inOut(frame, 10, 46);
  const shine = ramp(frame, 50, 76);
  return (
    <Stage center>
      <Eyebrow>{subtitle}</Eyebrow>
      <div style={{position: 'relative', width: 520, height: 640, marginTop: 10}}>
        <div style={{position: 'absolute', left: 30, top: 90 + (1 - up) * 430, width: 460, height: 560, borderRadius: 20, background: '#ffffff', color: '#111827', padding: 40, boxSizing: 'border-box', textAlign: 'left', overflow: 'hidden', transform: `rotate(${-4 + up * 4}deg)`, boxShadow: '0 30px 70px rgba(0,0,0,.5)', clipPath: `inset(0 0 ${(1 - up) * 62}% 0)`}}>
          {image ? <Img src={staticFile(image)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover'}} /> : (
            <>
              <div style={{height: 14, width: 120, background: b.accent, borderRadius: 7, marginBottom: 22}} />
              <div style={{fontSize: 46, fontWeight: 900, lineHeight: 1.1, marginBottom: 26}}>{title}</div>
              {[0, 1, 2, 3, 4].map((i) => (
                <div key={i} style={{display: 'flex', alignItems: 'center', gap: 14, marginBottom: 18, fontSize: 22, color: '#374151'}}>
                  <div style={{width: 26, height: 26, borderRadius: 7, border: `3px solid ${b.accent}`, flexShrink: 0}} />
                  {items[i] ? <span>{items[i]}</span> : <div style={{height: 14, borderRadius: 7, background: '#e5e7eb', width: `${90 - i * 9}%`}} />}
                </div>
              ))}
            </>
          )}
          <div style={{position: 'absolute', top: -40, bottom: -40, width: 120, left: `${-30 + shine * 150}%`, background: 'linear-gradient(90deg, transparent, rgba(255,255,255,.75), transparent)', transform: 'rotate(14deg)'}} />
        </div>
        <div style={{position: 'absolute', left: 0, right: 0, bottom: 0, height: 150, borderRadius: '14px 14px 30px 30px', background: b.panel, borderTop: `8px solid ${b.accent}`}} />
      </div>
      <div style={{fontSize: 58, fontWeight: 900, marginTop: 36, ...rise(pop(50))}}>{title}</div>
    </Stage>
  );
};

/** A book turns in 3D to face the viewer. Supply an approved cover image or it draws a text cover. */
export const BookShowcase: SceneComponent = ({title = 'Book title', author = '', subtitle, image}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const turn = inOut(frame, 0, 50);
  const angle = -58 + turn * 38 + Math.sin(frame / 26) * 4;
  const W = 440, H = 640, D = 70;
  return (
    <Stage>
      <div style={{display: 'flex', alignItems: 'center', gap: 50}}>
        <div style={{perspective: 1700, width: 500, height: 700, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
          <div style={{width: W, height: H, position: 'relative', transformStyle: 'preserve-3d', transform: `rotateY(${angle}deg) scale(${0.8 + 0.2 * pop(0, 16)})`}}>
            <div style={{position: 'absolute', inset: 0, transform: `translateZ(${D / 2}px)`, background: `linear-gradient(135deg, ${b.accent}, ${alpha(b.accent, 0.7)})`, color: onColor(b.accent), borderRadius: '4px 14px 14px 4px', padding: 40, boxSizing: 'border-box', display: 'flex', flexDirection: 'column', justifyContent: 'space-between', overflow: 'hidden', boxShadow: 'inset 12px 0 20px rgba(0,0,0,.18)'}}>
              {image ? <Img src={staticFile(image)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover'}} /> : (
                <>
                  <div style={{fontSize: 58, fontWeight: 900, lineHeight: 1.05}}>{title}</div>
                  <div style={{fontSize: 28, fontWeight: 700}}>{author}</div>
                </>
              )}
            </div>
            <div style={{position: 'absolute', left: -D / 2, top: 0, width: D, height: H, transform: 'rotateY(-90deg)', background: mix(b.accent, '#000000', 0.35)}} />
            <div style={{position: 'absolute', right: -D / 2, top: 6, width: D, height: H - 12, transform: 'rotateY(90deg)', background: 'repeating-linear-gradient(90deg,#f3f4f6 0 3px,#d1d5db 3px 4px)'}} />
            <div style={{position: 'absolute', inset: 0, transform: `translateZ(${-D / 2}px)`, background: mix(b.accent, '#000000', 0.3), borderRadius: '14px 4px 4px 14px'}} />
          </div>
        </div>
        <div style={{flex: 1}}>
          <Eyebrow>{subtitle ?? 'Now available'}</Eyebrow>
          <div style={{fontSize: 62, fontWeight: 900, lineHeight: 1.08, ...rise(pop(26))}}>{title}</div>
          {author && <div style={{fontSize: 34, color: b.muted, marginTop: 20, ...rise(pop(34))}}>{author}</div>}
        </div>
      </div>
    </Stage>
  );
};

/** A ring drains while the seconds count down from the metric value. */
export const Countdown: SceneComponent = ({title = 'Starts in', metric = 5, subtitle}) => {
  const b = useBrand();
  const {frame, fps} = useMotion();
  const total = Math.max(1, Math.round(metric));
  const t = Math.min(total, frame / fps);
  const left = Math.max(0, Math.ceil(total - t));
  const frac = 1 - t / total;
  const tick = (frame % fps) / fps;
  const R = 300, C = 2 * Math.PI * R;
  return (
    <Stage center>
      <Eyebrow>{title}</Eyebrow>
      <div style={{position: 'relative', width: 680, height: 680}}>
        <svg width={680} height={680} viewBox="0 0 680 680" style={{transform: 'rotate(-90deg)'}}>
          <circle cx={340} cy={340} r={R} fill="none" stroke={b.panel} strokeWidth={34} />
          <circle cx={340} cy={340} r={R} fill="none" stroke={b.accent} strokeWidth={34} strokeLinecap="round" strokeDasharray={C} strokeDashoffset={C * (1 - frac)} />
        </svg>
        <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 340, fontWeight: 900, letterSpacing: -10, transform: `scale(${left > 0 ? 1.25 - 0.25 * Math.min(1, tick * 4) : 1})`, opacity: left > 0 ? 1 - 0.5 * Math.max(0, tick - 0.75) * 4 : 1, color: left <= 3 ? b.accent : b.foreground}}>{left}</div>
      </div>
      {subtitle && <div style={{fontSize: 44, fontWeight: 700, marginTop: 30}}>{subtitle}</div>}
    </Stage>
  );
};

/** Product card with a discount badge, a coupon code and a visible affiliate disclosure. */
export const AffiliateOffer: SceneComponent = ({title = 'Product name', subtitle = 'Affiliate link. I may earn a commission.', keyword = 'CODE', metric = 0, suffix = '% off', items = [], image}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const badge = pop(24, 8);
  const sweep = ramp(frame, 60, 84);
  return (
    <Stage>
      <Eyebrow>Recommended tool</Eyebrow>
      <Panel style={{padding: 46, position: 'relative', ...rise(pop(4), 70)}}>
        <div style={{display: 'flex', gap: 34, alignItems: 'center'}}>
          <div style={{width: 220, height: 220, borderRadius: 34, background: alpha(b.accent, 0.18), overflow: 'hidden', flexShrink: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 110, fontWeight: 900, color: b.accent}}>
            {image ? <Img src={staticFile(image)} style={{width: '100%', height: '100%', objectFit: 'cover'}} /> : title.slice(0, 1)}
          </div>
          <div>
            <div style={{fontSize: 62, fontWeight: 900, lineHeight: 1.08}}>{title}</div>
            {items.slice(0, 2).map((x, i) => <div key={i} style={{fontSize: 32, color: b.muted, marginTop: 12, opacity: ramp(frame, 20 + i * 8, 32 + i * 8)}}>✓ {x}</div>)}
          </div>
        </div>
        {metric > 0 && (
          <div style={{position: 'absolute', right: -24, top: -44, width: 200, height: 200, borderRadius: 100, background: b.accent, color: onColor(b.accent), display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', fontWeight: 900, transform: `scale(${badge}) rotate(${12 - (1 - Math.min(1, badge)) * 200}deg)`, boxShadow: '0 20px 40px rgba(0,0,0,.4)'}}>
            <div style={{fontSize: 70, lineHeight: 1}}>{formatNumber(metric)}</div>
            <div style={{fontSize: 30}}>{suffix}</div>
          </div>
        )}
      </Panel>
      <div style={{marginTop: 34, border: `5px dashed ${b.accent}`, borderRadius: 26, padding: '26px 40px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', position: 'relative', overflow: 'hidden', ...rise(pop(40), 40)}}>
        <span style={{fontSize: 34, color: b.muted, fontWeight: 700}}>USE CODE</span>
        <span style={{fontSize: 72, fontWeight: 900, fontFamily: b.mono, color: b.accent, letterSpacing: 6}}>{keyword}</span>
        <div style={{position: 'absolute', top: 0, bottom: 0, width: 160, left: `${-20 + sweep * 130}%`, background: `linear-gradient(90deg, transparent, ${alpha(b.foreground, 0.3)}, transparent)`}} />
      </div>
      <div style={{fontSize: 26, color: b.muted, marginTop: 24, opacity: ramp(frame, 10, 24)}}>{subtitle}</div>
    </Stage>
  );
};

/** A real, scannable QR code assembles block by block, then a scan line passes over it. */
export const QrReveal: SceneComponent = ({title = 'Scan to open', url = 'https://example.com', subtitle}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const qr = React.useMemo(() => QRCode.create(url, {errorCorrectionLevel: 'M'}).modules, [url]);
  const n = qr.size, cellPx = 600 / (n + 2);
  const reveal = ramp(frame, 8, 52);
  const scan = frame >= 58 ? ((frame - 58) % 50) / 50 : -1;
  const rects: React.ReactNode[] = [];
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++)
      if (qr.data[y * n + x]) {
        const order = ((x * 7 + y * 13) % 23) / 23;
        if (reveal >= order * 0.85) rects.push(<rect key={x + '-' + y} x={(x + 1) * cellPx} y={(y + 1) * cellPx} width={cellPx + 0.4} height={cellPx + 0.4} fill="#0b0f17" />);
      }
  return (
    <Stage center>
      <Headline text={title} size={76} />
      <div style={{position: 'relative', width: 600, height: 600, background: '#ffffff', borderRadius: 36, overflow: 'hidden', transform: `scale(${pop(2, 14)})`, boxShadow: `0 0 0 10px ${b.accent}, 0 40px 90px rgba(0,0,0,.5)`}}>
        <svg width={600} height={600}>{rects}</svg>
        {scan >= 0 && <div style={{position: 'absolute', left: 0, right: 0, top: `${scan * 100}%`, height: 10, background: b.accent, boxShadow: `0 0 40px 14px ${alpha(b.accent, 0.6)}`}} />}
      </div>
      <div style={{fontSize: 38, fontFamily: b.mono, color: b.accent, marginTop: 44, ...rise(ramp(frame, 50, 64))}}>{url.replace(/^https?:\/\//, '')}</div>
      {subtitle && <div style={{fontSize: 32, color: b.muted, marginTop: 12}}>{subtitle}</div>}
    </Stage>
  );
};

/** End card: the brand name wipes in over an accent bar, followed by the call to action. */
export const BrandedOutro: SceneComponent = ({title, subtitle, url, image}) => {
  const b = useBrand();
  const {frame, pop} = useMotion();
  const name = title ?? b.name;
  const wipe = inOut(frame, 4, 30);
  const out = inOut(frame, 26, 46);
  return (
    <Stage center>
      {image && <Img src={staticFile(image)} style={{height: 180, marginBottom: 36, transform: `scale(${pop(0, 12)})`}} />}
      {!image && b.logo && <div style={{marginBottom: 40, transform: `scale(${pop(0, 12)})`}}><Logo height={190} /></div>}
      <div style={{position: 'relative', padding: '10px 30px'}}>
        <div style={{fontSize: name.length > 16 ? 96 : 128, fontWeight: 900, letterSpacing: -3, lineHeight: 1.05, clipPath: `inset(0 ${100 - wipe * 100}% 0 0)`}}>{name}</div>
        <div style={{position: 'absolute', top: 0, bottom: 0, left: `${out * 100}%`, right: `${100 - wipe * 100}%`, background: b.accent, borderRadius: 10}} />
      </div>
      <div style={{width: 160 * ramp(frame, 40, 58), height: 10, background: b.accent, borderRadius: 5, margin: '30px 0'}} />
      {subtitle && <div style={{fontSize: 56, fontWeight: 700, lineHeight: 1.2, ...rise(pop(48))}}>{subtitle}</div>}
      {url && <div style={{marginTop: 44, padding: '20px 50px', borderRadius: 60, border: `4px solid ${b.accent}`, color: b.accent, fontSize: 42, fontWeight: 900, ...rise(pop(60))}}>{url}</div>}
    </Stage>
  );
};
