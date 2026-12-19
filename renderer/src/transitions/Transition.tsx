/* TechMotion Studio V2 - Transition Primitives */
import React from "react";
import { AbsoluteFill, interpolate } from "remotion";

export interface TransitionProps {
  children: React.ReactNode;
  progress: number; // 0 to 1
  type?: "fade" | "crossfade" | "morph" | "push" | "zoom" | "wipe" | "match-cut";
  direction?: "left" | "right" | "up" | "down";
  easing?: (t: number) => number;
}

const easings = {
  linear: (t: number) => t,
  easeIn: (t: number) => t * t,
  easeOut: (t: number) => 1 - (1 - t) * (1 - t),
  easeInOut: (t: number) => t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2,
  easeOutCubic: (t: number) => 1 - Math.pow(1 - t, 3),
};

export const Transition: React.FC<TransitionProps> = ({
  children,
  progress,
  type = "fade",
  direction = "right",
  easing = easings.easeOutCubic,
}) => {
  const eased = easing(progress);

  const styles: Record<string, React.CSSProperties> = {
    fade: {
      opacity: eased,
    },
    crossfade: {
      opacity: eased,
    },
    push: {
      transform: `translateX(${interpolate(eased, [0, 1], [direction === "left" ? 100 : -100, 0])}%)`,
      opacity: eased,
    },
    zoom: {
      transform: `scale(${interpolate(eased, [0, 1], [0.8, 1])})`,
      opacity: eased,
    },
    wipe: {
      clipPath: `inset(0 ${interpolate(eased, [0, 1], [direction === "left" ? "100%" : "0%", "0%"])} 0 0)`,
    },
    morph: {
      opacity: eased,
      transform: `scale(${interpolate(eased, [0, 1], [0.95, 1])})`,
    },
    "match-cut": {
      opacity: eased,
    },
  };

  return (
    <AbsoluteFill style={styles[type]}>
      {children}
    </AbsoluteFill>
  );
};

// Sequence transition helper for chaining shots
export const SequenceTransition: React.FC<{
  children: React.ReactNode;
  progress: number;
  shots: { start: number; end: number }[];
  currentShotIndex: number;
  transitionType?: TransitionProps["type"];
  transitionDuration?: number; // frames
}> = ({ children, progress, shots, currentShotIndex, transitionType = "crossfade", transitionDuration = 15 }) => {
  const currentShot = shots[currentShotIndex];
  const nextShot = shots[currentShotIndex + 1];

  if (!nextShot) {
    return <AbsoluteFill>{children}</AbsoluteFill>;
  }

  const shotProgress = (progress - currentShot.start) / (currentShot.end - currentShot.start);
  const transitionStart = 1 - transitionDuration / (currentShot.end - currentShot.start);
  const transitionProgress = Math.max(0, (shotProgress - transitionStart) / (1 - transitionStart));

  return (
    <Transition progress={transitionProgress} type={transitionType}>
      {children}
    </Transition>
  );
};

// Fade to/from color
export const FadeToColor: React.FC<{
  progress: number;
  color?: string;
  children: React.ReactNode;
}> = ({ progress, color = "#0d1117", children }) => {
  return (
    <AbsoluteFill style={{ position: "relative" }}>
      {children}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: color,
          opacity: progress,
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};

// Crossfade between two components
export const Crossfade: React.FC<{
  from: React.ReactNode;
  to: React.ReactNode;
  progress: number;
}> = ({ from, to, progress }) => {
  return (
    <AbsoluteFill style={{ position: "relative" }}>
      <div style={{ position: "absolute", inset: 0, opacity: 1 - progress }}>
        {from}
      </div>
      <div style={{ position: "absolute", inset: 0, opacity: progress }}>
        {to}
      </div>
    </AbsoluteFill>
  );
};