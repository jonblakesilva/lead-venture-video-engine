import React from 'react';

/**
 * Data accepted by every scene. Each scene reads the fields it needs and ignores the rest, so an
 * agent can write one plan format for every scene. Numbers must come from approved sources.
 */
export type SceneData = {
  /** Scene id from the catalog, for example "revenue-counter". */
  id?: string;
  /** Legacy layout name from the first prototype (metric, list, cards, bars, comparison, quote, steps, cta). */
  layout?: string;
  title?: string;
  subtitle?: string;
  items?: string[];
  values?: number[];
  labels?: string[];
  metric?: number;
  prefix?: string;
  suffix?: string;
  quote?: string;
  author?: string;
  code?: string;
  url?: string;
  keyword?: string;
  /** Image path relative to public/. Must be an approved, licensed asset. */
  image?: string;
  /** Footage path relative to public/, used by speaker effects. */
  video?: string;
  focusX?: number;
  /** Where an overlay sits: top, bottom, left, right or center. Default: top on vertical video, right on widescreen. */
  position?: 'top' | 'bottom' | 'left' | 'right' | 'center';
  /** Deprecated: use the brand prop on the composition. */
  accent?: string;
};
export type SceneComponent = React.FC<SceneData>;
export type SceneEntry = {
  id: string;
  name: string;
  category: 'Sales' | 'Software' | 'Education' | 'Speaker' | 'Conversion' | 'Overlay';
  purpose: string;
  component: SceneComponent;
  sample: SceneData;
  /** Preview length in frames at 30 fps. */
  frames: number;
};
