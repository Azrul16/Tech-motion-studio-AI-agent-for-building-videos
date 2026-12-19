/* TechMotion Studio V2 - Neural Network Primitive */
import React from "react";
import { AbsoluteFill, interpolate } from "remotion";

interface NeuralNetworkProps {
  layers: { neurons: number; label?: string; color?: string }[];
  connections?: { from: number; to: number; weight?: number }[];
  highlightLayer?: number;
  highlightNeuron?: number;
  progress?: number;
  showWeights?: boolean;
  width?: number;
  height?: number;
}

export const NeuralNetwork: React.FC<NeuralNetworkProps> = ({
  layers = [
    { neurons: 4, label: "Input", color: "#58a6ff" },
    { neurons: 6, label: "Hidden", color: "#a371f7" },
    { neurons: 3, label: "Output", color: "#3fb950" },
  ],
  connections = [],
  highlightLayer = -1,
  highlightNeuron = -1,
  progress = 1,
  showWeights = false,
  width = 600,
  height = 400,
}) => {
  const layerCount = layers.length;
  const maxNeurons = Math.max(...layers.map(l => l.neurons));
  const layerSpacing = width / (layerCount + 1);
  const neuronRadius = Math.min(16, height / (maxNeurons * 2.5));

  // Generate default connections if none provided
  const conns = connections.length > 0 ? connections : [];
  if (conns.length === 0 && layerCount > 1) {
    for (let i = 0; i < layerCount - 1; i++) {
      for (let j = 0; j < layers[i].neurons; j++) {
        for (let k = 0; k < layers[i + 1].neurons; k++) {
          conns.push({ from: i, to: i + 1, fromNeuron: j, toNeuron: k, weight: Math.random() });
        }
      }
    }
  }

  return (
    <AbsoluteFill
      style={{
        width,
        height,
        background: "#0d1117",
        border: "1px solid #30363d",
        borderRadius: 8,
        padding: 20,
        position: "relative",
        fontFamily: "'JetBrains Mono', monospace",
      }}
    >
      {/* Connections */}
      <svg
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: "100%",
          height: "100%",
          pointerEvents: "none",
          zIndex: 1,
        }}
      >
        {conns.map((conn, idx) => {
          const fromLayer = layers[conn.from];
          const toLayer = layers[conn.to];
          const fromIdx = conn.fromNeuron ?? 0;
          const toIdx = conn.toNeuron ?? 0;

          const x1 = layerSpacing * (conn.from + 1);
          const y1 = (height - 40) / 2 + (fromIdx - (fromLayer.neurons - 1) / 2) * (height - 40) / Math.max(fromLayer.neurons, 1);
          const x2 = layerSpacing * (conn.to + 1);
          const y2 = (height - 40) / 2 + (toIdx - (toLayer.neurons - 1) / 2) * (height - 40) / Math.max(toLayer.neurons, 1);

          const weight = conn.weight ?? 0.5;
          const opacity = weight * 0.3 * progress;
          const color = weight > 0 ? "#58a6ff" : "#f85149";

          // Only show connections up to progress
          const connProgress = progress * conns.length;
          if (idx >= connProgress) return null;

          return (
            <line
              key={idx}
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
              stroke={color}
              strokeWidth={Math.max(0.5, weight * 2)}
              opacity={opacity}
              strokeDasharray={weight < 0 ? "4,2" : "none"}
            />
          );
        })}
      </svg>

      {/* Layers */}
      {layers.map((layer, layerIdx) => {
        const x = layerSpacing * (layerIdx + 1);
        const centerY = (height - 40) / 2;
        const spacing = maxNeurons > 1 ? (height - 80) / (maxNeurons - 1) : 0;
        const startY = centerY - (layer.neurons - 1) * spacing / 2;

        const isHighlighted = layerIdx === highlightLayer;
        const layerColor = layer.color || "#58a6ff";

        return (
          <div
            key={layerIdx}
            style={{
              position: "absolute",
              left: x,
              top: 20,
              transform: "translateX(-50%)",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: spacing,
              paddingTop: startY,
              opacity: progress > layerIdx / layerCount ? 1 : 0,
              transform: `translateX(-50%) ${progress < layerIdx / layerCount ? 'translateX(20px)' : ''}`,
              transition: "opacity 0.5s, transform 0.5s",
            }}
          >
            {/* Layer label */}
            {layer.label && (
              <div
                style={{
                  position: "absolute",
                  bottom: -30,
                  left: "50%",
                  transform: "translateX(-50%)",
                  fontSize: 11,
                  color: layerColor,
                  fontWeight: 600,
                  whiteSpace: "nowrap",
                }}
              >
                {layer.label} ({layer.neurons})
              </div>
            )}

            {/* Neurons */}
            {Array.from({ length: layer.neurons }, (_, neuronIdx) => {
              const isNeuronHighlighted = isHighlighted && neuronIdx === highlightNeuron;
              const neuronProgress = progress * layer.neurons;

              return (
                <div
                  key={neuronIdx}
                  style={{
                    width: neuronRadius * 2,
                    height: neuronRadius * 2,
                    borderRadius: "50%",
                    background: isNeuronHighlighted
                      ? `radial-gradient(circle at 30% 30%, ${layerColor}, ${layerColor}dd)`
                      : layerColor,
                    border: isNeuronHighlighted ? "2px solid #fff" : "none",
                    boxShadow: isNeuronHighlighted
                      ? `0 0 16px ${layerColor}, 0 0 32px ${layerColor}`
                      : `0 0 8px ${layerColor}88`,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 9,
                    color: "#0d1117",
                    fontWeight: "bold",
                    opacity: neuronIdx < neuronProgress ? 1 : 0,
                    transform: `scale(${neuronIdx < neuronProgress ? 1 : 0})`,
                    transition: "opacity 0.3s, transform 0.3s",
                    transitionDelay: `${neuronIdx * 50}ms`,
                  }}
                >
                  {showWeights && neuronIdx < 3 && (
                    <span style={{ opacity: 0.7 }}>w</span>
                  )}
                </div>
              );
            })}
          </div>
        );
      })}

      {/* Activation flow animation */}
      {progress > 0 && progress < 1 && (
        <svg
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            width: "100%",
            height: "100%",
            pointerEvents: "none",
            zIndex: 10,
          }}
        >
          {Array.from({ length: 5 }).map((_, i) => {
            const layerIdx = Math.floor(i / 2) % (layerCount - 1);
            const fromLayer = layers[layerIdx];
            const toLayer = layers[layerIdx + 1];

            const x1 = layerSpacing * (layerIdx + 1);
            const x2 = layerSpacing * (layerIdx + 2);

            // Random neurons for visual flow
            const fromNeuron = Math.floor(Math.random() * fromLayer.neurons);
            const toNeuron = Math.floor(Math.random() * toLayer.neurons);

            const y1 = centerY + (fromNeuron - (fromLayer.neurons - 1) / 2) * spacing;
            const y2 = centerY + (toNeuron - (toLayer.neurons - 1) / 2) * spacing;

            const animProgress = (progress + i * 0.15) % 1;

            return (
              <circle
                key={i}
                cx={interpolate(animProgress, [0, 1], [x1, x2])}
                cy={interpolate(animProgress, [0, 1], [y1, y2])}
                r={4}
                fill={fromLayer.color || "#58a6ff"}
                opacity={animProgress < 0.5 ? animProgress * 2 : (1 - animProgress) * 2}
              >
                <animate
                  attributeName="cx"
                  from={x1}
                  to={x2}
                  dur="1s"
                  repeatCount="indefinite"
                  begin={`${i * 0.2}s`}
                />
                <animate
                  attributeName="cy"
                  from={y1}
                  to={y2}
                  dur="1s"
                  repeatCount="indefinite"
                  begin={`${i * 0.2}s`}
                />
              </circle>
            );
          })}
        </svg>
      )}

      {/* Info panel */}
      <div
        style={{
          position: "absolute",
          bottom: 12,
          left: 12,
          right: 12,
          display: "flex",
          justifyContent: "space-between",
          fontSize: 10,
          color: "#8b949e",
          borderTop: "1px solid #30363d",
          paddingTop: 8,
        }}
      >
        <span>Layers: {layerCount}</span>
        <span>Total Neurons: {layers.reduce((sum, l) => sum + l.neurons, 0)}</span>
        <span>Connections: {conns.length}</span>
        <span>Progress: {(progress * 100).toFixed(0)}%</span>
      </div>
    </AbsoluteFill>
  );
};

// Helper constants
const centerY = 0;
const spacing = 0;