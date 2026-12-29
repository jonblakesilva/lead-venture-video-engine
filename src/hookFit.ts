/**
 * Type size for the hook title, so it stays at most 3 lines in tall and square frames and 2 lines in wide ones.
 * Pure numbers, no browser. scripts/export_platforms.py reads HOOK and WIDTHS from this file (keep each on one line,
 * written as JSON) and repeats hookLines and hookFit to decide which shapes are safe. tests/test_export_platforms.py
 * checks that the two agree.
 */
export const HOOK = {"base": 62, "min": 36, "step": 2, "side": 0.08, "pad": 30, "padY": 16, "lineHeight": 1.15, "slack": 1.02};
/** Letter widths of Inter Black in ems (the bundled heading font). Another brand font is close enough for a line count. */
export const WIDTHS: Record<string, number> = {" ":0.2,"!":0.381,"\"":0.625,"#":0.663,"$":0.667,"%":1.044,"&":0.696,"'":0.373,"(":0.388,")":0.388,"*":0.609,"+":0.694,",":0.374,"-":0.475,".":0.374,"/":0.413,"0":0.711,"1":0.453,"2":0.647,"3":0.669,"4":0.703,"5":0.647,"6":0.675,"7":0.595,"8":0.679,"9":0.675,":":0.374,";":0.378,"<":0.694,"=":0.694,">":0.694,"?":0.601,"@":1.059,"A":0.795,"B":0.668,"C":0.748,"D":0.723,"E":0.613,"F":0.584,"G":0.755,"H":0.75,"I":0.292,"J":0.596,"K":0.76,"L":0.566,"M":0.957,"N":0.77,"O":0.776,"P":0.657,"Q":0.788,"R":0.668,"S":0.667,"T":0.687,"U":0.722,"V":0.795,"W":1.083,"X":0.787,"Y":0.776,"Z":0.695,"[":0.388,"\\":0.413,"]":0.388,"^":0.5,"_":0.494,"`":0.402,"a":0.597,"b":0.646,"c":0.604,"d":0.646,"e":0.607,"f":0.422,"g":0.648,"h":0.65,"i":0.296,"j":0.296,"k":0.607,"l":0.296,"m":0.944,"n":0.65,"o":0.625,"p":0.646,"q":0.646,"r":0.434,"s":0.588,"t":0.4,"u":0.65,"v":0.632,"w":0.877,"x":0.61,"y":0.636,"z":0.59,"{":0.506,"|":0.406,"}":0.506,"~":0.694,"\u2019":0.354,"\u2018":0.354,"\u201c":0.625,"\u201d":0.61,"\u2014":1.0,"\u2013":0.5,"\u2026":1.12};
const OTHER = 0.65;

/** Width of a run of text in ems, with a little slack because real lines are never packed perfectly. */
export const textWidth = (text: string): number => Array.from(text).reduce((sum, ch) => sum + (WIDTHS[ch] ?? OTHER), 0) * HOOK.slack;

/** Lines the text takes in a box `room` ems wide, breaking between words as a browser does. */
export const hookLines = (text: string, room: number): number => {
  const space = (WIDTHS[' '] ?? 0.2) * HOOK.slack;
  let lines = 0, used = 0;
  for (const word of text.trim().split(/\s+/).filter(Boolean)) {
    const w = textWidth(word);
    if (used > 0 && used + space + w <= room) {
      used += space + w;
      continue;
    }
    lines += Math.max(1, Math.ceil(w / room));
    used = w > room ? w % room || room : w;
  }
  return lines;
};

/** Font size in pixels, the lines it gives and the most lines allowed, for a frame of this size. */
export const hookFit = (text: string, width: number, height: number): {size: number; lines: number; maxLines: number} => {
  const u = Math.min(width, height) / 1080;
  const maxLines = width > height ? 2 : 3;
  const room = width * (1 - 2 * HOOK.side) - 2 * HOOK.pad * u;
  let size = HOOK.base, lines = hookLines(text, room / (size * u));
  while (lines > maxLines && size > HOOK.min) {
    size -= HOOK.step;
    lines = hookLines(text, room / (size * u));
  }
  return {size: size * u, lines, maxLines};
};
