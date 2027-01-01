import React from "react";
import { AbsoluteFill, Audio, Img, Sequence, interpolate, spring, staticFile, Easing, useCurrentFrame, useVideoConfig } from "remotion";
import voiceTimings from "../data/voice_timings_v3.json";
import satMaps from "../data/satellite_maps.json";
import { BRAND, FPS, useSafe } from "../theme";
import { BrollShot } from "../components/BrollShot";
import { MapFlyover } from "../components/MapFlyover";
import { RiverTrace } from "../components/RiverTrace";
import { WaterFill } from "../components/WaterFill";
import { KineticTitle } from "../components/KineticTitle";
import { DataCallout, RangeBarsOverlay } from "../components/DataCallout";
import { BrandFonts } from "../Fonts";
import { LowerThirdSource } from "../components/LowerThirdSource";
import { WordCaptions, TimedWord } from "../components/WordCaptions";

export interface EpisodeProps {
  audioSrc?: string;
}

const scenesById = Object.fromEntries(voiceTimings.scenes.map((s) => [s.id, s]));
const allWords: TimedWord[] = voiceTimings.scenes.flatMap((s) => s.words);

const secToFrame = (sec: number) => Math.round(sec * FPS);

const F_HOOK_START = 0;
const F_VOL_START = secToFrame(scenesById.lake_volume.startSec);
const F_ORI_START = secToFrame(scenesById.orinoco_flow.startSec);
const F_FILL_START = secToFrame(scenesById.lake_fill.startSec);
const F_RAIN_START = secToFrame(scenesById.rain_range.startSec);
const F_CLOSE_START = secToFrame(scenesById.close.startSec);
const F_TOTAL = Math.ceil(voiceTimings.totalDurationSec * FPS);

export const TOTAL_DURATION_FRAMES_V3 = F_TOTAL;


/** Impact moment: global frame where the voice lands "ochenta y tres días". */
const lakeFillWords = scenesById.lake_fill.words as Array<{ text: string; globalStartMs: number }>;
const impactWord = lakeFillWords.find((w) => w.text.toLowerCase().startsWith("días"));
const F_IMPACT = Math.round(((impactWord?.globalStartMs ?? 29460) / 1000) * FPS);

/** Scale punch + short decaying camera shake around the impact frame (local frames). */
const useImpact = (impactLocal: number) => {
  const frame = useCurrentFrame();
  const d = frame - impactLocal;
  if (d < 0) return { scale: 1, shakeX: 0, shakeY: 0, flash: 0 };
  const punch = d < 5 ? interpolate(d, [0, 5], [1.07, 1.0], { easing: Easing.out(Easing.cubic) }) : 1;
  const decay = Math.exp(-d / 4);
  return {
    scale: punch,
    shakeX: d < 16 ? Math.sin(d * 2.3) * 9 * decay : 0,
    shakeY: d < 16 ? Math.cos(d * 1.9) * 6 * decay : 0,
    flash: d < 10 ? interpolate(d, [0, 10], [0.32, 0]) : 0,
  };
};

type TransitionKind = "river" | "zoom" | "match";
/**
 * Transition overlay placed across a cut. `cut` is the local frame of the cut.
 * river: luminous lime band (river-shaped curve) sweeps across as a mask wipe.
 * zoom: zoom-through — radial lime/ivory glow burst with speed streaks.
 * match: match-cut flash of soft light, very short.
 */
const TransitionFX: React.FC<{ cut: number; kind: TransitionKind }> = ({ cut, kind }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const pre = kind === "match" ? 3 : 7;
  const post = kind === "match" ? 4 : 8;
  if (frame < cut - pre || frame > cut + post) return null;
  const p = interpolate(frame, [cut - pre, cut + post], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  if (kind === "river") {
    const x = interpolate(p, [0, 1], [-520, width + 520], { easing: Easing.inOut(Easing.cubic) });
    const band = 70;
    const curve = (xx: number) =>
      `M ${xx} -40 C ${xx + 120} ${height * 0.3}, ${xx - 140} ${height * 0.62}, ${xx + 40} ${height + 40}`;
    return (
      <AbsoluteFill style={{ pointerEvents: "none" }}>
        <svg width={width} height={height} style={{ position: "absolute", inset: 0 }}>
          <path d={curve(x - band)} stroke={BRAND.waterTeal} strokeOpacity={0.55} strokeWidth={band * 1.4} fill="none" style={{ filter: "blur(18px)" }} />
          <path d={curve(x)} stroke={BRAND.lime} strokeOpacity={0.8} strokeWidth={band} fill="none" style={{ filter: "blur(6px)" }} />
          <path d={curve(x + 30)} stroke={BRAND.ivory} strokeOpacity={0.75} strokeWidth={10} fill="none" />
        </svg>
      </AbsoluteFill>
    );
  }
  if (kind === "zoom") {
    const r = interpolate(p, [0, 1], [0, 140]);
    const op = Math.sin(p * Math.PI);
    return (
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          opacity: op,
          background: `radial-gradient(circle at 50% 52%, rgba(247,245,238,${0.85 * op}) 0%, rgba(184,230,46,${0.55 * op}) ${r * 0.35}%, rgba(50,212,184,${0.25 * op}) ${r * 0.7}%, rgba(13,38,31,0) ${r}%)`,
        }}
      >
        <AbsoluteFill
          style={{
            background: `repeating-conic-gradient(from ${p * 40}deg at 50% 52%, rgba(247,245,238,0.10) 0deg 2deg, rgba(0,0,0,0) 2deg 11deg)`,
            maskImage: `radial-gradient(circle at 50% 52%, rgba(0,0,0,0) 8%, rgba(0,0,0,1) 60%)`,
            transform: `scale(${1 + p * 0.6})`,
          }}
        />
      </AbsoluteFill>
    );
  }
  const op = Math.sin(p * Math.PI) * 0.28;
  return <AbsoluteFill style={{ pointerEvents: "none", backgroundColor: `rgba(247,245,238,${op})` }} />;
};

/** Foreground haze/vignette layer drifting at a different speed than the footage (parallax). */
const ParallaxHaze: React.FC<{ strength?: number }> = ({ strength = 1 }) => {
  const frame = useCurrentFrame();
  const x = Math.sin(frame / 38) * 60 * strength;
  const y = Math.cos(frame / 52) * 40 * strength;
  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        transform: `translate3d(${x}px, ${y}px, 0) scale(1.15)`,
        background:
          "radial-gradient(ellipse at 20% 80%, rgba(184,230,46,0.07) 0%, rgba(0,0,0,0) 45%), radial-gradient(ellipse at 85% 30%, rgba(50,212,184,0.08) 0%, rgba(0,0,0,0) 40%)",
        mixBlendMode: "screen",
      }}
    />
  );
};


const ImpactShake: React.FC<{ impactLocal: number }> = ({ impactLocal }) => {
  const { flash } = useImpact(impactLocal);
  if (flash <= 0) return null;
  return <AbsoluteFill style={{ pointerEvents: "none", backgroundColor: `rgba(184,230,46,${flash})`, mixBlendMode: "screen" }} />;
};

const LakeFillDayHud: React.FC<{ startFrame: number; endFrame: number; impactLocal?: number }> = ({ startFrame, endFrame, impactLocal }) => {
  const SAFE = useSafe();
  const punchFrame = useCurrentFrame();
  const pd = impactLocal === undefined ? -1 : punchFrame - impactLocal;
  const hudPunch = pd >= 0 && pd < 14 ? 1 + 0.09 * Math.exp(-pd / 5) * Math.cos(pd * 0.55) : 1;
  const frame = useCurrentFrame();
  const prog = interpolate(frame, [startFrame, endFrame], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const day = Math.max(1, Math.round(prog * 83));
  const pct = Math.round(prog * 100);

  return (
    <div
      style={{
        position: "absolute",
        top: SAFE.top + 56,
        left: SAFE.left,
        width: SAFE.width,
        padding: "20px 24px",
        borderRadius: 18,
        backgroundColor: BRAND.glassDark,
        border: `1.5px solid ${BRAND.limeBorder}`,
        display: "flex",
        flexDirection: "column",
        gap: 10,
        transform: `scale(${hudPunch})`,
        transformOrigin: "20% 50%",
        boxShadow: pd >= 0 && pd < 20 ? `0 0 ${40 * Math.exp(-pd / 8)}px rgba(184,230,46,0.55)` : undefined,
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <span
          style={{
            fontFamily: '"IBM Plex Mono", monospace',
            fontSize: 20,
            fontWeight: 700,
            color: BRAND.lime,
            letterSpacing: "0.08em",
          }}
        >
          LLENADO DE LA CUENCA
        </span>
        <span
          style={{
            fontFamily: '"IBM Plex Mono", monospace',
            fontVariantNumeric: "tabular-nums",
            fontSize: 24,
            fontWeight: 700,
            color: BRAND.ivory,
          }}
        >
          {pct}%
        </span>
      </div>

      <div style={{ display: "flex", alignItems: "baseline", gap: 14 }}>
        <span
          style={{
            fontFamily: '"IBM Plex Mono", monospace',
            fontVariantNumeric: "tabular-nums",
            fontSize: 88,
            fontWeight: 700,
            lineHeight: 1,
            color: BRAND.lime,
          }}
        >
          DÍA {String(day).padStart(2, "0")}
        </span>
        <span style={{ fontSize: 30, fontWeight: 700, color: BRAND.ivory }}>/ 83 días</span>
      </div>

      <div
        style={{
          fontFamily: '"IBM Plex Mono", monospace',
          fontVariantNumeric: "tabular-nums",
          fontSize: 21,
          color: BRAND.ivory,
          opacity: 0.92,
        }}
      >
        280 km³ ÷ 3,37 km³/día ≈ 83 días · Menos de 3 meses
      </div>
    </div>
  );
};

const ClosingLockup: React.FC = () => {
  const SAFE = useSafe();
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: frame - 78, fps, config: { damping: 20, stiffness: 140 } });

  return (
    <div
      style={{
        position: "absolute",
        top: SAFE.top + 430,
        left: SAFE.left,
        width: SAFE.width,
        opacity: s,
        transform: `translateY(${interpolate(s, [0, 1], [28, 0])}px)`,
        padding: "24px 28px",
        borderRadius: 20,
        backgroundColor: BRAND.glassDark,
        border: `1.5px solid ${BRAND.limeBorder}`,
        display: "flex",
        flexDirection: "column",
        gap: 16,
      }}
    >
      <Img
        src={staticFile("brand/lockup-v3-dark-transparent.png")}
        style={{ width: 320, height: "auto", objectFit: "contain" }}
      />
      <div style={{ fontSize: 26, fontWeight: 600, color: BRAND.ivory, lineHeight: 1.3 }}>
        Cuando ordenas los datos, la escala cambia.
      </div>
      <div
        style={{
          fontFamily: '"IBM Plex Mono", monospace',
          fontSize: 20,
          fontWeight: 700,
          color: BRAND.lime,
        }}
      >
        @irovion.ai · Curiosidades de Venezuela
      </div>
    </div>
  );
};

export const OrinocoMaracaiboV3Episode: React.FC<EpisodeProps> = ({ audioSrc = "audio/v3/mix_v3.wav" }) => {
  const SAFE = useSafe();
  const ve = satMaps.venezuela;
  const lm = satMaps.maracaibo;

  const durHook = F_VOL_START - F_HOOK_START;
  const durVol = F_ORI_START - F_VOL_START;
  const durOri = F_FILL_START - F_ORI_START;
  const durFill = F_RAIN_START - F_FILL_START;
  const durRain = F_CLOSE_START - F_RAIN_START;
  const durClose = F_TOTAL - F_CLOSE_START;

  return (
    <AbsoluteFill style={{ backgroundColor: "#061511" }}>
      <BrandFonts />
      <Audio src={staticFile(audioSrc)} />

      {/* ================= SCENE 1: HOOK (0.0 - 5.38s) ================= */}
      <Sequence from={F_HOOK_START} durationInFrames={durHook}>
        {/* Cut 1a: Orinoco aerial push-in (0 - 2.6s) */}
        <Sequence from={0} durationInFrames={46}>
          <BrollShot
            src="broll/graded_orinoco_hook.mp4"
            durationInFrames={46}
            zoomFrom={1.0}
            zoomTo={1.2}
            scrimOpacity={0.52}
          />
        </Sequence>
        {/* Cut 1b: Lake Maracaibo aerial reveal (2.6 - 5.38s) */}
        <Sequence from={46} durationInFrames={durHook - 46}>
          <BrollShot
            src="broll/graded_maracaibo_aerial.mp4"
            durationInFrames={durHook - 46}
            zoomFrom={1.22}
            zoomTo={1.06}
            scrimOpacity={0.52}
          />
        </Sequence>

        <KineticTitle
          kicker="CURIOSIDADES DE VENEZUELA"
          lines={[
            { text: "¿Cuánto tardaría" },
            { text: "el río Orinoco", highlight: true },
            { text: "en llenar el Lago" },
            { text: "de Maracaibo?" },
          ]}
          fontSize={68}
          top={SAFE.top + 32}
        />

        <LowerThirdSource source="Imágenes ilustrativas · Cálculo con datos verificados (dic 2026)" />
      </Sequence>

      {/* ================= SCENE 2: LAKE VOLUME (5.38 - 16.26s) ================= */}
      <Sequence from={F_VOL_START} durationInFrames={durVol}>
        {/* Cut 2a: Aerial Lake Maracaibo + 13.512 km² */}
        <Sequence from={0} durationInFrames={64}>
          <BrollShot
            src="broll/graded_maracaibo_aerial.mp4"
            durationInFrames={64}
            zoomFrom={1.02}
            zoomTo={1.1}
            panXFrom={-18}
            panXTo={14}
            startFromSec={1.5}
            scrimOpacity={0.52}
          />
        </Sequence>
        {/* Match cut: same lake, tighter push-in drifting the other way */}
        <Sequence from={64} durationInFrames={66}>
          <BrollShot
            src="broll/graded_maracaibo_aerial.mp4"
            durationInFrames={66}
            zoomFrom={1.16}
            zoomTo={1.3}
            panXFrom={20}
            panXTo={-16}
            panYFrom={-10}
            panYTo={12}
            startFromSec={3.6}
            scrimOpacity={0.52}
          />
          <DataCallout
            kicker="PASO 1 · LAGO DE MARACAIBO"
            target={13512}
            unit="km²"
            secondary="El lago más grande de Venezuela"
            countDurationFrames={34}
            top={SAFE.top + 48}
          />
        </Sequence>

        {/* Cut 2b: 2.5D Real Satellite Flyover over Lake Maracaibo + 280 km³ */}
        <Sequence from={130} durationInFrames={durVol - 130}>
          <MapFlyover
            imageSrc="maps/maracaibo_sat.jpg"
            mapWidth={lm.width}
            mapHeight={lm.height}
            hudLabel="SATÉLITE · LAGO DE MARACAIBO"
            keyframes={[
              { frame: 0, cx: lm.center[0] - 30, cy: lm.center[1] + 40, scale: 1.75, tiltX: 36, yawZ: -6 },
              { frame: Math.round((durVol - 130) * 0.5), cx: lm.center[0] + 10, cy: lm.center[1] + 5, scale: 2.2, tiltX: 22, yawZ: 1 },
              { frame: durVol - 130, cx: lm.center[0], cy: lm.center[1] - 20, scale: 2.55, tiltX: 10, yawZ: 4 },
            ]}
          >
            <path
              d={lm.lakePath}
              fill="rgba(50, 212, 184, 0.22)"
              stroke={BRAND.lime}
              strokeWidth={3.5}
            />
          </MapFlyover>

          <DataCallout
            kicker="VOLUMEN TOTAL DE AGUA"
            target={280}
            unit="km³"
            secondary="280.000.000.000 m³ de agua"
            formula="13.512 km² de superficie · 280 km³ de volumen"
            countDurationFrames={34}
            top={SAFE.top + 66}
          />
        </Sequence>

        <LowerThirdSource source="Fuente: Wikipedia · Lake Maracaibo (dic 2026) · Satélite: Esri World Imagery" />
      </Sequence>

      {/* ================= SCENE 3: ORINOCO FLOW (16.26 - 25.40s) ================= */}
      <Sequence from={F_ORI_START} durationInFrames={durOri}>
        {/* Cut 3a: 2.5D Satellite Flyover of Venezuela tracing the glowing Orinoco */}
        <Sequence from={0} durationInFrames={124}>
          <MapFlyover
            imageSrc="maps/venezuela_sat.jpg"
            mapWidth={ve.width}
            mapHeight={ve.height}
            hudLabel="SATÉLITE · CUENCA DEL ORINOCO"
            keyframes={[
              {
                frame: 0,
                cx: ve.landmarks.orinoco_source[0] - 40,
                cy: ve.landmarks.orinoco_source[1] - 80,
                scale: 1.75,
                tiltX: 34,
                yawZ: -5,
              },
              {
                frame: 124,
                cx: ve.landmarks.ciudad_bolivar[0] + 20,
                cy: ve.landmarks.ciudad_bolivar[1] + 20,
                scale: 2.15,
                tiltX: 24,
                yawZ: 3,
              },
            ]}
          >
            {ve.borderPaths.map((d, i) => (
              <path key={i} d={d} fill="none" stroke="rgba(247,245,238,0.28)" strokeWidth={2.5} />
            ))}
            <RiverTrace
              paths={ve.orinocoPaths}
              tributaryPaths={ve.tributaryPaths}
              startFrame={8}
              endFrame={110}
              strokeWidth={7}
              landmarks={[
                { label: "ORINOCO (2.140 km)", x: ve.landmarks.ciudad_bolivar[0], y: ve.landmarks.ciudad_bolivar[1], appearAt: 34 },
                { label: "DELTA AMACURO", x: ve.landmarks.orinoco_delta[0] - 130, y: ve.landmarks.orinoco_delta[1] - 25, appearAt: 76 },
              ]}
            />
          </MapFlyover>

          <DataCallout
            kicker="PASO 2 · CAUDAL PROMEDIO DEL ORINOCO"
            target={39000}
            unit="m³/s"
            secondary="Promedio histórico (1983–2020)"
            countDurationFrames={42}
            top={SAFE.top + 66}
          />
        </Sequence>

        {/* Cut 3b: Raging Orinoco Delta B-roll + daily km³ formula */}
        <Sequence from={124} durationInFrames={durOri - 124}>
          <BrollShot
            src="broll/graded_orinoco_delta.mp4"
            durationInFrames={durOri - 124}
            zoomFrom={1.0}
            zoomTo={1.1}
            panXFrom={-24}
            panXTo={18}
            scrimOpacity={0.54}
          />
          <DataCallout
            kicker="CAUDAL DIARIO HACIA EL ATLÁNTICO"
            target={3.37}
            decimals={2}
            unit="km³/día"
            formula="39.000 m³/s × 86.400 s = 3,37 km³/día"
            countDurationFrames={30}
            top={SAFE.top + 48}
          />
        </Sequence>

        <LowerThirdSource source="Fuente: Wikipedia · Orinoco River (1983–2020, dic 2026) · Vector: Natural Earth" />
      </Sequence>

      {/* ================= SCENE 4: LAKE WATER FILL (25.40 - 34.38s) ================= */}
      <Sequence from={F_FILL_START} durationInFrames={durFill}>
        {/* Cut 4a: 2.5D Satellite Flight NW from Orinoco across Venezuela to Lake Maracaibo */}
        <Sequence from={0} durationInFrames={76}>
          <MapFlyover
            imageSrc="maps/venezuela_sat.jpg"
            mapWidth={ve.width}
            mapHeight={ve.height}
            hudLabel="VUELO 2.5D · ORINOCO → MARACAIBO"
            keyframes={[
              { frame: 0, cx: ve.landmarks.ciudad_bolivar[0], cy: ve.landmarks.ciudad_bolivar[1], scale: 1.7, tiltX: 30, yawZ: 3 },
              { frame: 76, cx: ve.landmarks.maracaibo_lake[0], cy: ve.landmarks.maracaibo_lake[1], scale: 2.35, tiltX: 26, yawZ: -4 },
            ]}
          >
            {ve.borderPaths.map((d, i) => (
              <path key={i} d={d} fill="none" stroke="rgba(247,245,238,0.28)" strokeWidth={2.5} />
            ))}
            {ve.orinocoPaths.map((d, i) => (
              <path key={i} d={d} fill="none" stroke={BRAND.lime} strokeOpacity={0.75} strokeWidth={5} />
            ))}
            {/* Dashed diversion trajectory arrow */}
            <path
              d={`M ${ve.landmarks.ciudad_bolivar[0]} ${ve.landmarks.ciudad_bolivar[1]} Q ${ve.landmarks.caracas[0]} ${ve.landmarks.caracas[1] + 90} ${ve.landmarks.maracaibo_lake[0]} ${ve.landmarks.maracaibo_lake[1]}`}
              fill="none"
              stroke={BRAND.lime}
              strokeWidth={4.5}
              strokeDasharray="14 10"
            />
            <path d={ve.maracaiboPath} fill="rgba(184,230,46,0.28)" stroke={BRAND.lime} strokeWidth={3} />
          </MapFlyover>
        </Sequence>

        {/* Cut 4b: Rising WaterFill over real Lake Maracaibo satellite polygon + live day counter */}
        <Sequence from={76} durationInFrames={durFill - 76}>
          <MapFlyover
            imageSrc="maps/maracaibo_sat.jpg"
            mapWidth={lm.width}
            mapHeight={lm.height}
            hudLabel="SIMULACIÓN · LLENADO A CAUDAL PROMEDIO"
            keyframes={[
              { frame: 0, cx: lm.center[0], cy: lm.center[1] + 5, scale: 2.08, tiltX: 22, yawZ: -2 },
              { frame: durFill - 76, cx: lm.center[0], cy: lm.center[1] - 10, scale: 2.28, tiltX: 14, yawZ: 2 },
            ]}
          >
            <WaterFill
              lakePath={lm.lakePath}
              bbox={lm.lakeBbox}
              startFrame={6}
              endFrame={F_IMPACT - F_FILL_START - 76}
            />
          </MapFlyover>

          <LakeFillDayHud startFrame={6} endFrame={F_IMPACT - F_FILL_START - 76} impactLocal={F_IMPACT - F_FILL_START - 76} />
          <ImpactShake impactLocal={F_IMPACT - F_FILL_START - 76} />
        </Sequence>

        <LowerThirdSource
          assumptionBadge="SUPUESTO: lago vacío · caudal constante · sin evaporación ni salida al mar"
          source="Cálculo: 280 km³ ÷ 3,37 km³/día ≈ 83 días · Satélite: Esri World Imagery"
        />
      </Sequence>

      {/* ================= SCENE 5: RAIN RANGE / CATATUMBO (34.38 - 48.60s) ================= */}
      <Sequence from={F_RAIN_START} durationInFrames={durRain}>
        <BrollShot
          src="broll/graded_catatumbo_storm.mp4"
          clipDurationSec={7.8}
          durationInFrames={durRain}
          zoomFrom={1.02}
          zoomTo={1.12}
          scrimOpacity={0.54}
        />

        <RangeBarsOverlay
          kicker="PASO 4 · RANGO REAL POR LLUVIAS (1983–2020)"
          headline="El tiempo cambia más de 10 veces"
          bars={[
            { label: "MÁXIMO (85.000 m³/s)", targetDays: 38, pct: 18, startFrame: 97, countDurationFrames: 20 },
            { label: "PROMEDIO (39.000 m³/s)", targetDays: 83, pct: 34, highlight: true, startFrame: 148, countDurationFrames: 20 },
            { label: "MÍNIMO (8.000 m³/s)", targetDays: 405, pct: 100, startFrame: 176, countDurationFrames: 22 },
          ]}
          assumptionNote="Estimación con supuesto: caudal constante, lago vacío, desvío total, sin evaporación ni salida al mar."
          top={SAFE.top + 14}
        />

        <LowerThirdSource source="Fuente: Wikipedia · Orinoco River (1983–2020, dic 2026)" />
      </Sequence>

      {/* ================= SCENE 6: CLOSING (48.60 - 56.48s) ================= */}
      <Sequence from={F_CLOSE_START} durationInFrames={durClose}>
        <BrollShot
          src="broll/graded_venezuela_dusk.mp4"
          durationInFrames={durClose}
          zoomFrom={1.02}
          zoomTo={1.12}
          scrimOpacity={0.56}
        />

        <KineticTitle
          kicker="LA ESCALA DEL AGUA"
          lines={[
            { text: "El lago más grande" },
            { text: "de Venezuela", highlight: true },
            { text: "cabe en menos de" },
            { text: "3 meses del Orinoco.", highlight: true },
          ]}
          fontSize={58}
          top={SAFE.top + 14}
        />

        <ClosingLockup />

        <LowerThirdSource source="Fuentes: Wikipedia (dic 2026) · Esri World Imagery · Natural Earth (CC0)" />
      </Sequence>

      {/* Parallax haze drifting over footage */}
      <ParallaxHaze />

      {/* Transitions across cuts */}
      <TransitionFX cut={46} kind="match" />
      <TransitionFX cut={F_VOL_START} kind="river" />
      <TransitionFX cut={F_VOL_START + 64} kind="match" />
      <TransitionFX cut={F_VOL_START + 130} kind="zoom" />
      <TransitionFX cut={F_ORI_START} kind="river" />
      <TransitionFX cut={F_ORI_START + 124} kind="river" />
      <TransitionFX cut={F_FILL_START} kind="zoom" />
      <TransitionFX cut={F_FILL_START + 76} kind="zoom" />
      <TransitionFX cut={F_RAIN_START} kind="river" />
      <TransitionFX cut={F_CLOSE_START} kind="match" />

      {/* Global WordBoundary-synced documentary captions */}
      <WordCaptions words={allWords} />
    </AbsoluteFill>
  );
};
