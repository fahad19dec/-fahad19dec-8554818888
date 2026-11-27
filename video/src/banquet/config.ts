// Edit the text here.
export const CAPTION = ["Cinematic banquet videos are", "coming back in 2027"];
export const TITLE = "36 गुण";
export const SUBTITLE = "RESORT";

export const FPS = 30;
export const WIDTH = 1080;
export const HEIGHT = 1920;

// Layout copied from the reference (720x1280, scaled x1.5): a full-width
// 16:9 strip centred vertically, a two-line caption above it.
export const BAND_H = 608;
export const BAND_Y = (HEIGHT - BAND_H) / 2;
export const CAPTION_TOP = 445;

// The soundtrack is the music from the original clip, starting on a beat at
// 6.400s. It is 128 BPM, with an edit in the music at 23.233s in the source
// (16.833s in the reel) after which the beat grid shifts.
const BEAT = 60 / 128;
const MUSIC_EDIT = 16.833;
const SECOND_GRID_START = 17.229;
export const b1 = (k: number) => k * BEAT;
export const b2 = (k: number) => SECOND_GRID_START + k * BEAT;

export const DURATION_S = 28.2;
export const DURATION = Math.round(DURATION_S * FPS);

export type Move = "in" | "out" | "left" | "right" | "up";
export type Enter = "cut" | "punch" | "whipL" | "whipR";

export type Shot = {
  label: string;
  file: "banquet.mp4" | "ending-slowmo.mp4";
  from: number; // seconds into the file
  rate: number; // playback speed
  start: number; // seconds into the reel
  end: number;
  move: Move;
  enter: Enter;
  // Full-frame version only: where to frame the shot across the width,
  // from -1 (left) through 0 (centre) to 1 (right).
  focus?: number;
  // Full-frame version only: use the full-width 16:9 footage instead of the
  // centre-cropped vertical copy, for a subject far from the centre.
  wide?: boolean;
};

// Times in banquet.mp4 are the same as in the original clip.
export const SHOTS: Shot[] = [
  { label: "gate reveal", file: "banquet.mp4", from: 0.0, rate: 1.0, start: b1(0), end: b1(3), move: "in", enter: "cut" },
  { label: "tilt to sign", file: "banquet.mp4", from: 2.0, rate: 1.0, start: b1(3), end: b1(5), move: "up", enter: "cut" },
  { label: "sign at sunset", file: "banquet.mp4", from: 3.3, rate: 0.9, start: b1(5), end: b1(8), move: "in", enter: "cut" },
  { label: "path to entrance", file: "banquet.mp4", from: 6.0, rate: 1.2, start: b1(8), end: b1(10), move: "in", enter: "cut" },
  { label: "ganesha", file: "banquet.mp4", from: 7.4, rate: 1.0, start: b1(10), end: b1(12), move: "left", enter: "cut" },
  { label: "invitation board", file: "banquet.mp4", from: 8.7, rate: 1.0, start: b1(12), end: b1(14), move: "left", enter: "cut" },
  { label: "carpet walk", file: "banquet.mp4", from: 10.2, rate: 1.25, start: b1(14), end: b1(16), move: "in", enter: "cut" },
  { label: "entrance", file: "banquet.mp4", from: 12.0, rate: 1.2, start: b1(16), end: b1(18), move: "in", enter: "cut" },
  { label: "resort sign", file: "banquet.mp4", from: 13.3, rate: 0.9, start: b1(18), end: b1(21), move: "up", enter: "cut" },
  { label: "lawn seating", file: "banquet.mp4", from: 15.45, rate: 1.2, start: b1(21), end: b1(23), move: "left", enter: "cut" },
  { label: "stage reveal", file: "banquet.mp4", from: 16.6, rate: 1.0, start: b1(23), end: b1(26), move: "in", enter: "cut" },
  { label: "aisle", file: "banquet.mp4", from: 18.0, rate: 1.2, start: b1(26), end: b1(28), move: "in", enter: "cut" },
  { label: "stage wide", file: "banquet.mp4", from: 19.15, rate: 1.0, start: b1(28), end: b1(30), move: "right", enter: "cut" },
  { label: "stage close", file: "banquet.mp4", from: 21.95, rate: 0.85, start: b1(30), end: b1(33), move: "in", enter: "cut" },
  { label: "chair bows", file: "banquet.mp4", from: 35.2, rate: 1.0, start: b1(33), end: MUSIC_EDIT, move: "left", enter: "cut" },
  { label: "dining tables", file: "banquet.mp4", from: 25.0, rate: 1.0, start: MUSIC_EDIT, end: b2(2), move: "in", enter: "cut" },
  { label: "tables pan", file: "banquet.mp4", from: 29.0, rate: 1.2, start: b2(2), end: b2(4), move: "right", enter: "cut" },
  { label: "tables close", file: "banquet.mp4", from: 32.6, rate: 1.2, start: b2(4), end: b2(6), move: "right", enter: "cut" },
  { label: "chair rows", file: "banquet.mp4", from: 37.0, rate: 1.0, start: b2(6), end: b2(8), move: "left", enter: "cut" },
  { label: "rows to stage", file: "banquet.mp4", from: 38.6, rate: 1.1, start: b2(8), end: b2(11), move: "in", enter: "cut" },
  { label: "stage pan", file: "banquet.mp4", from: 40.2, rate: 1.2, start: b2(11), end: b2(14), move: "right", enter: "cut" },
  { label: "stage", file: "banquet.mp4", from: 42.0, rate: 1.2, start: b2(14), end: b2(16), move: "in", enter: "cut" },
  { label: "full venue", file: "banquet.mp4", from: 43.4, rate: 1.0, start: b2(16), end: b2(18), move: "in", enter: "cut" },
  { label: "entrance, title", file: "ending-slowmo.mp4", from: 0, rate: 1.0, start: b2(18), end: DURATION_S, move: "in", enter: "cut" },
];

export const TITLE_IN = b2(18) + 0.35;

// The full-frame (9:16) cut. Same timing as SHOTS, reframed for a vertical
// crop: the Ganesha close-up is framed left on the full-width footage, the
// carpet-only walk is dropped (its beats go to the invitation board and the
// entrance), and the dining tables are framed on the pink table.
const byLabel = (label: string) => {
  const s = SHOTS.find((x) => x.label === label);
  if (!s) throw new Error(`No shot "${label}"`);
  return s;
};
export const FULL_SHOTS: Shot[] = [
  byLabel("gate reveal"),
  byLabel("tilt to sign"),
  byLabel("sign at sunset"),
  byLabel("path to entrance"),
  { ...byLabel("ganesha"), move: "left", wide: true, focus: -0.94 },
  { ...byLabel("invitation board"), end: b1(15) },
  { ...byLabel("entrance"), from: 11.6, rate: 1.0, start: b1(15) },
  ...SHOTS.slice(SHOTS.findIndex((s) => s.label === "resort sign")).map((s) =>
    s.label === "dining tables" ? { ...s, focus: 0.5 } : s,
  ),
];
