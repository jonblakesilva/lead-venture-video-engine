import React from 'react';
import {AbsoluteFill, Audio, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {BrandContext, BrandInput, resolveBrand, useBrand} from './brand';
import {CaptionStyle, Captions, Word, groupWords} from './Captions';
import {ensureFonts} from './fonts';
import {HOOK, hookFit} from './hookFit';
import {Logo} from './Logo';
import {Music} from './Music';
import {StageSize, clamp, inOut} from './motion';
import {Scene, SceneData} from './scenes';
import {SpeakerEffect, speakerStyle} from './speaker';
import {FloatingChips, FocusKey, Footage, LowerThirdBar, cropPosition, focusAt} from './scenes/speaker';

export type Visual = {
  start: number;
  end: number;
  scene: SceneData;
  /** panel: graphics above the speaker. full: takes the whole frame. pip: speaker shrinks to a bubble. float: labels around the speaker. */
  mode?: 'panel' | 'full' | 'pip' | 'float';
};
export type Effect = {start: number; end: number; type: 'push-in' | 'punch'; amount?: number};
export type Cue = {at: number; file: string; volume?: number};
export type ShortProps = {
  video: string;
  durationSeconds: number;
  words: Word[];
  brand?: BrandInput;
  visuals: Visual[];
  layout: 'split' | 'full' | 'blur';
  focusX: number;
  focusY?: number;
  /** Crop keyframes from scripts/track_speaker.py, or set by hand. Overrides focusX when present. */
  focus?: FocusKey[];
  /** Source width divided by height. Set by prepare_short.py so tracked focus lands exactly on the subject. */
  sourceAspect?: number;
  style?: 'educational' | 'energy' | 'premium';
  captionStyle?: CaptionStyle;
  captions?: boolean;
  /** seam: in split view, captions sit just under the graphics instead of over a close-up speaker's mouth. */
  captionPlace?: 'low' | 'seam';
  /** Crop positions from scripts/assist.py, as CSS percentages. `focus` wins when both are set. */
  focusTrack?: {time: number; x: number}[];
  /** Synced alternate shots with an optional one-second camera effect. Sound always comes from `video`. */
  angles?: {start: number; end: number; video: string; focusX?: number; effect?: SpeakerEffect}[];
  effects?: Effect[];
  lowerThird?: {start: number; end: number; name: string; title?: string};
  hook?: {text: string; end: number};
  sfx?: Cue[];
  music?: string;
  /** Level when nobody is talking. */
  musicVolume?: number;
  /** Share of that level kept under speech, 0 to 1. Default 0.35. Use 1 to turn ducking off. */
  musicDuck?: number;
  showBrand?: boolean;
  progress?: boolean;
};
export const defaults: ShortProps = {
  video: '', durationSeconds: 12,
  words: 'Your story deserves better than a talking head. Show the idea. Then prove it.'.split(' ').map((text, i) => ({text, start: 0.3 + i * 0.42, end: 0.3 + i * 0.42 + 0.36})),
  visuals: [
    {start: 2.2, end: 6, scene: {id: 'numbered-list', title: 'Tell a better story', items: ['Record', 'Explain', 'Render']}},
    {start: 7, end: 10.5, mode: 'float', scene: {items: ['Hook', 'Proof', 'Action']}},
  ],
  layout: 'split', focusX: 50, style: 'educational',
};
// Remotion merges input props over these defaults key by key, so anything optional left here
// (a lower third, a hook) would leak into real renders that do not set it. Keep defaults minimal.

const windowP = (t: number, start: number, end: number, edge = 0.3) => inOut(t, start, start + edge) * (1 - inOut(t, end - edge, end));

const Takeover: React.FC<{frames: number; children: React.ReactNode}> = ({frames, children}) => {
  const f = useCurrentFrame();
  const p = inOut(f, 0, 8), q = inOut(f, frames - 8, frames);
  return <div style={{position: 'absolute', inset: 0, clipPath: `inset(${q * 100}% 0 ${100 - p * 100}% 0)`}}>{children}</div>;
};
const Chips: React.FC<{items: string[]}> = ({items}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const pop = (delay = 0) => inOut(frame, delay, delay + fps / 4);
  return <FloatingChips items={items} frame={frame} pop={pop} />;
};
const Hook: React.FC<{text: string}> = ({text}) => {
  const b = useBrand();
  const f = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const u = Math.min(width, height) / 1080;
  const p = inOut(f, 0, 8);
  // Long titles get smaller type so they stay at most 3 lines (2 in a wide frame) and off the face. See hookFit.ts.
  const {size} = hookFit(text, width, height);
  return (
    <div style={{position: 'absolute', left: width * HOOK.side, right: width * HOOK.side, top: height * (height > width ? 0.14 : 0.16), textAlign: 'center', fontFamily: b.font}}>
      <span style={{display: 'inline-block', background: b.foreground, color: b.background, fontSize: size, fontWeight: 900, lineHeight: HOOK.lineHeight, padding: `${HOOK.padY * u}px ${HOOK.pad * u}px`, borderRadius: 20 * u, transform: `scale(${0.85 + 0.15 * p}) rotate(-1.5deg)`, opacity: p, boxShadow: '0 16px 40px rgba(0,0,0,.4)'}}>{text}</span>
    </div>
  );
};

/** Branded footage composition for vertical, square and landscape clips. */
export const Short: React.FC<ShortProps> = (props) => {
  ensureFonts();
  const {video, words, visuals = [], layout, focusX, focusY = 38, focus, style = 'educational', effects = [], angles = [], focusTrack, lowerThird, hook, sfx = [], music, musicVolume = 0.2} = props;
  const b = resolveBrand(props.brand);
  const frame = useCurrentFrame();
  const {fps, width: w, height: h, durationInFrames} = useVideoConfig();
  const t = frame / fps;
  const sec = (s: number) => Math.max(0, Math.round(s * fps));
  const span = (v: {start: number; end: number}) => Math.max(1, sec(v.end) - sec(v.start));
  const mode = (v: Visual) => v.mode ?? (layout === 'split' ? 'panel' : 'full');

  // Camera: tracked focus, a style-specific base move and any timed effects.
  const angle = angles.find((a) => t >= a.start && t < a.end);
  const subject = angle ? {x: angle.focusX ?? focusX, y: focusY} : focusAt(t, focus?.length ? focus : focusTrack?.map((k) => ({t: k.time, x: k.x, y: focusY})), focusX, focusY);
  const shot = angle?.video ?? video;
  const separateSound = angles.length > 0;
  const sentences = React.useMemo(() => groupWords(words, 99, 9999, 0.7), [words]);
  const idx = sentences.findIndex((s, i) => t >= s.start && (i === sentences.length - 1 || t < sentences[i + 1].start));
  let zoom = style === 'premium' ? interpolate(frame, [0, durationInFrames], [1, 1.05], clamp) : style === 'energy' ? (idx % 2 === 1 ? 1.12 : 1) + 0.02 * inOut(frame % (fps * 3), 0, fps * 3) : 1.03;
  for (const e of effects) {
    if (t < e.start || t >= e.end) continue;
    const amt = e.amount ?? 0.15;
    zoom += e.type === 'punch' ? amt : amt * interpolate(t, [e.start, e.end], [0, 1], clamp);
  }

  // A quote scene already shows the spoken words, so captions would repeat them.
  const quoteOnScreen = visuals.some((v) => mode(v) === 'pip' && v.scene.id === 'quote' && t >= v.start && t < v.end);
  const splitP = layout === 'split' ? Math.max(0, ...visuals.filter((v) => mode(v) === 'panel').map((v) => windowP(t, v.start, v.end))) : 0;
  const pipP = Math.max(0, ...visuals.filter((v) => mode(v) === 'pip').map((v) => windowP(t, v.start, v.end, 0.5)));
  const panelH = h * 0.46;
  const top = panelH * splitP;
  const bubble = Math.min(w, h) * 0.34, margin = Math.min(w, h) * 0.05;
  // In vertical and square frames, graphics get the space above the speaker bubble so the two never overlap.
  const pipStageH = w > h ? h : h - bubble - margin * (h > w ? 9 : 1);
  const rect = {
    left: (w - bubble - margin) * pipP, top: top + (h - bubble - margin * (h > w ? 9 : 1) - top) * pipP,
    width: w + (bubble - w) * pipP, height: h - top + (bubble - (h - top)) * pipP,
  };
  const blurred = layout === 'blur' && pipP === 0;
  const cardH = Math.min(h * 0.5, (w * 0.92 * 9) / 16);
  // Tracked keyframes are positions in the source frame; a hand-set focusX is already a crop position.
  const f = !angle && focus && focus.length ? cropPosition(subject, props.sourceAspect, blurred ? (w * 0.92) / cardH : rect.width / Math.max(1, rect.height)) : subject;

  return (
    <BrandContext.Provider value={b}>
      <AbsoluteFill style={{background: b.background, color: b.foreground, fontFamily: b.font}}>
        {visuals.filter((v) => mode(v) === 'pip').map((v, i) => (
          <Sequence key={'pip' + i} from={sec(v.start)} durationInFrames={span(v)} layout="none">
            <div style={{position: 'absolute', inset: 0, opacity: pipP}}><StageSize.Provider value={{w, h: pipStageH}}><Scene {...v.scene} /></StageSize.Provider></div>
          </Sequence>
        ))}
        {blurred ? (
          <>
            <Footage video={shot} focusX={f.x} focusY={f.y} zoom={1.25} blur={40} dim={0.35} muted />
            <div style={{position: 'absolute', left: w * 0.04, top: (h - cardH) / 2, width: w * 0.92, height: cardH, borderRadius: 36, overflow: 'hidden', boxShadow: '0 40px 100px rgba(0,0,0,.6)'}}>
              <Footage video={shot} focusX={f.x} focusY={f.y} zoom={zoom} muted={separateSound} effect={angle && speakerStyle(angle.effect, t - angle.start, 1)} />
            </div>
          </>
        ) : (
          <div style={{position: 'absolute', ...rect, overflow: 'hidden', borderRadius: pipP * bubble, border: pipP > 0 ? `${6 * pipP}px solid ${b.accent}` : undefined, boxSizing: 'border-box', boxShadow: pipP > 0 ? '0 20px 60px rgba(0,0,0,.5)' : undefined}}>
            <Footage video={shot} focusX={f.x} focusY={pipP > 0 ? 30 : f.y} zoom={zoom} muted={separateSound} effect={angle && speakerStyle(angle.effect, t - angle.start, 1)} />
          </div>
        )}
        {layout === 'split' && (
          <div style={{position: 'absolute', left: 0, top: 0, width: w, height: top, overflow: 'hidden'}}>
            <StageSize.Provider value={{w, h: panelH}}>
              {visuals.filter((v) => mode(v) === 'panel').map((v, i) => (
                <Sequence key={'panel' + i} from={sec(v.start)} durationInFrames={span(v)} layout="none"><Scene {...v.scene} /></Sequence>
              ))}
            </StageSize.Provider>
            <div style={{position: 'absolute', left: 0, right: 0, top: top - 6, height: 6, background: b.accent}} />
          </div>
        )}
        {visuals.filter((v) => mode(v) === 'float').map((v, i) => (
          <Sequence key={'float' + i} from={sec(v.start)} durationInFrames={span(v)} layout="none">{v.scene.id ? <Scene {...v.scene} /> : <Chips items={v.scene.items ?? []} />}</Sequence>
        ))}
        {props.showBrand !== false && pipP < 0.5 && <div style={{position: 'absolute', top: h * (h > w ? 0.075 : 0.05), left: w * 0.06, fontSize: 30 * (Math.min(w, h) / 1080), fontWeight: 900, color: b.accent, letterSpacing: 1, textShadow: '0 2px 10px rgba(0,0,0,.6)', opacity: 1 - splitP}}>{b.logo ? <Logo height={76 * (Math.min(w, h) / 1080)} /> : b.name}</div>}
        {hook && hook.text && <Sequence durationInFrames={Math.max(1, sec(hook.end))} layout="none"><Hook text={hook.text} /></Sequence>}
        {lowerThird && t >= lowerThird.start && t < lowerThird.end && <LowerThirdBar name={lowerThird.name} title={lowerThird.title} p={windowP(t, lowerThird.start, lowerThird.end, 0.4)} />}
        {props.captions !== false && !quoteOnScreen && <Captions words={words} variant={props.captionStyle ?? style} bottom={props.captionPlace === 'seam' && h > w ? 0.2 + (1 - (panelH + h * 0.062) / h - 0.2) * splitP : undefined} />}
        {visuals.filter((v) => mode(v) === 'full').map((v, i) => (
          <Sequence key={'full' + i} from={sec(v.start)} durationInFrames={span(v)} layout="none"><Takeover frames={span(v)}><Scene {...v.scene} /></Takeover></Sequence>
        ))}
        {props.progress && <div style={{position: 'absolute', left: 0, bottom: 0, height: 8, width: (frame / Math.max(1, durationInFrames - 1)) * w, background: b.accent}} />}
        {sfx.filter((c) => c.file).map((c, i) => (
          <Sequence key={'sfx' + i} from={sec(c.at)} layout="none"><Audio src={staticFile(c.file)} volume={Math.max(0, Math.min(1, c.volume ?? 0.5))} /></Sequence>
        ))}
        {video && separateSound && <Audio src={staticFile(video)} />}
        {music && <Music src={music} volume={musicVolume} duck={props.musicDuck} words={words} />}
      </AbsoluteFill>
    </BrandContext.Provider>
  );
};
