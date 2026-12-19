/* TechMotion Studio V2 - Data Chart Primitive */
import React from "react";
import { AbsoluteFill, interpolate } from "remotion";

interface DataChartProps {
  type: "bar" | "line" | "area";
  data: { label: string; value: number; color?: string }[];
  title?: string;
  xLabel?: string;
  yLabel?: string;
  animateProgress?: number;
  width?: number;
  height?: number;
  showGrid?: boolean;
  showLabels?: boolean;
}

export const DataChart: React.FC<DataChartProps> = ({
  type = "bar",
  data,
  title,
  xLabel,
  yLabel,
  animateProgress = 1,
  width = 600,
  height = 350,
  showGrid = true,
  showLabels = true,
}) => {
  const maxValue = Math.max(...data.map(d => d.value));
  const padding = { top: 40, right: 40, bottom: 60, left: 70 };
  const chartWidth = width - padding.left - padding.right;
  const chartHeight = height - padding.top - padding.bottom;
  const barWidth = chartWidth / data.length * 0.7;

  return (
    <AbsoluteFill
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        background: "#0d1117",
        border: "1px solid #30363d",
        borderRadius: 8,
        padding: 16,
        fontFamily: "'JetBrains Mono', monospace",
        color: "#e6edf3",
        width: width + 32,
      }}
    >
      {title && (
        <div style={{ marginBottom: 16, fontSize: 16, fontWeight: 600, color: "#58a6ff" }}>
          {title}
        </div>
      )}

      <div
        style={{
          width: chartWidth,
          height: chartHeight,
          position: "relative",
        }}
      >
        {/* Grid lines */}
        {showGrid && (
          <svg width={chartWidth} height={chartHeight} style={{ position: "absolute", top: 0, left: 0 }}>
            {[0, 0.25, 0.5, 0.75, 1].map(frac => (
              <line
                key={frac}
                x1={0}
                y1={chartHeight * (1 - frac)}
                x2={chartWidth}
                y2={chartHeight * (1 - frac)}
                stroke="#21262d"
                strokeWidth={1}
              />
            ))}
            <line
              x1={0}
              y1={chartHeight}
              x2={chartWidth}
              y2={chartHeight}
              stroke="#30363d"
              strokeWidth={2}
            />
          </svg>
        )}

        {/* Y-axis labels */}
        {showLabels && (
          <div
            style={{
              position: "absolute",
              left: -70,
              top: 0,
              height: chartHeight,
              display: "flex",
              flexDirection: "column",
              justifyContent: "space-between",
              fontSize: 10,
              color: "#8b949e",
            }}
          >
            {[1, 0.75, 0.5, 0.25, 0].map(frac => (
              <div key={frac} style={{ height: "20%" }}>
                {(maxValue * frac).toFixed(0)}
              </div>
            ))}
          </div>
        )}

        {/* Chart content */}
        <svg width={chartWidth} height={chartHeight} style={{ position: "absolute", top: 0, left: 0 }}>
          {type === "bar" && data.map((d, i) => {
            const x = (chartWidth / data.length) * i + (chartWidth / data.length - barWidth) / 2;
            const barHeight = (d.value / maxValue) * chartHeight * animateProgress;
            const y = chartHeight - barHeight;

            return (
              <g key={d.label}>
                <rect
                  x={x}
                  y={y}
                  width={barWidth}
                  height={barHeight}
                  fill={d.color || "#58a6ff"}
                  rx={2}
                  style={{
                    opacity: animateProgress > 0 ? 1 : 0,
                    transform: `translateY(${chartHeight * (1 - animateProgress)}px)`,
                    transition: "transform 0.5s cubic-bezier(0.4, 0, 0.2, 1), opacity 0.3s",
                  }}
                />
                {showLabels && (
                  <text
                    x={x + barWidth / 2}
                    y={chartHeight + 20}
                    textAnchor="middle"
                    fontSize={10}
                    fill="#8b949e"
                    style={{ opacity: animateProgress }}
                  >
                    {d.label}
                  </text>
                )}
                {showLabels && barHeight > 20 && (
                  <text
                    x={x + barWidth / 2}
                    y={y - 5}
                    textAnchor="middle"
                    fontSize={10}
                    fill="#e6edf3"
                    fontWeight="bold"
                    style={{ opacity: animateProgress }}
                  >
                    {d.value}
                  </text>
                )}
              </g>
            );
          })}

          {type === "line" && (
            <g>
              {/* Area */}
              <path
                d={[
                  `M 0 ${chartHeight}`,
                  ...data.map((d, i) => {
                    const x = (chartWidth / (data.length - 1)) * i;
                    const y = chartHeight - (d.value / maxValue) * chartHeight * animateProgress;
                    return `${i === 0 ? "L" : "L"} ${x} ${y}`;
                  }),
                  `L ${chartWidth} ${chartHeight} Z`,
                ].join(" ")}
                fill="rgba(88, 166, 255, 0.1)"
              />
              {/* Line */}
              <path
                d={data.map((d, i) => {
                  const x = (chartWidth / (data.length - 1)) * i;
                  const y = chartHeight - (d.value / maxValue) * chartHeight * animateProgress;
                  return `${i === 0 ? "M" : "L"} ${x} ${y}`;
                }).join(" ")}
                stroke="#58a6ff"
                strokeWidth={3}
                fill="none"
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeDasharray={animateProgress * 1000}
                strokeDashoffset={animateProgress * 1000 - 1000}
                style={{
                  animation: `dash 1s ease-out forwards`,
                }}
              />
              {/* Points */}
              {data.map((d, i) => (
                <circle
                  key={i}
                  cx={(chartWidth / (data.length - 1)) * i}
                  cy={chartHeight - (d.value / maxValue) * chartHeight * animateProgress}
                  r={5}
                  fill="#58a6ff"
                  stroke="#0d1117"
                  strokeWidth={2}
                  style={{ opacity: animateProgress }}
                />
              ))}
            </g>
          )}
        </svg>

        {/* X-axis label */}
        {xLabel && (
          <div
            style={{
              position: "absolute",
              bottom: -40,
              left: 0,
              right: 0,
              textAlign: "center",
              fontSize: 11,
              color: "#8b949e",
            }}
          >
            {xLabel}
          </div>
        )}
      </div>

      {/* Y-axis label */}
      {yLabel && (
        <div
          style={{
            position: "absolute",
            left: 16,
            top: "50%",
            transform: "translateY(-50%) rotate(-90deg)",
            fontSize: 11,
            color: "#8b949e",
            whiteSpace: "nowrap",
          }}
        >
          {yLabel}
        </div>
      )}

      <style jsx>{`
        @keyframes dash {
          to { stroke-dashoffset: 0; }
        }
      `}</style>
    </AbsoluteFill>
  );
};