import React from "react";
import { BRAND, useSafe } from "../theme";

export interface LowerThirdSourceProps {
  source: string;
  assumptionBadge?: string;
}

export const LowerThirdSource: React.FC<LowerThirdSourceProps> = ({
  source,
  assumptionBadge,
}) => {
  const SAFE = useSafe();
  return (
    <div
      style={{
        position: "absolute",
        bottom: SAFE.bottom + 8, // y = 1524 bottom edge -> 100% inside bottom 380px safe zone!
        left: SAFE.left,
        width: SAFE.width,
        display: "flex",
        flexDirection: "column",
        gap: 8,
      }}
    >
      {assumptionBadge ? (
        <div
          style={{
            alignSelf: "flex-start",
            padding: "6px 12px",
            borderRadius: 8,
            backgroundColor: "rgba(13, 38, 31, 0.84)",
            border: `1px solid ${BRAND.limeBorder}`,
            fontFamily: '"IBM Plex Mono", monospace',
            fontSize: 18,
            fontWeight: 700,
            color: BRAND.lime,
          }}
        >
          {assumptionBadge}
        </div>
      ) : null}

      <div
        style={{
          padding: "8px 14px",
          borderRadius: 10,
          backgroundColor: "rgba(7, 21, 17, 0.78)",
          border: `1px solid ${BRAND.glassBorder}`,
          fontFamily: '"IBM Plex Mono", monospace',
          fontSize: 19,
          fontWeight: 400,
          lineHeight: 1.28,
          color: BRAND.sage,
        }}
      >
        {source}
      </div>
    </div>
  );
};
