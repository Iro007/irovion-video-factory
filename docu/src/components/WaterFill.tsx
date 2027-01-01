import React from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";
import { BRAND } from "../theme";

export interface WaterFillProps {
  lakePath: string;
  bbox: { minX: number; maxX: number; minY: number; maxY: number };
  startFrame: number;
  endFrame: number;
  clipId?: string;
}

export const WaterFill: React.FC<WaterFillProps> = ({
  lakePath,
  bbox,
  startFrame,
  endFrame,
  clipId = "maracaiboWaterClip",
}) => {
  const frame = useCurrentFrame();
  const prog = interpolate(frame, [startFrame, endFrame], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.cubic),
  });

  const h = bbox.maxY - bbox.minY;
  const w = bbox.maxX - bbox.minX;
  const waterY = bbox.maxY - h * prog;
  const wavePhase = (frame * 6) % 120;

  return (
    <g>
      <defs>
        <clipPath id={clipId}>
          <path d={lakePath} />
        </clipPath>
        <linearGradient id="waterFillGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={BRAND.lime} stopOpacity={0.86} />
          <stop offset="35%" stopColor={BRAND.waterTeal} stopOpacity={0.78} />
          <stop offset="100%" stopColor="#0E6B58" stopOpacity={0.88} />
        </linearGradient>
        <filter id="lakeEdgeGlow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="4" result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      {/* Empty basin dark tint before fill */}
      <path d={lakePath} fill="rgba(7, 21, 17, 0.52)" />

      {/* Rising animated water clipped strictly to the real Lake Maracaibo polygon */}
      <g clipPath={`url(#${clipId})`}>
        <rect
          x={bbox.minX - 20}
          y={waterY}
          width={w + 40}
          height={h + 40}
          fill="url(#waterFillGrad)"
        />
        {/* Animated water surface wave crest */}
        {prog > 0.01 && prog < 0.995 ? (
          <path
            d={`M ${bbox.minX - 120 + wavePhase} ${waterY} q 30 -10 60 0 t 60 0 t 60 0 t 60 0 t 60 0 t 60 0 t 60 0 t 60 0 t 60 0 L ${bbox.maxX + 120} ${waterY + 26} L ${bbox.minX - 120} ${waterY + 26} Z`}
            fill={BRAND.lime}
            fillOpacity={0.7}
          />
        ) : null}
      </g>

      {/* Glowing shoreline border */}
      <path
        d={lakePath}
        fill="none"
        stroke={BRAND.lime}
        strokeWidth={3.5}
        strokeOpacity={0.9}
        filter="url(#lakeEdgeGlow)"
      />
    </g>
  );
};
