/* TechMotion Studio V2 - Globe Domain System */
import React from "react";
import { AbsoluteFill, interpolate } from "remotion";

interface GlobeProps {
  rotationProgress: number;
  showCables?: boolean;
  showDataCenters?: boolean;
  showPackets?: boolean;
}

export const Globe: React.FC<GlobeProps> = ({
  rotationProgress,
  showCables = false,
  showDataCenters = false,
  showPackets = false,
}) => {
  const radius = 200;
  const rotation = rotationProgress * Math.PI * 2; // Full rotation

  // Major data center locations (simplified)
  const dataCenters = [
    { name: "US-East", lat: 39, lon: -77, region: "North America" },
    { name: "US-West", lat: 37, lon: -122, region: "North America" },
    { name: "EU-West", lat: 51, lon: 0, region: "Europe" },
    { name: "AP-South", lat: 1, lon: 103, region: "Asia Pacific" },
    { name: "AP-Northeast", lat: 35, lon: 139, region: "Asia Pacific" },
    { name: "SA-East", lat: -23, lon: -46, region: "South America" },
  ];

  // Submarine cable paths (simplified great circle arcs)
  const cables = [
    { from: "US-East", to: "EU-West", color: "#58a6ff" },
    { from: "US-West", to: "AP-Northeast", color: "#a371f7" },
    { from: "EU-West", to: "AP-South", color: "#3fb950" },
    { from: "AP-South", to: "AP-Northeast", color: "#d29922" },
    { from: "US-East", to: "SA-East", color: "#f85149" },
  ];

  function project(lat: number, lon: number, rot: number) {
    const latRad = lat * Math.PI / 180;
    const lonRad = (lon + rot * 180 / Math.PI) * Math.PI / 180;

    const x = radius * Math.cos(latRad) * Math.sin(lonRad);
    const y = -radius * Math.sin(latRad);
    const z = radius * Math.cos(latRad) * Math.cos(lonRad);

    // Perspective projection
    const focalLength = 500;
    const scale = focalLength / (focalLength + z);

    return { x: x * scale, y: y * scale, z, scale, visible: z > -radius * 0.9 };
  }

  return (
    <AbsoluteFill style={{ display: "flex", alignItems: "center", justifyContent: "center", position: "relative" }}>
      {/* Globe sphere */}
      <svg width={radius * 2 + 40} height={radius * 2 + 40} style={{ position: "relative", zIndex: 1 }}>
        {/* Globe outline */}
        <circle
          cx={radius + 20}
          cy={radius + 20}
          r={radius}
          fill="none"
          stroke="#30363d"
          strokeWidth={2}
        />

        {/* Globe shading */}
        <circle
          cx={radius + 20}
          cy={radius + 20}
          r={radius * 0.95}
          fill="url(#globeGradient)"
        >
          <animate
            attributeName="cx"
            values={`${radius + 20};${radius + 20 + radius * 0.1};${radius + 20}`}
            dur="10s"
            repeatCount="indefinite"
          />
        </circle>

        <defs>
          <radialGradient id="globeGradient" cx="40%" cy="40%" r="60%">
            <stop offset="0%" stopColor="#161b22" />
            <stop offset="70%" stopColor="#0d1117" />
            <stop offset="100%" stopColor="#0d1117" />
          </radialGradient>
        </defs>

        {/* Grid lines - latitude */}
        {[ -60, -30, 0, 30, 60 ].map(lat => {
          const points = Array.from({ length: 36 }, (_, i) => {
            const lon = i * 10;
            const p = project(lat, lon, rotationProgress * 360);
            return `${radius + 20 + p.x},${radius + 20 + p.y}`;
          }).join(" ");

          return (
            <polygon
              key={lat}
              points={points}
              fill="none"
              stroke="#21262d"
              strokeWidth={0.5}
              opacity={0.5}
            />
          );
        })}

        {/* Grid lines - longitude */}
        {Array.from({ length: 12 }, (_, i) => {
          const lon = i * 30;
          const points = Array.from({ length: 18 }, (_, j) => {
            const lat = -90 + j * 10;
            const p = project(lat, lon, rotationProgress * 360);
            return `${radius + 20 + p.x},${radius + 20 + p.y}`;
          }).join(" ");

          return (
            <polygon
              key={lon}
              points={points}
              fill="none"
              stroke="#21262d"
              strokeWidth={0.5}
              opacity={0.5}
            />
          );
        })}

        {/* Cables */}
        {showCables && cables.map(cable => {
          const fromDC = dataCenters.find(dc => dc.name === cable.from)!;
          const toDC = dataCenters.find(dc => dc.name === cable.to)!;
          const fromP = project(fromDC.lat, fromDC.lon, rotationProgress * 360);
          const toP = project(toDC.lat, toDC.lon, rotationProgress * 360);

          if (!fromP.visible || !toP.visible) return null;

          // Great circle arc approximation
          const midLat = (fromDC.lat + toDC.lat) / 2;
          const midLon = (fromDC.lon + toDC.lon) / 2;
          const midP = project(midLat, midLon, rotationProgress * 360);

          return (
            <path
              key={cable.from + "-" + cable.to}
              d={`M ${radius + 20 + fromP.x} ${radius + 20 + fromP.y} Q ${radius + 20 + midP.x} ${radius + 20 + midP.y} ${radius + 20 + toP.x} ${radius + 20 + toP.y}`}
              stroke={cable.color}
              strokeWidth={2}
              fill="none"
              opacity={0.6}
              strokeDasharray="8,4"
            />
          );
        })}

        {/* Data centers */}
        {showDataCenters && dataCenters.map(dc => {
          const p = project(dc.lat, dc.lon, rotationProgress * 360);
          if (!p.visible) return null;

          return (
            <g key={dc.name} transform={`translate(${radius + 20 + p.x}, ${radius + 20 + p.y}) scale(${p.scale})`}>
              <circle
                r={6 / p.scale}
                fill="#58a6ff"
                stroke="#0d1117"
                strokeWidth={2 / p.scale}
              >
                <animate
                  attributeName="r"
                  values="4;8;4"
                  dur="2s"
                  repeatCount="indefinite"
                />
              </circle>
              <text
                x={0}
                y={-12 / p.scale}
                textAnchor="middle"
                fontSize={10 / p.scale}
                fill="#e6edf3"
                fontFamily="'JetBrains Mono', monospace"
              >
                {dc.name}
              </text>
            </g>
          );
        })}

        {/* Packets on cables */}
        {showPackets && cables.map((cable, ci) => {
          const fromDC = dataCenters.find(dc => dc.name === cable.from)!;
          const toDC = dataCenters.find(dc => dc.name === cable.to)!;
          const fromP = project(fromDC.lat, fromDC.lon, rotationProgress * 360);
          const toP = project(toDC.lat, toDC.lon, rotationProgress * 360);
          const midLat = (fromDC.lat + toDC.lat) / 2;
          const midLon = (fromDC.lon + toDC.lon) / 2;
          const midP = project(midLat, midLon, rotationProgress * 360);

          if (!fromP.visible || !toP.visible) return null;

          const packetProgress = (rotationProgress * 2 + ci * 0.3) % 1;

          // Quadratic bezier point
          const tx = fromP.x + (1 - packetProgress) * (midP.x - fromP.x) + packetProgress * (toP.x - midP.x);
          const ty = fromP.y + (1 - packetProgress) * (midP.y - fromP.y) + packetProgress * (toP.y - midP.y);

          return (
            <circle
              key={`packet-${ci}`}
              cx={radius + 20 + tx}
              cy={radius + 20 + ty}
              r={4}
              fill={cable.color}
            >
              <animate
                attributeName="r"
                values="3;6;3"
                dur="0.5s"
                repeatCount="indefinite"
              />
            </circle>
          );
        })}
      </svg>

      {/* Legend */}
      <div
        style={{
          position: "absolute",
          bottom: 20,
          left: "50%",
          transform: "translateX(-50%)",
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          gap: "16px 24px",
          fontSize: 11,
          fontFamily: "'JetBrains Mono', monospace",
          color: "#8b949e",
          maxWidth: "800px",
        }}
      >
        {showDataCenters && (
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <div style={{ width: 10, height: 10, borderRadius: "50%", background: "#58a6ff", animation: "pulse 2s infinite" }} />
            <span>Data Centers</span>
          </div>
        )}
        {showCables && cables.map(cable => (
          <div key={cable.from} style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <div style={{ width: 20, height: 3, background: cable.color, borderRadius: 1.5, opacity: 0.6 }} />
            <span>{cable.from} ↔ {cable.to}</span>
          </div>
        ))}
        {showPackets && (
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <div style={{ width: 8, height: 8, borderRadius: "50%", background: "#58a6ff", animation: "pulse 0.5s infinite" }} />
            <span>Data Packets</span>
          </div>
        )}
      </div>

      {/* Info panel */}
      <div
        style={{
          position: "absolute",
          top: 20,
          left: 20,
          background: "rgba(13, 17, 23, 0.9)",
          border: "1px solid #30363d",
          borderRadius: 8,
          padding: "12px 16px",
          fontFamily: "'JetBrains Mono', monospace",
          fontSize: 12,
          color: "#e6edf3",
        }}
      >
        <div style={{ color: "#58a6ff", marginBottom: 8 }}>Global Network Infrastructure</div>
        <div style={{ color: "#8b949e", fontSize: 11 }}>
          Rotation: {(rotationProgress * 360).toFixed(0)}°
        </div>
        <div style={{ color: "#8b949e", fontSize: 11 }}>
          Data Centers: {dataCenters.length}
        </div>
        <div style={{ color: "#8b949e", fontSize: 11 }}>
          Cable Routes: {cables.length}
        </div>
      </div>

      <style jsx>{`
        @keyframes pulse {
          0%, 100% { opacity: 1; transform: scale(1); }
          50% { opacity: 0.5; transform: scale(1.2); }
        }
      `}</style>
    </AbsoluteFill>
  );
};