import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { BRAND, useSafe } from "../theme";

export interface MapCameraKeyframe {
  frame: number;
  cx: number; // pixel x on map image to center on
  cy: number; // pixel y on map image to center on
  scale: number;
  tiltX: number; // 2.5D pitch degrees (0..42)
  yawZ?: number; // subtle Z rotation degrees
}

export interface MapFlyoverProps {
  imageSrc: string;
  mapWidth: number;
  mapHeight: number;
  keyframes: MapCameraKeyframe[];
  hudLabel?: string;
  children?: React.ReactNode;
}

export const MapFlyover: React.FC<MapFlyoverProps> = ({
  imageSrc,
  mapWidth,
  mapHeight,
  keyframes,
  hudLabel,
  children,
}) => {
  const frame = useCurrentFrame();
  const { height: vpHeight } = useVideoConfig();
  const SAFE = useSafe();
  const frames = keyframes.map((k) => k.frame);

  const interp = (vals: number[]) =>
    keyframes.length === 1
      ? vals[0]
      : interpolate(frame, frames, vals, {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: Easing.inOut(Easing.cubic),
        });

  const cx = interp(keyframes.map((k) => k.cx));
  const cy = interp(keyframes.map((k) => k.cy));
  const scale = interp(keyframes.map((k) => k.scale));
  const tiltX = interp(keyframes.map((k) => k.tiltX));
  const yawZ = interp(keyframes.map((k) => k.yawZ ?? 0));

  // Position map so (cx, cy) sits at viewport center (540, 880)
  const vpCenterX = 540;
  // 960 on 9:16 (unchanged); recenters the 2.5D camera for the 4:5 frame.
  const vpCenterY = vpHeight / 2;
  const tx = vpCenterX - cx;
  const ty = vpCenterY - cy;

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#061511" }}>
      <div
        style={{
          position: "absolute",
          inset: 0,
          perspective: "1350px",
          perspectiveOrigin: "50% 46%",
        }}
      >
        <div
          style={{
            position: "absolute",
            width: mapWidth,
            height: mapHeight,
            left: 0,
            top: 0,
            transformOrigin: `${cx}px ${cy}px`,
            transform: `translate3d(${tx}px, ${ty}px, 0) scale(${scale}) rotateX(${tiltX}deg) rotateZ(${yawZ}deg)`,
          }}
        >
          <Img
            src={staticFile(imageSrc)}
            style={{
              width: mapWidth,
              height: mapHeight,
              display: "block",
              filter: "contrast(1.08) saturate(0.95)",
            }}
          />
          <svg
            width={mapWidth}
            height={mapHeight}
            viewBox={`0 0 ${mapWidth} ${mapHeight}`}
            style={{ position: "absolute", inset: 0, overflow: "visible" }}
          >
            {children}
          </svg>
        </div>
      </div>

      {/* Subtle cartographic vignette & top/bottom readability scrim */}
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          background:
            "linear-gradient(180deg, rgba(6,21,17,0.78) 0%, rgba(6,21,17,0.12) 26%, rgba(6,21,17,0.12) 66%, rgba(6,21,17,0.88) 100%)",
        }}
      />

      {hudLabel ? (
        <div
          style={{
            position: "absolute",
            top: SAFE.top + 4,
            left: SAFE.left,
            display: "inline-flex",
            alignItems: "center",
            gap: 10,
            padding: "8px 16px",
            borderRadius: 999,
            backgroundColor: BRAND.glassDark,
            border: `1px solid ${BRAND.limeBorder}`,
            fontFamily: '"IBM Plex Mono", monospace',
            fontSize: 20,
            fontWeight: 700,
            letterSpacing: "0.08em",
            color: BRAND.lime,
          }}
        >
          <span
            style={{
              width: 9,
              height: 9,
              borderRadius: 99,
              backgroundColor: BRAND.lime,
              boxShadow: `0 0 12px ${BRAND.lime}`,
            }}
          />
          {hudLabel}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
