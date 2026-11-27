import { loadFont } from "@remotion/fonts";
import {
  AbsoluteFill,
  Audio,
  Easing,
  OffthreadVideo,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
} from "remotion";
import { CAPTION, DURATION, FPS, FULL_SHOTS, HEIGHT, Move, SUBTITLE, TITLE, TITLE_IN, WIDTH } from "./config";

// Full-frame 9:16 version: the footage fills the whole frame, cropped in on
// the centre. Uses the vertical copies of the footage (1928x1920), which are
// wider than the frame so shots can pan without zooming in further.

loadFont({ family: "Barlow Condensed", url: staticFile("fonts/barlow-condensed-latin-500-normal.woff2"), weight: "500" });
loadFont({ family: "Teko Latin", url: staticFile("fonts/teko-latin-600-normal.woff2"), weight: "600" });
loadFont({ family: "Teko Devanagari", url: staticFile("fonts/teko-devanagari-600-normal.woff2"), weight: "600" });

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const snap = Easing.out(Easing.cubic);
const toFrame = (s: number) => Math.round(s * FPS);

const VERTICAL = {
  "banquet.mp4": "banquet-vertical.mp4",
  "ending-slowmo.mp4": "ending-vertical-slowmo.mp4",
} as const;

// Constant-speed camera move, so motion carries through each hard cut.
// Pans move the crop across the wide footage (no extra zoom needed);
// push-ins scale the frame.
function camera(move: Move, p: number, focus: number) {
  const base = 50 + focus * 50;
  const pos = (from: number, to: number) => Math.min(100, Math.max(0, base + interpolate(p, [0, 1], [from, to])));
  switch (move) {
    case "in":
      return { scale: interpolate(p, [0, 1], [1.0, 1.08]), y: 0, posX: base };
    case "out":
      return { scale: interpolate(p, [0, 1], [1.08, 1.0]), y: 0, posX: base };
    case "left":
      return { scale: 1.0, y: 0, posX: pos(-7, 7) };
    case "right":
      return { scale: 1.0, y: 0, posX: pos(7, -7) };
    case "up":
      return { scale: 1.04, y: interpolate(p, [0, 1], [24, -24]), posX: base };
  }
}

const Shot: React.FC<{ file: string; from: number; rate: number; dur: number; move: Move; focus: number }> = ({
  file,
  from,
  rate,
  dur,
  move,
  focus,
}) => {
  const f = useCurrentFrame();
  const cam = camera(move, dur > 1 ? f / (dur - 1) : 0, focus);
  // Never let a vertical move show the black edge.
  const scale = Math.max(cam.scale, 1 + (2 * Math.abs(cam.y)) / HEIGHT + 0.01);
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `translateY(${cam.y}px) scale(${scale})` }}>
        <OffthreadVideo
          src={staticFile(file)}
          trimBefore={Math.round(from * FPS)}
          playbackRate={rate}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: `${cam.posX}% 50%` }}
        />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const shadow = "0 3px 18px rgba(0,0,0,0.6), 0 1px 3px rgba(0,0,0,0.7)";

const Title: React.FC = () => {
  const f = useCurrentFrame();
  const t = snap(interpolate(f, [0, 16], [0, 1], clamp));
  const sub = snap(interpolate(f, [6, 22], [0, 1], clamp));
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", color: "white" }}>
      <div
        style={{
          fontFamily: "'Teko Latin', 'Teko Devanagari'",
          fontWeight: 600,
          fontSize: 190,
          lineHeight: 1,
          opacity: t,
          transform: `translateY(${(1 - t) * 30}px)`,
          filter: `blur(${(1 - t) * 8}px)`,
          textShadow: shadow,
        }}
      >
        {TITLE}
      </div>
      <div
        style={{
          fontFamily: "'Teko Latin'",
          fontWeight: 600,
          fontSize: 56,
          letterSpacing: 22,
          paddingLeft: 22,
          marginTop: 6,
          opacity: sub,
          transform: `translateY(${(1 - sub) * 18}px)`,
          textShadow: shadow,
        }}
      >
        {SUBTITLE}
      </div>
    </AbsoluteFill>
  );
};

export const BanquetReelFull: React.FC = () => {
  const frame = useCurrentFrame();
  const captionIn = interpolate(frame, [0, 8], [0, 1], clamp);

  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <Audio
        src={staticFile("music.wav")}
        volume={(f) => interpolate(f, [0, 4, DURATION - 40, DURATION - 1], [0, 1, 1, 0], clamp)}
      />

      {FULL_SHOTS.map((s) => {
        const start = toFrame(s.start);
        const dur = toFrame(s.end) - start;
        return (
          <Sequence key={s.label} from={start} durationInFrames={dur} layout="none">
            <Shot file={s.wide ? s.file : VERTICAL[s.file]} from={s.from} rate={s.rate} dur={dur} move={s.move} focus={s.focus ?? 0} />
          </Sequence>
        );
      })}

      {/* Darken the top so the caption reads on any shot, plus a soft vignette. */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(to bottom, rgba(0,0,0,0.5) 0%, rgba(0,0,0,0) 32%), radial-gradient(ellipse at center, rgba(0,0,0,0) 60%, rgba(0,0,0,0.3) 100%)",
        }}
      />

      <div
        style={{
          position: "absolute",
          top: 300,
          width: WIDTH,
          textAlign: "center",
          color: "white",
          fontFamily: "'Barlow Condensed'",
          fontWeight: 500,
          fontSize: 62,
          lineHeight: 1.14,
          textShadow: shadow,
          opacity: captionIn,
        }}
      >
        {CAPTION.map((line) => (
          <div key={line}>{line}</div>
        ))}
      </div>

      <Sequence from={toFrame(TITLE_IN)} layout="none">
        <Title />
      </Sequence>
    </AbsoluteFill>
  );
};
