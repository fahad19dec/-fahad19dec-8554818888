import { Composition } from "remotion";
import { Main } from "./Main";
import { BanquetReel } from "./banquet/BanquetReel";
import { BanquetReelFull } from "./banquet/BanquetReelFull";
import { DURATION, FPS, HEIGHT, WIDTH } from "./banquet/config";

export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="BanquetFull" component={BanquetReelFull} durationInFrames={DURATION} fps={FPS} width={WIDTH} height={HEIGHT} />
    <Composition id="Banquet" component={BanquetReel} durationInFrames={DURATION} fps={FPS} width={WIDTH} height={HEIGHT} />
    <Composition id="Main" component={Main} durationInFrames={90} fps={30} width={1080} height={1920} />
  </>
);
