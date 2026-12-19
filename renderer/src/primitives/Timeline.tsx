/* TechMotion Studio V2 - Timeline Primitive */
import React from "react";
import { AbsoluteFill, interpolate } from "remotion";

interface TimelineProps {
  events: { id: string; label: string; start: number; end: number; actor?: string; color?: string }[];
  orientation?: "horizontal" | "vertical";
  progress?: number;
  width?: number;
  height?: number;
  showLabels?: boolean;
  currentFrame?: number;
}

export const Timeline: React.FC<TimelineProps> = ({
  events = [],
  orientation = "horizontal",
  progress = 1,
  width = 800,
  height = 150,
  showLabels = true,
  currentFrame = 0,
}) => {
  if (events.length === 0) {
    return (
      <AbsoluteFill
        style={{
          width,
          height,
          background: "#0d1117",
          border: "1px solid #30363d",
          borderRadius: 8,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          color: "#8b949e",
          fontFamily: "'JetBrains Mono', monospace",
        }}
      >
        No timeline events
      </AbsoluteFill>
    );
  }

  const minFrame = Math.min(...events.map(e => e.start));
  const maxFrame = Math.max(...events.map(e => e.end));
  const frameRange = maxFrame - minFrame || 1;

  return (
    <AbsoluteFill
      style={{
        width,
        height,
        background: "#0d1117",
        border: "1px solid #30363d",
        borderRadius: 8,
        padding: 16,
        fontFamily: "'JetBrains Mono', monospace",
        color: "#e6edf3",
        position: "relative",
        overflow: "hidden",
      }}
    >
      {/* Timeline track */}
      <div
        style={{
          position: "absolute",
          top: orientation === "horizontal" ? "60%" : "16px",
          left: orientation === "horizontal" ? "16px" : "50%",
          width: orientation === "horizontal" ? width - 32 : 2,
          height: orientation === "horizontal" ? 2 : height - 32,
          background: "#30363d",
          borderRadius: 1,
          transform: orientation === "vertical" ? "translateX(-50%)" : "none",
        }}
      >
        {/* Progress indicator */}
        {progress < 1 && (
          <div
            style={{
              position: "absolute",
              top: 0,
              left: 0,
              width: `${progress * 100}%`,
              height: "100%",
              background: "linear-gradient(90deg, #58a6ff, #a371f7)",
              borderRadius: 1,
            }}
          />
        )}

        {/* Current frame marker */}
        {currentFrame > 0 && (
          <div
            style={{
              position: "absolute",
              top: -4,
              left: `${((currentFrame - minFrame) / frameRange) * 100}%`,
              width: 2,
              height: orientation === "horizontal" ? 16 : 2,
              background: "#58a6ff",
              transform: "translateX(-50%)",
            }}
          />
        )}
      </div>

      {/* Events */}
      {events.map((event, index) => {
        const startPos = (event.start - minFrame) / frameRange;
        const endPos = (event.end - minFrame) / frameRange;
        const eventColor = event.color || ["#58a6ff", "#a371f7", "#3fb950", "#d29922", "#f85149"][index % 5];

        if (orientation === "horizontal") {
          return (
            <div
              key={event.id}
              style={{
                position: "absolute",
                top: "16px",
                left: `${16 + startPos * (width - 32)}px`,
                width: `${(endPos - startPos) * (width - 32)}px`,
                height: "40px",
                background: eventColor,
                borderRadius: 4,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                padding: "0 8px",
                fontSize: 11,
                color: "#0d1117",
                fontWeight: 600,
                whiteSpace: "nowrap",
                overflow: "hidden",
                textOverflow: "ellipsis",
                opacity: progress > startPos ? 1 : 0,
                transform: `translateX(${progress < startPos ? 20 : 0}px)`,
                transition: "opacity 0.3s, transform 0.3s",
                zIndex: 10,
              }}
            >
              {event.label}
            </div>
          );
        } else {
          return (
            <div
              key={event.id}
              style={{
                position: "absolute",
                top: `${16 + startPos * (height - 32)}px`,
                left: "50%",
                width: "200px",
                height: `${(endPos - startPos) * (height - 32)}px`,
                background: eventColor,
                borderRadius: 4,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                padding: "8px",
                fontSize: 11,
                color: "#0d1117",
                fontWeight: 600,
                transform: "translateX(-50%)",
                opacity: progress > startPos ? 1 : 0,
                transform: `translateX(-50%) ${progress < startPos ? 'translateY(20px)' : ''}`,
                transition: "opacity 0.3s, transform 0.3s",
                zIndex: 10,
              }}
            >
              {event.label}
            </div>
          );
        }
      })}

      {/* Event labels below/beside timeline */}
      {showLabels && events.map((event, index) => {
        const startPos = (event.start - minFrame) / frameRange;
        const eventColor = event.color || ["#58a6ff", "#a371f7", "#3fb950", "#d29922", "#f85149"][index % 5];

        if (orientation === "horizontal") {
          return (
            <div
              key={`label-${event.id}`}
              style={{
                position: "absolute",
                top: "70%",
                left: `${16 + startPos * (width - 32)}px`,
                transform: "translateX(-50%)",
                fontSize: 10,
                color: "#8b949e",
                whiteSpace: "nowrap",
                textAlign: "center",
                width: "120px",
                marginLeft: "-60px",
                opacity: progress > startPos ? 1 : 0,
              }}
            >
              <div style={{ color: eventColor, fontWeight: 600 }}>{event.label}</div>
              {event.actor && <div style={{ fontSize: 9, opacity: 0.7 }}>{event.actor}</div>}
              <div style={{ fontSize: 9, opacity: 0.7 }}>{event.start}-{event.end}</div>
            </div>
          );
        } else {
          return (
            <div
              key={`label-${event.id}`}
              style={{
                position: "absolute",
                top: `${16 + startPos * (height - 32)}px`,
                left: "calc(50% + 120px)",
                fontSize: 10,
                color: "#8b949e",
                whiteSpace: "nowrap",
                opacity: progress > startPos ? 1 : 0,
              }}
            >
              <span style={{ color: eventColor, fontWeight: 600 }}>{event.label}</span>
              {event.actor && <span style={{ marginLeft: 8, fontSize: 9, opacity: 0.7 }}>{event.actor}</span>}
              <span style={{ marginLeft: 8, fontSize: 9, opacity: 0.7 }}>{event.start}-{event.end}</span>
            </div>
          );
        }
      })}
    </AbsoluteFill>
  );
};