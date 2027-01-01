import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { BRAND, useSafe } from "../theme";

export interface TimedWord {
  text: string;
  globalStartMs: number;
  globalEndMs: number;
}

export const WordCaptions: React.FC<{ words: TimedWord[] }> = ({ words }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const nowMs = (frame / fps) * 1000;
  const SAFE = useSafe();

  // Group words into crisp 4-word documentary chunks
  const chunks: TimedWord[][] = [];
  for (let i = 0; i < words.length; i += 4) {
    chunks.push(words.slice(i, i + 4));
  }

  const activeChunk = chunks.find((c, idx) => {
    const start = c[0].globalStartMs - 60;
    const nextStart = chunks[idx + 1]?.[0].globalStartMs ?? c[c.length - 1].globalEndMs + 400;
    const end = Math.min(c[c.length - 1].globalEndMs + 320, nextStart - 20);
    return nowMs >= start && nowMs <= end;
  });

  if (!activeChunk) return null;

  return (
    <div
      style={{
        position: "absolute",
        bottom: SAFE.bottom + 134, // sits cleanly above LowerThirdSource inside safe zone!
        left: SAFE.left,
        width: SAFE.width,
        display: "flex",
        justifyContent: "flex-start",
      }}
    >
      <div
        style={{
          display: "inline-flex",
          flexWrap: "wrap",
          gap: "6px 11px",
          padding: "12px 18px",
          borderRadius: 14,
          backgroundColor: "rgba(8, 24, 19, 0.84)",
          border: `1px solid ${BRAND.glassBorder}`,
          boxShadow: "0 10px 30px rgba(0,0,0,0.45)",
        }}
      >
        {activeChunk.map((w, i) => {
          const isCurrent = nowMs >= w.globalStartMs - 30 && nowMs <= w.globalEndMs + 80;
          return (
            <span
              key={`${w.globalStartMs}-${i}`}
              style={{
                fontSize: 36,
                fontWeight: 800,
                lineHeight: 1.15,
                color: isCurrent ? BRAND.lime : BRAND.ivory,
                textShadow: isCurrent ? "0 0 14px rgba(184,230,46,0.38)" : "none",
              }}
            >
              {w.text}
            </span>
          );
        })}
      </div>
    </div>
  );
};
