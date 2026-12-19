/* TechMotion Studio V2 - Network Topology Domain System */
import React from "react";
import { AbsoluteFill, interpolate } from "remotion";
import { Packet } from "../primitives/Packet";
import { ServerRack } from "../primitives/ServerRack";

interface NetworkTopologyProps {
  progress: number;
  showPackets?: boolean;
  showFiberCrossSection?: boolean;
}

export const NetworkTopology: React.FC<NetworkTopologyProps> = ({
  progress,
  showPackets = false,
  showFiberCrossSection = false,
}) => {
  // Network nodes
  const nodes = [
    { id: "client", label: "Client", x: -350, y: 0, type: "laptop" },
    { id: "router1", label: "ISP Edge", x: -150, y: -100, type: "router" },
    { id: "router2", label: "Core Router", x: 0, y: -150, type: "router" },
    { id: "router3", label: "IXP", x: 150, y: -100, type: "router" },
    { id: "server", label: "Origin Server", x: 350, y: 0, type: "server" },
  ];

  const links = [
    { from: "client", to: "router1" },
    { from: "router1", to: "router2" },
    { from: "router2", to: "router3" },
    { from: "router3", to: "server" },
  ];

  // Packet progress for each hop
  const hopProgress = [
    interpolate(progress, [0, 0.25], [0, 1]),
    interpolate(progress, [0.25, 0.5], [0, 1]),
    interpolate(progress, [0.5, 0.75], [0, 1]),
    interpolate(progress, [0.75, 1], [0, 1]),
  ];

  const returnProgress = interpolate(progress, [0.5, 1], [0, 1]);

  return (
    <AbsoluteFill style={{ display: "flex", alignItems: "center", justifyContent: "center", position: "relative" }}>
      {/* Fiber cross-section view */}
      {showFiberCrossSection && progress > 0.6 && (
        <FiberCrossSection progress={interpolate(progress, [0.6, 1], [0, 1])} />
      )}

      {/* Network diagram */}
      <div
        style={{
          position: "relative",
          width: 900,
          height: 400,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        {/* Links */}
        <svg style={{ position: "absolute", width: "100%", height: "100%", pointerEvents: "none" }}>
          {links.map((link, i) => {
            const fromNode = nodes.find(n => n.id === link.from)!;
            const toNode = nodes.find(n => n.id === link.to)!;
            const linkProgress = Math.min(hopProgress[i], 1);

            return (
              <g key={link.from + "-" + link.to}>
                {/* Link line */}
                <path
                  d={`M ${500 + fromNode.x} ${200 + fromNode.y} L ${500 + toNode.x} ${200 + toNode.y}`}
                  stroke="#30363d"
                  strokeWidth={2}
                  fill="none"
                />
                {/* Active link highlight */}
                {linkProgress > 0 && (
                  <path
                    d={`M ${500 + fromNode.x} ${200 + fromNode.y} L ${500 + toNode.x} ${200 + toNode.y}`}
                    stroke="#58a6ff"
                    strokeWidth={3}
                    fill="none"
                    strokeDasharray={linkProgress * 1000}
                    strokeDashoffset={linkProgress * 1000 - 1000}
                    style={{
                      animation: `dash 1s linear infinite`,
                    }}
                  />
                )}
                {/* Direction arrow */}
                {linkProgress > 0.5 && (
                  <polygon
                    points={`${500 + (fromNode.x + toNode.x) / 2 - 6},${200 + (fromNode.y + toNode.y) / 2 - 4} ${500 + (fromNode.x + toNode.x) / 2},${200 + (fromNode.y + toNode.y) / 2 + 4} ${500 + (fromNode.x + toNode.x) / 2 + 6},${200 + (fromNode.y + toNode.y) / 2 - 4}`}
                    fill="#58a6ff"
                    opacity={interpolate(linkProgress, [0.5, 1], [0, 1])}
                  />
                )}
              </g>
            );
          })}

          {/* Return path */}
          {returnProgress > 0 && links.slice().reverse().map((link, i) => {
            const fromNode = nodes.find(n => n.id === link.to)!;
            const toNode = nodes.find(n => n.id === link.from)!;

            return (
              <path
                key={`return-${link.from}-${link.to}`}
                d={`M ${500 + fromNode.x} ${200 + fromNode.y} L ${500 + toNode.x} ${200 + toNode.y}`}
                stroke="#3fb950"
                strokeWidth={2}
                fill="none"
                strokeDasharray={returnProgress * 1000}
                strokeDashoffset={returnProgress * 1000 - 1000}
                opacity={interpolate(returnProgress, [0, 0.2], [0, 1])}
              />
            );
          })}
        </svg>

        {/* Nodes */}
        {nodes.map(node => (
          <NetworkNode
            key={node.id}
            node={node}
            active={hopProgress.some((p, i) => {
              const link = links[i];
              return link && (link.from === node.id || link.to === node.id) && p > 0 && p < 1;
            })}
          />
        ))}

        {/* Packets */}
        {showPackets && hopProgress.map((p, i) => (
          p > 0 && p < 1 && (
            <Packet
              key={`packet-${i}`}
              label={i === 0 ? "SYN" : i === 1 ? "SYN" : i === 2 ? "SYN" : "HTTP GET"}
              from={links[i].from as any}
              to={links[i].to as any}
              progress={p}
              color="#58a6ff"
            />
          )
        ))}

        {/* Return packets */}
        {showPackets && returnProgress > 0.2 && returnProgress < 1 && (
          <Packet
            label="HTTP Response"
            from="server"
            to="router3"
            progress={returnProgress}
            color="#3fb950"
          />
        )}
      </div>

      {/* Legend */}
      <div
        style={{
          position: "absolute",
          bottom: 20,
          left: "50%",
          transform: "translateX(-50%)",
          display: "flex",
          gap: 24,
          fontSize: 11,
          fontFamily: "'JetBrains Mono', monospace",
          color: "#8b949e",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <div style={{ width: 12, height: 3, background: "#30363d", borderRadius: 1.5 }} />
          <span>Inactive Link</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <div style={{ width: 12, height: 3, background: "#58a6ff", borderRadius: 1.5 }} />
          <span>Active (Request)</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <div style={{ width: 12, height: 3, background: "#3fb950", borderRadius: 1.5 }} />
          <span>Return (Response)</span>
        </div>
      </div>

      <style jsx>{`
        @keyframes dash {
          to { stroke-dashoffset: 0; }
        }
      `}</style>
    </AbsoluteFill>
  );
};

const NetworkNode: React.FC<{ node: any; active: boolean }> = ({ node, active }) => {
  const colors: Record<string, string> = {
    laptop: "#58a6ff",
    router: "#a371f7",
    server: "#3fb950",
  };

  const icons: Record<string, string> = {
    laptop: "💻",
    router: "🔀",
    server: "🖥️",
  };

  return (
    <div
      style={{
        position: "absolute",
        left: `calc(50% + ${node.x}px)`,
        top: `calc(50% + ${node.y}px)`,
        transform: "translate(-50%, -50%)",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 4,
        zIndex: 10,
      }}
    >
      <div
        style={{
          width: 50,
          height: 50,
          borderRadius: "50%",
          background: active ? colors[node.type] : "#21262d",
          border: `2px solid ${active ? colors[node.type] : "#30363d"}`,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontSize: 24,
          boxShadow: active ? `0 0 16px ${colors[node.type]}` : "none",
          animation: active ? "pulse 1s infinite" : "none",
        }}
      >
        {icons[node.type]}
      </div>
      <div
        style={{
          fontSize: 11,
          fontFamily: "'JetBrains Mono', monospace",
          color: "#e6edf3",
          whiteSpace: "nowrap",
          textAlign: "center",
        }}
      >
        {node.label}
      </div>
    </div>
  );
};

const FiberCrossSection: React.FC<{ progress: number }> = ({ progress }) => {
  return (
    <div
      style={{
        position: "absolute",
        right: 20,
        top: "50%",
        transform: "translateY(-50%)",
        width: 200,
        height: 200,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        opacity: progress,
      }}
    >
      <svg width="200" height="200">
        {/* Outer cladding */}
        <circle cx="100" cy="100" r="90" fill="#161b22" stroke="#30363d" strokeWidth="2" />
        {/* Buffer */}
        <circle cx="100" cy="100" r="70" fill="#0d1117" stroke="#21262d" strokeWidth="1" />
        {/* Strength members */}
        {[0, 90, 180, 270].map(angle => (
          <circle
            key={angle}
            cx={100 + 50 * Math.cos(angle * Math.PI / 180)}
            cy={100 + 50 * Math.sin(angle * Math.PI / 180)}
            r="8"
            fill="#30363d"
          />
        ))}
        {/* Core - with light signal */}
        <circle
          cx="100"
          cy="100"
          r="25"
          fill={`rgba(88, 166, 255, ${0.3 + 0.5 * progress})`}
          stroke="#58a6ff"
          strokeWidth={2}
        >
          <animate
            attributeName="r"
            values="25;30;25"
            dur="0.5s"
            repeatCount="indefinite"
          />
        </circle>
        {/* Light pulses */}
        {[0, 0.33, 0.66].map(offset => (
          <circle
            key={offset}
            cx="100"
            cy="100"
            r={25 + progress * 65}
            fill="none"
            stroke="#58a6ff"
            strokeWidth={2}
            opacity={1 - progress}
          >
            <animate
              attributeName="r"
              values="25;90"
              attributeName="opacity"
              values="0.8;0"
              dur="1s"
              begin={`${offset}s`}
              repeatCount="indefinite"
            />
          </circle>
        ))}
      </svg>

      <div
        style={{
          position: "absolute",
          bottom: -40,
          left: 0,
          right: 0,
          textAlign: "center",
          fontSize: 11,
          fontFamily: "'JetBrains Mono', monospace",
          color: "#8b949e",
        }}
      >
        Optical Fiber Cross-Section
      </div>
    </div>
  );
};