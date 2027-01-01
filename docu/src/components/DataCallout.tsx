import React from "react";
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BRAND, useSafe } from "../theme";

export interface DataCounterCardProps {
  kicker: string;
  target: number;
  unit: string;
  decimals?: number;
  prefix?: string;
  secondary?: string;
  formula?: string;
  startFrame?: number;
  countDurationFrames?: number;
  top?: number;
  highlight?: boolean;
}

export const formatEsNumber = (n: number, decimals = 0): string => {
  const fixed = n.toFixed(decimals);
  const [intPart, decPart] = fixed.split(".");
  const withDots = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return decimals > 0 ? `${withDots},${decPart}` : withDots;
};

export const DataCallout: React.FC<DataCounterCardProps> = ({
  kicker,
  target,
  unit,
  decimals = 0,
  prefix = "",
  secondary,
  formula,
  startFrame = 0,
  countDurationFrames = 36,
  top,
  highlight = true,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const SAFE = useSafe();
  const topResolved = top ?? SAFE.top + 36;

  const enter = spring({
    frame: frame - startFrame,
    fps,
    config: { damping: 20, stiffness: 150, mass: 0.75 },
  });
  const ty = interpolate(enter, [0, 1], [32, 0]);
  const op = interpolate(enter, [0, 0.4, 1], [0, 0.9, 1]);

  const valProg = interpolate(frame, [startFrame + 4, startFrame + 4 + countDurationFrames], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const current = target * valProg;

  return (
    <div
      style={{
        position: "absolute",
        top: topResolved,
        left: SAFE.left,
        width: SAFE.width,
        transform: `translateY(${ty}px)`,
        opacity: op,
        padding: "24px 28px",
        borderRadius: 20,
        backgroundColor: BRAND.glassDark,
        border: `1.5px solid ${highlight ? BRAND.limeBorder : BRAND.glassBorder}`,
        boxShadow: "0 18px 48px rgba(0, 0, 0, 0.48)",
        display: "flex",
        flexDirection: "column",
        gap: 10,
      }}
    >
      <div
        style={{
          fontFamily: '"IBM Plex Mono", monospace',
          fontSize: 20,
          fontWeight: 700,
          letterSpacing: "0.09em",
          color: BRAND.lime,
          textTransform: "uppercase",
        }}
      >
        {kicker}
      </div>

      <div
        style={{
          display: "flex",
          alignItems: "baseline",
          gap: 14,
          flexWrap: "wrap",
        }}
      >
        <span
          style={{
            fontFamily: '"IBM Plex Mono", monospace',
            fontVariantNumeric: "tabular-nums",
            fontSize: 96,
            fontWeight: 700,
            lineHeight: 1,
            letterSpacing: "-0.03em",
            color: highlight ? BRAND.lime : BRAND.ivory,
          }}
        >
          {prefix}
          {formatEsNumber(current, decimals)}
        </span>
        <span
          style={{
            fontSize: 42,
            fontWeight: 700,
            color: BRAND.ivory,
          }}
        >
          {unit}
        </span>
      </div>

      {secondary ? (
        <div
          style={{
            fontSize: 28,
            fontWeight: 600,
            color: BRAND.ivory,
            opacity: 0.94,
          }}
        >
          {secondary}
        </div>
      ) : null}

      {formula ? (
        <div
          style={{
            marginTop: 4,
            padding: "10px 14px",
            borderRadius: 10,
            backgroundColor: "rgba(20, 53, 43, 0.85)",
            border: `1px solid ${BRAND.border}`,
            fontFamily: '"IBM Plex Mono", monospace',
            fontVariantNumeric: "tabular-nums",
            fontSize: 23,
            fontWeight: 700,
            color: BRAND.ivory,
          }}
        >
          {formula}
        </div>
      ) : null}
    </div>
  );
};

export interface RangeBarItem {
  label: string;
  targetDays: number;
  pct: number;
  highlight?: boolean;
  startFrame: number;
  countDurationFrames?: number;
}

export const RangeBarsOverlay: React.FC<{
  kicker: string;
  headline: string;
  bars: RangeBarItem[];
  assumptionNote: string;
  top?: number;
}> = ({ kicker, headline, bars, assumptionNote, top }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const SAFE = useSafe();
  const topResolved = top ?? SAFE.top + 16;

  const headEnter = spring({ frame, fps, config: { damping: 20, stiffness: 150 } });

  return (
    <div
      style={{
        position: "absolute",
        top: topResolved,
        left: SAFE.left,
        width: SAFE.width,
        display: "flex",
        flexDirection: "column",
        gap: 18,
      }}
    >
      <div
        style={{
          opacity: headEnter,
          transform: `translateY(${interpolate(headEnter, [0, 1], [22, 0])}px)`,
          display: "flex",
          flexDirection: "column",
          gap: 10,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignSelf: "flex-start",
            padding: "7px 14px",
            borderRadius: 999,
            backgroundColor: "rgba(184, 230, 46, 0.16)",
            border: `1px solid ${BRAND.limeBorder}`,
            fontFamily: '"IBM Plex Mono", monospace',
            fontSize: 19,
            fontWeight: 700,
            letterSpacing: "0.08em",
            color: BRAND.lime,
          }}
        >
          {kicker}
        </div>
        <div
          style={{
            fontSize: 52,
            fontWeight: 800,
            lineHeight: 1.08,
            color: BRAND.ivory,
            textShadow: "0 6px 26px rgba(0,0,0,0.72)",
          }}
        >
          {headline}
        </div>
      </div>

      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: 16,
          padding: "22px 24px",
          borderRadius: 20,
          backgroundColor: BRAND.glassDark,
          border: `1px solid ${BRAND.glassBorder}`,
        }}
      >
        {bars.map((b, idx) => {
          const custom = b.countDurationFrames !== undefined;
          const duration = b.countDurationFrames ?? 28;
          // Custom v3 counts move continuously, without a long slow tail near the target.
          const prog = interpolate(frame, [b.startFrame, b.startFrame + duration], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: custom
              ? (t) => t * (0.75 + 0.25 * (3 * t - 2 * t * t))
              : Easing.out(Easing.cubic),
          });
          const rowOp = interpolate(frame, custom ? [b.startFrame - 4, b.startFrame + 1] : [b.startFrame - 6, b.startFrame + 8], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });
          const shownDays = frame >= b.startFrame + duration
            ? b.targetDays
            : Math.round(b.targetDays * prog);
          const barWidthPct = Math.max(4, b.pct * prog);

          return (
            <div key={idx} style={{ opacity: rowOp, display: "flex", flexDirection: "column", gap: 8 }}>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "baseline",
                  fontFamily: '"IBM Plex Mono", monospace',
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                <span style={{ fontSize: 22, fontWeight: 700, color: b.highlight ? BRAND.lime : BRAND.ivory }}>
                  {b.label}
                </span>
                <span style={{ fontSize: 34, fontWeight: 700, color: b.highlight ? BRAND.lime : BRAND.ivory }}>
                  {custom && frame < b.startFrame ? " " : <>{formatEsNumber(shownDays)} días</>}
                </span>
              </div>
              <div
                style={{
                  width: "100%",
                  height: 22,
                  borderRadius: 999,
                  backgroundColor: "rgba(247, 245, 238, 0.12)",
                  overflow: "hidden",
                }}
              >
                <div
                  style={{
                    width: `${barWidthPct}%`,
                    height: "100%",
                    borderRadius: 999,
                    background: b.highlight
                      ? `linear-gradient(90deg, ${BRAND.waterTeal}, ${BRAND.lime})`
                      : "linear-gradient(90deg, rgba(155,179,168,0.55), rgba(247,245,238,0.85))",
                  }}
                />
              </div>
            </div>
          );
        })}
      </div>

      {/* Explicit assumption banner */}
      <div
        style={{
          padding: "14px 18px",
          borderRadius: 14,
          backgroundColor: "rgba(13, 38, 31, 0.86)",
          borderLeft: `4px solid ${BRAND.lime}`,
          fontFamily: '"IBM Plex Mono", monospace',
          fontSize: 20,
          lineHeight: 1.35,
          color: BRAND.ivory,
        }}
      >
        <span style={{ color: BRAND.lime, fontWeight: 700 }}>SUPUESTO · </span>
        {assumptionNote}
      </div>
    </div>
  );
};
