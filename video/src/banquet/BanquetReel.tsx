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
import {
  BAND_H,
  BAND_Y,
  CAPTION,
  CAPTION_TOP,
  DURATION,
  Enter,
  FPS,
  Move,
  SHOTS,
  SUBTITLE,
  TITLE,
  TITLE_IN,
  WIDTH,
} from "./config";

loadFont({ family: "Barlow Condensed", url: staticFile("fonts/barlow-condensed-latin-500-normal.woff2"), weight: "500" });
loadFont({ family: "Teko Latin", url: staticFile("fonts/teko-latin-600-normal.woff2"), weight: "600" });
loadFont({ family: "Teko Devanagari", url: staticFile("fonts/teko-devanagari-600-normal.woff2"), weight: "600" });

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const snap = Easing.out(Easing.cubic);
const toFrame = (s: number) => Math.round(s * FPS);

const ENTER_FRAMES = 7;
const EXIT_FRAMES = 3;

// Steady "camera" move over the whole shot, like a slider or gimbal. The speed
// is constant (no easing), so the motion carries straight through each hard
// cut instead of slowing to a stop at the end of every shot.
function cameraMove(move: Move, p: number) {
  switch (move) {
    case "in":
      return { scale: interpolate(p, [0, 1], [1.05, 1.15]), x: 0, y: 0 };
    case "out":
      return { scale: interpolate(p, [0, 1], [1.15, 1.05]), x: 0, y: 0 };
    case "left":
      return { scale: 1.13, x: interpolate(p, [0, 1], [50, -50]), y: 0 };
    case "right":
      return { scale: 1.13, x: interpolate(p, [0, 1], [-50, 50]), y: 0 };
    case "up":
      return { scale: 1.12, x: 0, y: interpolate(p, [0, 1], [24, -24]) };
  }
}

// Fast transition into the shot: a zoom punch or a whip, settling in ~0.23s.
function enterFx(enter: Enter, f: number) {
  if (enter === "cut") return { scale: 0, x: 0, blur: 0 };
  const k = 1 - snap(interpolate(f, [0, ENTER_FRAMES], [0, 1], clamp));
  if (enter === "punch") return { scale: 0.22 * k, x: 0, blur: 12 * k };
  const dir = enter === "whipL" ? 1 : -1;
  return { scale: 0.04 * k, x: dir * 280 * k, blur: 16 * k };
}

// The matching move out of the previous shot, over its last 3 frames.
function exitFx(next: Enter | undefined, f: number, dur: number) {
  if (!next || next === "cut") return { scale: 0, x: 0, blur: 0 };
  const k = Easing.in(Easing.quad)(interpolate(f, [dur - EXIT_FRAMES - 1, dur - 1], [0, 1], clamp));
  if (next === "punch") return { scale: 0.1 * k, x: 0, blur: 6 * k };
  const dir = next === "whipL" ? -1 : 1;
  return { scale: 0.03 * k, x: dir * 220 * k, blur: 12 * k };
}

const Shot: React.FC<{
  file: string;
  from: number;
  rate: number;
  dur: number;
  move: Move;
  enter: Enter;
  next?: Enter;
}> = ({ file, from, rate, dur, move, enter, next }) => {
  const f = useCurrentFrame();
  const cam = cameraMove(move, dur > 1 ? f / (dur - 1) : 0);
  const a = enterFx(enter, f);
  const b = exitFx(next, f, dur);
  const x = cam.x + a.x + b.x;
  // Zoom in enough that a sideways move never shows the black edge.
  const cover = 1 + (2 * Math.abs(x)) / WIDTH + 0.02;
  const scale = Math.max(cam.scale + a.scale + b.scale, cover);
  const blur = a.blur + b.blur;

  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <AbsoluteFill
        style={{
          transform: `translate(${x}px, ${cam.y}px) scale(${scale})`,
          filter: blur > 0.2 ? `blur(${blur}px)` : undefined,
        }}
      >
        <OffthreadVideo
          src={staticFile(file)}
          trimBefore={Math.round(from * FPS)}
          playbackRate={rate}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const Title: React.FC = () => {
  const f = useCurrentFrame();
  const t = snap(interpolate(f, [0, 16], [0, 1], clamp));
  const sub = snap(interpolate(f, [6, 22], [0, 1], clamp));
  const shadow = "0 4px 24px rgba(0,0,0,0.55), 0 1px 3px rgba(0,0,0,0.6)";
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", color: "white" }}>
      <div
        style={{
          fontFamily: "'Teko Latin', 'Teko Devanagari'",
          fontWeight: 600,
          fontSize: 150,
          lineHeight: 1,
          opacity: t,
          transform: `translateY(${(1 - t) * 24}px)`,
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
          fontSize: 44,
          letterSpacing: 18,
          paddingLeft: 18,
          marginTop: 4,
          opacity: sub,
          transform: `translateY(${(1 - sub) * 16}px)`,
          textShadow: shadow,
        }}
      >
        {SUBTITLE}
      </div>
    </AbsoluteFill>
  );
};

export const BanquetReel: React.FC = () => {
  const frame = useCurrentFrame();
  const captionIn = interpolate(frame, [0, 8], [0, 1], clamp);

  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <Audio
        src={staticFile("music.wav")}
        volume={(f) => interpolate(f, [0, 4, DURATION - 40, DURATION - 1], [0, 1, 1, 0], clamp)}
      />

      <div
        style={{
          position: "absolute",
          top: CAPTION_TOP,
          width: "100%",
          textAlign: "center",
          color: "white",
          fontFamily: "'Barlow Condensed'",
          fontWeight: 500,
          fontSize: 56,
          lineHeight: 1.14,
          opacity: captionIn,
        }}
      >
        {CAPTION.map((line) => (
          <div key={line}>{line}</div>
        ))}
      </div>

      <div style={{ position: "absolute", top: BAND_Y, left: 0, width: WIDTH, height: BAND_H, overflow: "hidden" }}>
        {SHOTS.map((s, i) => {
          const start = toFrame(s.start);
          const dur = toFrame(s.end) - start;
          return (
            <Sequence key={s.label} from={start} durationInFrames={dur} layout="none">
              <Shot
                file={s.file}
                from={s.from}
                rate={s.rate}
                dur={dur}
                move={s.move}
                enter={s.enter}
                next={SHOTS[i + 1]?.enter}
              />
            </Sequence>
          );
        })}
        <AbsoluteFill
          style={{ background: "radial-gradient(ellipse at center, rgba(0,0,0,0) 58%, rgba(0,0,0,0.32) 100%)" }}
        />
        <Sequence from={toFrame(TITLE_IN)} layout="none">
          <Title />
        </Sequence>
      </div>
    </AbsoluteFill>
  );
};
