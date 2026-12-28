import { speakerStyle, SpeakerEffect } from "./speaker";
import React from "react";
import {
  Audio,
  AbsoluteFill,
  OffthreadVideo,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
  interpolate,
  Sequence,
} from "remotion";
import { Captions, Word } from "./Captions";
import { Scene, SceneProps } from "./scenes";
export type ShortProps = {
  video: string;
  durationSeconds: number;
  words: Word[];
  brand: {
    name: string;
    background: string;
    foreground: string;
    accent: string;
  };
  visuals: { start: number; end: number; scene: SceneProps }[];
  layout: "split" | "full";
  focusX: number;
  focusTrack?: { time: number; x: number }[];
  angles?: {
    start: number;
    end: number;
    video: string;
    focusX?: number;
    effect?: SpeakerEffect;
  }[];
  style?: "educational" | "energy" | "premium";
};
export const defaults: ShortProps = {
  video: "",
  durationSeconds: 12,
  words: [
    { text: "Your", start: 0, end: 0.5 },
    { text: "story", start: 0.5, end: 1 },
  ],
  brand: {
    name: "Lead Venture",
    background: "#101827",
    foreground: "#fff",
    accent: "#35e0b0",
  },
  visuals: [
    {
      start: 0,
      end: 4,
      scene: {
        title: "Tell a better story",
        layout: "list",
        items: ["Record", "Explain", "Render"],
      },
    },
  ],
  layout: "split",
  focusX: 50,
};
export const Short: React.FC<ShortProps> = ({
  video,
  words,
  brand,
  visuals,
  layout,
  focusX,
  focusTrack = [],
  angles = [],
  style = "educational",
}) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const angle = angles.find((a) => a.start <= t && t < a.end);
  const focus = angle
    ? (angle.focusX ?? focusX)
    : focusTrack.length > 1
      ? interpolate(
          t,
          focusTrack.map((k) => k.time),
          focusTrack.map((k) => k.x),
          { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
        )
      : (focusTrack[0]?.x ?? focusX);
  const zoom = interpolate(
    f,
    [0, 90],
    [1, style === "energy" ? 1.14 : style === "premium" ? 1.015 : 1.04],
    { extrapolateRight: "clamp" },
  );
  return (
    <AbsoluteFill
      style={{
        background: brand.background,
        color: brand.foreground,
        fontFamily: "Arial",
      }}
    >
      <div
        style={{
          position: "absolute",
          top: layout === "split" ? "48%" : 0,
          left: 0,
          right: 0,
          bottom: 0,
          overflow: "hidden",
        }}
      >
        {video ? (
          <OffthreadVideo
            src={staticFile(angle?.video ?? video)}
            muted={angles.length > 0}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              objectPosition: Math.max(0, Math.min(100, focus)) + "% center",
              ...speakerStyle(angle?.effect, t - (angle?.start ?? 0), zoom),
            }}
          />
        ) : (
          <AbsoluteFill
            style={{
              background: "#26354a",
              alignItems: "center",
              justifyContent: "center",
              fontSize: 48,
            }}
          >
            Add your footage
          </AbsoluteFill>
        )}
      </div>
      {video && angles.length > 0 && <Audio src={staticFile(video)} />}
      {layout === "split" && (
        <div
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            width: "100%",
            height: "48%",
            overflow: "hidden",
          }}
        >
          {visuals.map((v, i) => (
            <Sequence
              key={i}
              from={Math.round(v.start * fps)}
              durationInFrames={Math.max(
                1,
                Math.round((v.end - v.start) * fps),
              )}
            >
              <div
                style={{
                  width: 1080,
                  height: 1920,
                  transform: "scale(.48)",
                  transformOrigin: "top left",
                  position: "absolute",
                  left: "26%",
                }}
              >
                <Scene {...v.scene} accent={brand.accent} />
              </div>
            </Sequence>
          ))}
        </div>
      )}
      <div
        style={{
          position: "absolute",
          top: 60,
          left: 60,
          fontSize: 32,
          fontWeight: 800,
          color: brand.accent,
        }}
      >
        {brand.name}
      </div>
      <Captions words={words} accent={brand.accent} variant={style} />
    </AbsoluteFill>
  );
};
