/* TechMotion Studio V2 - Server Rack Primitive */
import React from "react";
import { AbsoluteFill, interpolate } from "remotion";

interface ServerRackProps {
  label: string;
  showActivity?: boolean;
  activityProgress?: number;
  scale?: number;
  slots?: number;
}

export const ServerRack: React.FC<ServerRackProps> = ({
  label,
  showActivity = false,
  activityProgress = 0,
  scale = 1,
  slots = 8,
}) => {
  const width = 120 * scale;
  const height = 400 * scale;
  const slotHeight = height / slots;

  return (
    <AbsoluteFill
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 16 * scale,
      }}
    >
      {/* Label */}
      <div
        style={{
          fontSize: 12 * scale,
          fontFamily: "'JetBrains Mono', monospace",
          color: "#8b949e",
          textAlign: "center",
          whiteSpace: "nowrap",
        }}
      >
        {label}
      </div>

      {/* Rack */}
      <div
        style={{
          width: width,
          height: height,
          background: "linear-gradient(180deg, #0d1117 0%, #161b22 100%)",
          border: `${2 * scale}px solid #30363d`,
          borderRadius: `${8 * scale}px`,
          boxShadow: `
            0 0 0 ${1 * scale}px #21262d,
            0 ${10 * scale}px ${30 * scale}px rgba(0,0,0,0.5),
            inset 0 0 ${20 * scale}px rgba(0,0,0,0.3)
          `,
          position: "relative",
          overflow: "hidden",
        }}
      >
        {/* Slots */}
        {Array.from({ length: slots }, (_, i) => (
          <div
            key={i}
            style={{
              width: "100%",
              height: slotHeight,
              borderBottom: `${1 * scale}px solid #21262d`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              position: "relative",
            }}
          >
            {/* Server blade */}
            <div
              style={{
                width: "85%",
                height: "70%",
                background: "linear-gradient(180deg, #21262d 0%, #161b22 100%)",
                borderRadius: `${4 * scale}px`,
                border: `${1 * scale}px solid #30363d`,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                gap: 8 * scale,
                position: "relative",
              }}
            >
              {/* LED indicators */}
              <div style={{ display: "flex", flexDirection: "column", gap: 4 * scale }}>
                {[0, 1, 2].map((led) => (
                  <div
                    key={led}
                    style={{
                      width: 8 * scale,
                      height: 8 * scale,
                      borderRadius: "50%",
                      background: led === 0
                        ? (showActivity && activityProgress > 0.2 ? "#58a6ff" : "#30363d")
                        : led === 1
                        ? (showActivity && activityProgress > 0.5 ? "#3fb950" : "#30363d")
                        : (showActivity && activityProgress > 0.8 ? "#d29922" : "#30363d"),
                      boxShadow: showActivity && activityProgress > 0.2 + led * 0.2
                        ? `0 0 8px ${led === 0 ? "#58a6ff" : led === 1 ? "#3fb950" : "#d29922"}`
                        : "none",
                      transition: "all 0.2s",
                    }}
                  />
                ))}
              </div>

              {/* Port indicators */}
              <div style={{ display: "flex", gap: 4 * scale }}>
                {[0, 1, 2, 3].map((port) => (
                  <div
                    key={port}
                    style={{
                      width: 6 * scale,
                      height: 6 * scale,
                      borderRadius: "50%",
                      background: showActivity && activityProgress > 0.3 + port * 0.1
                        ? "#58a6ff"
                        : "#30363d",
                      boxShadow: showActivity && activityProgress > 0.3 + port * 0.1
                        ? `0 0 6px #58a6ff`
                        : "none",
                    }}
                  />
                ))}
              </div>
            </div>

            {/* Activity pulse */}
            {showActivity && activityProgress > (i / slots) && activityProgress < ((i + 1) / slots) && (
              <div
                style={{
                  position: "absolute",
                  top: 0,
                  left: 0,
                  right: 0,
                  bottom: 0,
                  background: "rgba(88, 166, 255, 0.1)",
                  animation: "pulse 0.5s ease-out",
                }}
              />
            )}
          </div>
        ))}

        {/* Side handles */}
        <div
          style={{
            position: "absolute",
            left: -8 * scale,
            top: "20%",
            bottom: "20%",
            width: 6 * scale,
            background: "#30363d",
            borderRadius: `${4 * scale}px 0 0 ${4 * scale}px`,
          }}
        />
        <div
          style={{
            position: "absolute",
            right: -8 * scale,
            top: "20%",
            bottom: "20%",
            width: 6 * scale,
            background: "#30363d",
            borderRadius: `0 ${4 * scale}px ${4 * scale}px 0`,
          }}
        />
      </div>

      <style jsx>{`
        @keyframes pulse {
          0% { opacity: 0; }
          50% { opacity: 1; }
          100% { opacity: 0; }
        }
      `}</style>
    </AbsoluteFill>
  );
};