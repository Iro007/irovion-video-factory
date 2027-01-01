import React from "react";
import { AbsoluteFill } from "remotion";
import { BrandFonts } from "../Fonts";
import { KineticTitle } from "../components/KineticTitle";
import { LowerThirdSource } from "../components/LowerThirdSource";
import { BRAND, SAFE } from "../theme";

/** Compile/smoke still: brand type and overlays only. No B-roll, maps, lockup, or audio. */
export const BrandStill: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: BRAND.forest }}>
      <BrandFonts />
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
    </AbsoluteFill>
  );
};
