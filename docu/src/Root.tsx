import React from "react";
import { Composition } from "remotion";
import "./fonts.css";
import { FPS } from "./theme";
import { OrinocoMaracaiboV3Episode, TOTAL_DURATION_FRAMES_V3 } from "./episodes/OrinocoMaracaiboV3";
import { BrandStill } from "./episodes/BrandStill";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="OrinocoMaracaiboV3"
        component={OrinocoMaracaiboV3Episode}
        durationInFrames={TOTAL_DURATION_FRAMES_V3}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{ audioSrc: "audio/v3/mix_v3.wav" }}
      />
      <Composition
        id="OrinocoMaracaiboV3Feed4x5"
        component={OrinocoMaracaiboV3Episode}
        durationInFrames={TOTAL_DURATION_FRAMES_V3}
        fps={FPS}
        width={1080}
        height={1350}
        defaultProps={{ audioSrc: "audio/v3/mix_v3.wav" }}
      />
      <Composition
        id="BrandStill"
        component={BrandStill}
        durationInFrames={45}
        fps={FPS}
        width={1080}
        height={1920}
      />
    </>
  );
};
