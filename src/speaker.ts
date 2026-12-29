export type SpeakerEffect =
  | "punch"
  | "pullback"
  | "pan"
  | "tilt"
  | "rock"
  | "rack"
  | "mono"
  | "expose";

// First second of each approved camera angle. Keep source audio uninterrupted.
export function speakerStyle(
  effect: SpeakerEffect | undefined,
  seconds: number,
  zoom: number,
) {
  const remaining = Math.pow(1 - Math.min(1, Math.max(0, seconds)), 3);
  const base = "scale(" + zoom + ")";
  switch (effect) {
    case "punch":
      return { transform: "scale(" + (zoom + 0.16 * (1 - remaining)) + ")" };
    case "pullback":
      return { transform: "scale(" + (zoom + 0.3 * remaining) + ")" };
    case "pan":
      return { transform: "scale(1.16) translateX(" + -6 * remaining + "%)" };
    case "tilt":
      return { transform: "scale(1.16) translateY(" + 6 * remaining + "%)" };
    case "rock":
      return { transform: "scale(1.2) rotate(" + 4 * remaining + "deg)" };
    case "rack":
      return { transform: base, filter: "blur(" + 14 * remaining + "px)" };
    case "mono":
      return { transform: base, filter: "grayscale(" + remaining + ")" };
    case "expose":
      return { transform: base, filter: "brightness(" + (1 + remaining) + ")" };
    default:
      return { transform: base };
  }
}
