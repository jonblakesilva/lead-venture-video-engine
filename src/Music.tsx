import React from 'react';
import {Audio, staticFile, useVideoConfig} from 'remotion';
import {Word} from './Captions';
import {musicLevel, speechSpans} from './ducking';

/** Looping music that drops while someone is talking and fades out at the end. */
export const Music: React.FC<{src: string; volume: number; duck?: number; words: Word[]}> = ({src, volume, duck, words}) => {
  const {fps, durationInFrames} = useVideoConfig();
  const spans = React.useMemo(() => speechSpans(words), [words]);
  // "extend" keeps counting frames across loops. The default restarts the volume curve on every loop.
  return <Audio src={staticFile(src)} loop loopVolumeCurveBehavior="extend" volume={(f) => musicLevel(f / fps, durationInFrames / fps, volume, spans, duck)} />;
};
