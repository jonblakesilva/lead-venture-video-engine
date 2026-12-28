import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
export type Word = { text: string; start: number; end: number };
export const Captions: React.FC<{
  words: Word[];
  accent?: string;
  variant?: "educational" | "energy" | "premium";
}> = ({ words, accent = "#35e0b0", variant = "educational" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const i = words.findIndex((w) => w.start <= t && t < w.end);
  if (i < 0) return null;
  const progress = Math.min(1, (t - words[i].start) * 8);
  const lift = variant === "energy" ? 22 : variant === "premium" ? 6 : 11;
  const start = Math.floor(i / 4) * 4;
  return (
    <div
      style={{
        position: "absolute",
        left: 90,
        right: 140,
        bottom: 320,
        textAlign: "center",
        fontFamily: "Arial",
        fontSize: variant === "energy" ? 76 : variant === "premium" ? 46 : 60,
        fontWeight: variant === "premium" ? 700 : 900,
        color: "white",
        textShadow: "0 3px 8px black",
      }}
    >
      {words.slice(start, start + 4).map((w, j) => (
        <span
          key={start + j}
          style={{
            display: "inline-block",
            whiteSpace: "pre-wrap",
            maxWidth: "100%",
            overflowWrap: "anywhere",
            transform:
              start + j === i
                ? "translateY(" + (1 - progress) * lift + "px)"
                : undefined,
            color: start + j === i ? accent : "white",
          }}
        >
          {w.text}{" "}
        </span>
      ))}
    </div>
  );
};
