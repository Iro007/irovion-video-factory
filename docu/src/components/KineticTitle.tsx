import React from "react";
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BRAND, useSafe } from "../theme";

export interface KineticTitleProps {
  kicker?: string;
  lines: Array<{ text: string; highlight?: boolean }>;
  subline?: string;
  top?: number;
  fontSize?: number;
  delayFrames?: number;
}

export const KineticTitle: React.FC<KineticTitleProps> = ({
  kicker,
  lines,
  subline,
  top,
  fontSize = 66,
  delayFrames = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const SAFE = useSafe();
  const topResolved = top ?? SAFE.top + 16;

  const kickerOp = interpolate(frame - delayFrames, [0, 10], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        top: topResolved,
        left: SAFE.left,
        width: SAFE.width,
        display: "flex",
        flexDirection: "column",
        gap: 14,
      }}
    >
      {kicker ? (
        <div
          style={{
            opacity: kickerOp,
            display: "inline-flex",
            alignSelf: "flex-start",
            alignItems: "center",
            gap: 10,
            padding: "8px 16px",
            borderRadius: 999,
            backgroundColor: BRAND.glassDark,
            border: `1px solid ${BRAND.limeBorder}`,
            fontFamily: '"IBM Plex Mono", monospace',
            fontSize: 21,
            fontWeight: 700,
            letterSpacing: "0.09em",
            color: BRAND.lime,
            textTransform: "uppercase",
          }}
        >
          <span style={{ width: 8, height: 8, borderRadius: 99, backgroundColor: BRAND.lime }} />
          {kicker}
        </div>
      ) : null}

      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
        {lines.map((line, i) => {
          const s = spring({
            frame: frame - delayFrames - i * 5,
            fps,
            config: { damping: 20, stiffness: 160, mass: 0.7 },
          });
          const ty = interpolate(s, [0, 1], [34, 0]);
          const op = interpolate(s, [0, 0.5, 1], [0, 0.85, 1]);
          return (
            <div key={i} style={{ overflow: "hidden", paddingBottom: 4 }}>
              <div
                style={{
                  transform: `translateY(${ty}px)`,
                  opacity: op,
                  fontSize,
                  fontWeight: 800,
                  lineHeight: 1.08,
                  letterSpacing: "-0.025em",
                  color: line.highlight ? BRAND.lime : BRAND.ivory,
                  textShadow: "0 6px 28px rgba(0,0,0,0.68)",
                }}
              >
                {line.text}
              </div>
            </div>
          );
        })}
      </div>

      {subline ? (
        <div
          style={{
            opacity: interpolate(frame - delayFrames - lines.length * 5, [0, 14], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
              easing: Easing.out(Easing.cubic),
            }),
            fontSize: 28,
            fontWeight: 500,
            lineHeight: 1.32,
            color: BRAND.ivory,
            backgroundColor: BRAND.glassDark,
            borderLeft: `4px solid ${BRAND.lime}`,
            padding: "12px 18px",
            borderRadius: "0 12px 12px 0",
            maxWidth: SAFE.width - 20,
          }}
        >
          {subline}
        </div>
      ) : null}
    </div>
  );
};
