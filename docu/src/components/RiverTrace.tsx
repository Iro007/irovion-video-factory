import React from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";
import { BRAND } from "../theme";

export interface RiverTraceProps {
  paths: string[];
  tributaryPaths?: string[];
  startFrame: number;
  endFrame: number;
  strokeWidth?: number;
  landmarks?: Array<{ label: string; x: number; y: number; appearAt: number }>;
}

export const RiverTrace: React.FC<RiverTraceProps> = ({
  paths,
  tributaryPaths = [],
  startFrame,
  endFrame,
  strokeWidth = 7,
  landmarks = [],
}) => {
  const frame = useCurrentFrame();
  const prog = interpolate(frame, [startFrame, endFrame], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });

  const dashLen = 1800;

  return (
    <g>
      <defs>
        <filter id="riverGlow" x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="5" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      {/* Subtle tributaries */}
      {tributaryPaths.map((d, idx) => (
        <path
          key={`trib-${idx}`}
          d={d}
          fill="none"
          stroke={BRAND.waterTeal}
          strokeOpacity={0.28 * prog}
          strokeWidth={strokeWidth * 0.4}
          strokeLinecap="round"
        />
      ))}

      {/* Main Orinoco glowing trace */}
      {paths.map((d, idx) => (
        <g key={`ori-${idx}`}>
          <path
            d={d}
            fill="none"
            stroke={BRAND.lime}
            strokeOpacity={0.35}
            strokeWidth={strokeWidth * 2.4}
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeDasharray={dashLen}
            strokeDashoffset={dashLen * (1 - prog)}
            filter="url(#riverGlow)"
          />
          <path
            d={d}
            fill="none"
            stroke={BRAND.lime}
            strokeWidth={strokeWidth}
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeDasharray={dashLen}
            strokeDashoffset={dashLen * (1 - prog)}
          />
          <path
            d={d}
            fill="none"
            stroke="#F7F5EE"
            strokeOpacity={0.85}
            strokeWidth={strokeWidth * 0.35}
            strokeLinecap="round"
            strokeDasharray={dashLen}
            strokeDashoffset={dashLen * (1 - prog)}
          />
        </g>
      ))}

      {/* Landmark callout pins */}
      {landmarks.map((lm, i) => {
        const op = interpolate(frame, [lm.appearAt, lm.appearAt + 12], [0, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });
        if (op <= 0.01) return null;
        return (
          <g key={`lm-${i}`} opacity={op} transform={`translate(${lm.x}, ${lm.y})`}>
            <circle r={12} fill={BRAND.lime} fillOpacity={0.25} />
            <circle r={5.5} fill={BRAND.lime} stroke="#0D261F" strokeWidth={2} />
            <rect
              x={12}
              y={-18}
              width={lm.label.length * 10.5 + 20}
              height={32}
              rx={7}
              fill="rgba(10, 29, 23, 0.86)"
              stroke="rgba(184, 230, 46, 0.55)"
              strokeWidth={1.5}
            />
            <text
              x={22}
              y={3}
              fill={BRAND.ivory}
              fontFamily='"IBM Plex Mono", monospace'
              fontSize={16}
              fontWeight={700}
            >
              {lm.label}
            </text>
          </g>
        );
      })}
    </g>
  );
};
