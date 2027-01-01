export const BRAND = {
  forest: "#0D261F",
  surface: "#14352B",
  surfaceDeep: "#102B23",
  border: "#1E4438",
  ivory: "#F7F5EE",
  sage: "#9BB3A8",
  lime: "#B8E62E",
  waterTeal: "#32D4B8",
  glassDark: "rgba(10, 29, 23, 0.74)",
  glassMid: "rgba(20, 53, 43, 0.78)",
  glassBorder: "rgba(247, 245, 238, 0.16)",
  limeBorder: "rgba(184, 230, 46, 0.45)",
} as const;

import { useVideoConfig } from "remotion";

export const SAFE = {
  top: 224,
  bottom: 388,
  left: 64,
  right: 148,
  width: 1080 - 64 - 148, // 868px safe content width
} as const;

export const FPS = 30;

/**
 * 4:5 feed (1080x1350) layout. IG/FB feed has no Reels UI chrome, so the
 * reserved bands shrink and the same overlays are re-stacked to fit.
 * Vertical rhythm offsets are expressed relative to SAFE.top / SAFE.bottom,
 * so lowering `top` by 176 lifts the whole top stack, and lowering `bottom`
 * by 336 lifts captions + source block.
 */
export const SAFE_4X5 = {
  top: 48,
  bottom: 52,
  left: 64,
  right: 64,
  width: 1080 - 64 - 64, // 952px
} as const;

export type SafeArea = { top: number; bottom: number; left: number; right: number; width: number };

export const useSafe = (): SafeArea => {
  const { height } = useVideoConfig();
  return height <= 1400 ? SAFE_4X5 : SAFE;
};

export const useIs4x5 = (): boolean => useVideoConfig().height <= 1400;
