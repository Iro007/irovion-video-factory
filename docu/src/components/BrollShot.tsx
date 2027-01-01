import React from "react";
import { AbsoluteFill, Loop, OffthreadVideo, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

export interface BrollShotProps {
  src: string;
  durationInFrames: number;
  clipDurationSec?: number;
  zoomFrom?: number;
  zoomTo?: number;
  panXFrom?: number;
  panXTo?: number;
  panYFrom?: number;
  panYTo?: number;
  scrimOpacity?: number;
  startFromSec?: number;
}

export const BrollShot: React.FC<BrollShotProps> = ({
  src,
  durationInFrames,
  clipDurationSec = 6.8,
  zoomFrom = 1.02,
  zoomTo = 1.12,
  panXFrom = 0,
  panXTo = 0,
  panYFrom = 0,
  panYTo = 0,
  scrimOpacity = 0.54,
  startFromSec = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const progress = interpolate(frame, [0, Math.max(1, durationInFrames)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const scale = interpolate(progress, [0, 1], [zoomFrom, zoomTo]);
  const tx = interpolate(progress, [0, 1], [panXFrom, panXTo]);
  const ty = interpolate(progress, [0, 1], [panYFrom, panYTo]);

  const clipFrames = Math.max(30, Math.floor((clipDurationSec - startFromSec) * fps));
  const videoEl = (
    <OffthreadVideo
      src={staticFile(src)}
      startFrom={Math.round(startFromSec * fps)}
      muted
      style={{ width: "100%", height: "100%", objectFit: "cover" }}
    />
  );

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#081914" }}>
      <AbsoluteFill
        style={{
          transform: `scale(${scale}) translate3d(${tx}px, ${ty}px, 0)`,
          transformOrigin: "center center",
        }}
      >
        {durationInFrames > clipFrames ? (
          <Loop durationInFrames={clipFrames}>{videoEl}</Loop>
        ) : (
          videoEl
        )}
      </AbsoluteFill>
      <AbsoluteFill
        style={{
          background: `linear-gradient(180deg, rgba(8,25,20,${scrimOpacity * 0.85}) 0%, rgba(13,38,31,${scrimOpacity * 0.35}) 34%, rgba(10,29,23,${scrimOpacity * 0.55}) 62%, rgba(7,21,17,${Math.min(0.92, scrimOpacity + 0.30)}) 100%)`,
        }}
      />
      <AbsoluteFill
        style={{
          background: "radial-gradient(ellipse at center, rgba(0,0,0,0) 52%, rgba(5,16,13,0.52) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};
