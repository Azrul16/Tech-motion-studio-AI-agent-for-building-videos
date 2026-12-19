/* TechMotion Studio V2 - Packet Primitive */
import React from "react";
import { AbsoluteFill, interpolate } from "remotion";

interface PacketProps {
  label: string;
  from: "laptop" | "resolver" | "server" | "router1" | "router2" | "router3";
  to: "laptop" | "resolver" | "server" | "router1" | "router2" | "router3";
  progress: number; // 0 to 1
  visible?: boolean;
  color?: string;
  size?: number;
}

const positions: Record<string, [number, number]> = {
  laptop: [-300, 0],
  resolver: [0, -150],
  server: [300, 0],
  router1: [-100, 100],
  router2: [0, 150],
  router3: [100, 100],
};

export const Packet: React.FC<PacketProps> = ({
  label,
  from,
  to,
  progress,
  visible = true,
  color = "#58a6ff",
  size = 12,
}) => {
  if (!visible || progress <= 0) return null;

  const fromPos = positions[from] || [0, 0];
  const toPos = positions[to] || [0, 0];

  const x = interpolate(progress, [0, 1], [fromPos[0], toPos[0]]);
  const y = interpolate(progress, [0, 1], [fromPos[1], toPos[1]]);

  // Add slight arc to the path
  const arcHeight = 30;
  const arcY = y - Math.sin(progress * Math.PI) * arcHeight;

  // Arrow rotation
  const dx = toPos[0] - fromPos[0];
  const dy = toPos[1] - fromPos[1];
  const angle = Math.atan2(dy, dx) * (180 / Math.PI);

  return (
    <AbsoluteFill
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          position: "absolute",
          left: `calc(50% + ${x}px)`,
          top: `calc(50% + ${arcY}px)`,
          transform: `translate(-50%, -50%) rotate(${angle}deg)`,
          zIndex: 10,
        }}
      >
        {/* Packet body */}
        <div
          style={{
            width: size,
            height: size,
            background: color,
            borderRadius: "2px",
            boxShadow: `0 0 8px ${color}, 0 0 16px ${color}`,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <div
            style={{
              width: size * 0.6,
              height: size * 0.6,
              background: "#0d1117",
              borderRadius: "1px",
            }}
          />
        </div>

        {/* Label */}
        <div
          style={{
            position: "absolute",
            top: -28,
            left: "50%",
            transform: "translateX(-50%) rotate(-${angle}deg)",
            whiteSpace: "nowrap",
            fontSize: 10,
            fontFamily: "'JetBrains Mono', monospace",
            color: "#e6edf3",
            background: "rgba(13, 17, 23, 0.9)",
            padding: "2px 6px",
            borderRadius: 3,
            border: `1px solid ${color}`,
            pointerEvents: "none",
          }}
        >
          {label}
        </div>
      </div>

      {/* Path line */}
      <svg
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          width: "100%",
          height: "100%",
          pointerEvents: "none",
        }}
      >
        <path
          d={`M ${500 + fromPos[0]} ${300 + fromPos[1]} Q ${500 + (fromPos[0] + toPos[0]) / 2} ${300 + (fromPos[1] + toPos[1]) / 2 - arcHeight} ${500 + toPos[0]} ${300 + toPos[1]}`}
          stroke="rgba(88, 166, 255, 0.3)"
          strokeWidth="1"
          fill="none"
          strokeDasharray="5,5"
        />
      </svg>
    </AbsoluteFill>
  );
};