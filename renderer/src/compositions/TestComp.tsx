/* TechMotion Studio V2 - Simple Test Composition */
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";

export const TestComp: React.FC = () => {
  const frame = useCurrentFrame();
  const progress = frame / 90; // 0 to 1 over 90 frames

  return (
    <AbsoluteFill
      style={{
        background: "#0d1117",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        color: "#e6edf3",
        fontFamily: "system-ui, sans-serif",
        fontSize: "48px",
        gap: "24px",
      }}
    >
      <div
        style={{
          opacity: interpolate(progress, [0, 0.2], [0, 1]),
          transform: `translateY(${interpolate(progress, [0, 0.2], [50, 0])}px)`,
        }}
      >
        TechMotion Studio V2
      </div>
      <div
        style={{
          opacity: interpolate(progress, [0.2, 0.4], [0, 1]),
          fontSize: "24px",
          color: "#8b949e",
        }}
      >
        Smoke Test - Frame {frame} / 90
      </div>
      <div
        style={{
          width: "400px",
          height: "8px",
          background: "#21262d",
          borderRadius: "4px",
          overflow: "hidden",
          opacity: interpolate(progress, [0.4, 0.6], [0, 1]),
        }}
      >
        <div
          style={{
            width: `${progress * 100}%`,
            height: "100%",
            background: "linear-gradient(90deg, #58a6ff, #a371f7)",
            borderRadius: "4px",
            transition: "width 0.1s linear",
          }}
        />
      </div>
      <div
        style={{
          opacity: interpolate(progress, [0.6, 0.8], [0, 1]),
          fontSize: "18px",
          color: "#58a6ff",
          fontFamily: "'JetBrains Mono', monospace",
        }}
      >
        Bengali Test: টেকমোশন স্টুডিও
      </div>
    </AbsoluteFill>
  );
};