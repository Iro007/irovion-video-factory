import React from "react";
import { staticFile } from "remotion";

export const BrandFonts: React.FC = () => (
  <style>{
    `@font-face {
      font-family: "Plus Jakarta Sans";
      src: url("${staticFile("fonts/PlusJakartaSans.ttf")}") format("truetype");
      font-weight: 100 900;
      font-style: normal;
    }
    @font-face {
      font-family: "IBM Plex Mono";
      src: url("${staticFile("fonts/IBMPlexMono-Regular.ttf")}") format("truetype");
      font-weight: 400;
      font-style: normal;
    }
    @font-face {
      font-family: "IBM Plex Mono";
      src: url("${staticFile("fonts/IBMPlexMono-Bold.ttf")}") format("truetype");
      font-weight: 700;
      font-style: normal;
    }`
  }</style>
);
