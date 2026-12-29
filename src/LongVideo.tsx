import React from 'react';
import {AbsoluteFill, Audio, Img, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {BrandContext, BrandInput, alpha, resolveBrand, useBrand} from './brand';
import {CaptionStyle, Captions, Word} from './Captions';
import {ensureFonts} from './fonts';
import {Logo} from './Logo';
import {Music} from './Music';
import {StageSize, inOut} from './motion';
import {Scene, SceneData} from './scenes';
import {LowerThirdBar} from './scenes/speaker';
import {Cue} from './Short';

export type Overlay = {start: number; end: number; title?: string; body?: string; image?: string; scene?: SceneData; full?: boolean};
export type LongProps = {
  video: string;
  durationSeconds: number;
  words: Word[];
  brand?: BrandInput;
  chapters: {start: number; title: string}[];
  overlays: Overlay[];
  music: string;
  /** Level when nobody is talking. */
  musicVolume: number;
  /** Share of that level kept under speech, 0 to 1. Default 0.35. Use 1 to turn ducking off. */
  musicDuck?: number;
  captions: boolean;
  captionStyle?: CaptionStyle;
  /** Extra synced camera angles. Angle 0 is always `video`; angles[0] is angle 1. */
  angles?: string[];
  /** Approved camera switches from scripts/multicam.py. Audio always comes from `audio` or `video`. */
  cuts?: {start: number; angle: number}[];
  audio?: string;
  lowerThirds?: {start: number; end: number; name: string; title?: string}[];
  sfx?: Cue[];
  /** Slow push-ins on the speaker. amount .1 = 10% closer. x and y are the point to push toward, in percent. */
  zooms?: {start: number; end: number; amount?: number; x?: number; y?: number}[];
  /** Slide the picture left while a side card is up, so the card never covers a centred speaker. Default on. */
  makeRoom?: boolean;
  showBrand?: boolean;
};
export const longDefaults: LongProps = {
  video: '', durationSeconds: 12, words: [], chapters: [{start: 0, title: 'Introduction'}],
  overlays: [{start: 2, end: 6.5, title: 'Key takeaway', body: 'Make every video count.'}, {start: 7, end: 11.5, scene: {id: 'checklist', title: 'Before you publish', items: ['Check the audio', 'Read the captions', 'Watch it once']}}],
  music: '', musicVolume: 0.2, captions: false,
};

const Chapter: React.FC<{title: string; index: number}> = ({title, index}) => {
  const b = useBrand();
  const f = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const u = height / 1080;
  const p = inOut(f, 0, fps * 0.4) * (1 - inOut(f, fps * 3, fps * 3.5));
  return (
    <div style={{position: 'absolute', left: width * 0.05, bottom: height * 0.2, display: 'flex', alignItems: 'stretch', clipPath: `inset(0 ${100 - p * 100}% 0 0)`}}>
      <div style={{background: b.accent, width: 12 * u, borderRadius: 4 * u}} />
      <div style={{background: alpha(b.background, 0.92), padding: `${20 * u}px ${34 * u}px`, borderRadius: `0 ${16 * u}px ${16 * u}px 0`}}>
        <div style={{fontSize: 26 * u, fontWeight: 700, color: b.accent, letterSpacing: 4 * u}}>CHAPTER {index + 1}</div>
        <div style={{fontSize: 54 * u, fontWeight: 900, lineHeight: 1.1}}>{title}</div>
      </div>
    </div>
  );
};
const Card: React.FC<{o: Overlay; frames: number}> = ({o, frames}) => {
  const b = useBrand();
  const f = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const u = height / 1080;
  const p = inOut(f, 0, 10) * (1 - inOut(f, frames - 10, frames));
  if (o.scene) {
    const w = o.full ? width : width * 0.4, h = o.full ? height : height * 0.7;
    return (
      <div style={{position: 'absolute', right: o.full ? 0 : width * 0.04, top: o.full ? 0 : height * 0.15, width: w, height: h, borderRadius: o.full ? 0 : 28 * u, overflow: 'hidden', opacity: p, transform: o.full ? undefined : `translateX(${(1 - p) * 80 * u}px)`, boxShadow: o.full ? undefined : '0 30px 80px rgba(0,0,0,.5)'}}>
        <StageSize.Provider value={{w, h}}><Scene {...o.scene} /></StageSize.Provider>
      </div>
    );
  }
  return (
    <div style={{position: 'absolute', right: width * 0.04, top: height * 0.18, width: width * 0.36, background: alpha(b.background, 0.94), padding: 34 * u, borderRadius: 26 * u, borderTop: `${8 * u}px solid ${b.accent}`, opacity: p, transform: `translateX(${(1 - p) * 80 * u}px)`, boxShadow: '0 30px 80px rgba(0,0,0,.5)'}}>
      {o.image && <Img src={staticFile(o.image)} style={{width: '100%', maxHeight: 360 * u, objectFit: 'contain', borderRadius: 14 * u, marginBottom: 20 * u}} />}
      {o.title && <div style={{fontSize: 50 * u, color: b.accent, fontWeight: 900, lineHeight: 1.1}}>{o.title}</div>}
      {o.body && <div style={{fontSize: 36 * u, marginTop: 14 * u, lineHeight: 1.3}}>{o.body}</div>}
    </div>
  );
};

/** Full-length landscape edit: one or more synced angles, chapters, overlays, captions, music and sound cues. */
export const LongVideo: React.FC<LongProps> = (props) => {
  ensureFonts();
  const {video, words, chapters = [], overlays = [], music, musicVolume, captions, angles = [], cuts = [], lowerThirds = [], sfx = []} = props;
  const b = resolveBrand(props.brand);
  const frame = useCurrentFrame();
  const {fps, width, height, durationInFrames} = useVideoConfig();
  const t = frame / fps;
  const sec = (s: number) => Math.max(0, Math.round(s * fps));
  const sources = [video, ...angles];
  const plan = (cuts.length ? [...cuts].sort((a, c) => a.start - c.start) : [{start: 0, angle: 0}]).filter((c) => sources[c.angle]);
  if (!plan.length || sec(plan[0].start) > 0) plan.unshift({start: 0, angle: 0});
  // Move aside for side cards. The picture is enlarged just enough that no edge shows.
  const aside = props.makeRoom === false ? 0 : Math.max(0, ...overlays.filter((o) => !o.full).map((o) => inOut(t, o.start - 0.1, o.start + 0.5) * (1 - inOut(t, o.end - 0.4, o.end + 0.2))));
  const z = (props.zooms ?? []).find((k) => t >= k.start && t < k.end);
  const zoom = z ? 1 + (z.amount ?? 0.1) * Math.min(1, (t - z.start) / Math.max(0.1, z.end - z.start)) : 1;
  const camera = `translateX(${-9 * aside}%) scale(${(1 + 0.19 * aside) * zoom})`;
  const multi = plan.length > 1 || Boolean(props.audio);
  return (
    <BrandContext.Provider value={b}>
      <AbsoluteFill style={{background: b.background, color: b.foreground, fontFamily: b.font}}>
        {video && plan.map((c, i) => {
          const from = sec(c.start), to = i + 1 < plan.length ? sec(plan[i + 1].start) : durationInFrames;
          if (to <= from) return null;
          return (
            <Sequence key={i} from={from} durationInFrames={to - from} layout="none">
              <OffthreadVideo src={staticFile(sources[c.angle])} startFrom={from} muted={multi} style={{position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'contain', transform: camera, transformOrigin: z && !aside ? `${z.x ?? 50}% ${z.y ?? 45}%` : '50% 50%'}} />
            </Sequence>
          );
        })}
        {video && multi && <Audio src={staticFile(props.audio || video)} />}
        {!video && <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 44 * (height / 1080), color: b.muted}}>Add your footage</div>}
        {music && <Music src={music} volume={musicVolume} duck={props.musicDuck} words={words} />}
        {props.showBrand !== false && <div style={{position: 'absolute', top: '5%', left: '5%', fontSize: 34 * (height / 1080), color: b.accent, fontWeight: 900, textShadow: '0 2px 10px rgba(0,0,0,.6)'}}>{b.logo ? <Logo height={84 * (height / 1080)} /> : b.name}</div>}
        {chapters.map((c, i) => (
          <Sequence key={'c' + i} from={sec(c.start)} durationInFrames={Math.round(fps * 3.5)} layout="none"><Chapter title={c.title} index={i} /></Sequence>
        ))}
        {lowerThirds.map((l, i) => t >= l.start && t < l.end && <LowerThirdBar key={'l' + i} name={l.name} title={l.title} p={inOut(t, l.start, l.start + 0.4) * (1 - inOut(t, l.end - 0.4, l.end))} />)}
        {captions && <Captions words={words} variant={props.captionStyle ?? 'educational'} />}
        {overlays.map((o, i) => {
          const frames = Math.max(1, sec(o.end) - sec(o.start));
          return <Sequence key={'o' + i} from={sec(o.start)} durationInFrames={frames} layout="none"><Card o={o} frames={frames} /></Sequence>;
        })}
        {sfx.filter((c) => c.file).map((c, i) => (
          <Sequence key={'s' + i} from={sec(c.at)} layout="none"><Audio src={staticFile(c.file)} volume={Math.max(0, Math.min(1, c.volume ?? 0.5))} /></Sequence>
        ))}
      </AbsoluteFill>
    </BrandContext.Provider>
  );
};
