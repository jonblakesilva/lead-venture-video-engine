import React from 'react';
import {AbsoluteFill, Composition, Sequence, Series, registerRoot} from 'remotion';
import {BrandContext, brand} from './brand';
import {ensureFonts} from './fonts';
import {Card, CardProps, cardDefaults} from './Card';
import {COVER, Cover, coverDefaults} from './Cover';
import {LongProps, LongVideo, longDefaults} from './LongVideo';
import {Scene, catalog} from './scenes';
import {SceneData} from './scenes/types';
import {Short, ShortProps, defaults} from './Short';

const FPS = 30;
const byDuration = <T extends {durationSeconds: number}>({props}: {props: T}) => ({durationInFrames: Math.max(1, Math.ceil(props.durationSeconds * FPS))});

const Preview: React.FC<SceneData> = (props) => {
  ensureFonts();
  return (
    <BrandContext.Provider value={brand}>
      <AbsoluteFill style={{background: brand.background}}><Scene {...props} /></AbsoluteFill>
    </BrandContext.Provider>
  );
};

/** Short reel of scenes. Needs no footage, so it doubles as the render smoke test. */
const reel = ['typing-animation', 'revenue-counter', 'workflow-diagram', 'checklist', 'branded-outro'].map((id) => catalog.find((s) => s.id === id)!);
const Demo: React.FC = () => {
  ensureFonts();
  return (
    <BrandContext.Provider value={brand}>
      <AbsoluteFill style={{background: brand.background}}>
        <Series>
          {reel.map((s) => (
            <Series.Sequence key={s.id} durationInFrames={s.frames}><Scene id={s.id} {...s.sample} /></Series.Sequence>
          ))}
        </Series>
      </AbsoluteFill>
    </BrandContext.Provider>
  );
};
/** Every scene back to back, used for README previews and visual review. */
const Catalog: React.FC = () => {
  ensureFonts();
  let at = 0;
  return (
    <BrandContext.Provider value={brand}>
      <AbsoluteFill style={{background: brand.background}}>
        {catalog.map((s) => {
          const from = at;
          at += s.frames;
          return <Sequence key={s.id} from={from} durationInFrames={s.frames}><Scene id={s.id} {...s.sample} /></Sequence>;
        })}
      </AbsoluteFill>
    </BrandContext.Provider>
  );
};

const shorts = [
  {id: 'Short', width: 1080, height: 1920},
  {id: 'Square', width: 1080, height: 1080},
  {id: 'Landscape', width: 1920, height: 1080},
];
const longs = [
  {id: 'LongHD', width: 1920, height: 1080},
  {id: 'Long4K', width: 3840, height: 2160},
];

registerRoot(() => (
  <>
    {longs.map((p) => (
      <Composition key={p.id} {...p} component={LongVideo} durationInFrames={360} fps={FPS} defaultProps={longDefaults} calculateMetadata={byDuration<LongProps>} />
    ))}
    {shorts.map((p) => (
      <Composition key={p.id} {...p} component={Short} durationInFrames={360} fps={FPS} defaultProps={defaults} calculateMetadata={byDuration<ShortProps>} />
    ))}
    <Composition id="Card" component={Card} durationInFrames={1} fps={FPS} width={1080} height={1350} defaultProps={cardDefaults} calculateMetadata={({props}: {props: CardProps}) => ({width: props.width ?? 1080, height: props.height ?? 1350})} />
    <Composition id="Cover" component={Cover} durationInFrames={1} fps={FPS} width={COVER.width} height={COVER.height} defaultProps={coverDefaults} />
    <Composition id="Demo" component={Demo} durationInFrames={reel.reduce((s, x) => s + x.frames, 0)} fps={FPS} width={1080} height={1920} />
    <Composition id="Catalog" component={Catalog} durationInFrames={catalog.reduce((s, x) => s + x.frames, 0)} fps={FPS} width={1080} height={1080} />
    {catalog.map((s) => (
      <Composition key={s.id} id={'Scene-' + s.id} component={Preview} durationInFrames={s.frames} fps={FPS} width={1080} height={1920} defaultProps={{id: s.id, ...s.sample} as SceneData} />
    ))}
  </>
));
