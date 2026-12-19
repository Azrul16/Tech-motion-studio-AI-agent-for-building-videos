/* TechMotion Studio V2 - Camera Primitives */
import React from "react";
import { AbsoluteFill, interpolate } from "remotion";

export interface CameraProps {
  children: React.ReactNode;
  position?: [number, number, number];
  target?: [number, number, number];
  fov?: number;
  orthographic?: boolean;
}

export const Camera: React.FC<CameraProps> = ({
  children,
  position = [0, 0, 5],
  target = [0, 0, 0],
  fov = 50,
  orthographic = false,
}) => {
  const [px, py, pz] = position;
  const [tx, ty, tz] = target;

  // Calculate view matrix
  const forward = [tx - px, ty - py, tz - pz];
  const forwardLen = Math.sqrt(forward[0]**2 + forward[1]**2 + forward[2]**2);
  const f = [forward[0]/forwardLen, forward[1]/forwardLen, forward[2]/forwardLen];

  const up = [0, 1, 0];
  const right = [
    up[1]*f[2] - up[2]*f[1],
    up[2]*f[0] - up[0]*f[2],
    up[0]*f[1] - up[1]*f[0],
  ];
  const rightLen = Math.sqrt(right[0]**2 + right[1]**2 + right[2]**2);
  const r = [right[0]/rightLen, right[1]/rightLen, right[2]/rightLen];

  const u = [
    f[1]*r[2] - f[2]*r[1],
    f[2]*r[0] - f[0]*r[2],
    f[0]*r[1] - f[1]*r[0],
  ];

  const viewMatrix = [
    r[0], u[0], -f[0], 0,
    r[1], u[1], -f[1], 0,
    r[2], u[2], -f[2], 0,
    -(r[0]*px + r[1]*py + r[2]*pz),
    -(u[0]*px + u[1]*py + u[2]*pz),
    -(-f[0]*px - f[1]*py - f[2]*pz),
    1,
  ].join(",");

  const perspective = orthographic ? "none" : `perspective(${1000/Math.tan(fov/2*Math.PI/180)}px)`;

  return (
    <AbsoluteFill
      style={{
        transform: `matrix3d(${viewMatrix})`,
        perspective: perspective,
        transformStyle: "preserve-3d",
      }}
    >
      {children}
    </AbsoluteFill>
  );
};

// Camera animation helpers
export const CameraAnimations = {
  dolly: (progress: number, start: number, end: number) =>
    interpolate(progress, [0, 1], [start, end]),

  orbit: (progress: number, radius: number, height: number) => ({
    x: Math.sin(progress * Math.PI * 2) * radius,
    y: height,
    z: Math.cos(progress * Math.PI * 2) * radius,
  }),

  pushThrough: (progress: number, distance: number) =>
    interpolate(progress, [0, 1], [0, distance]),

  focusShift: (progress: number, startTarget: [number, number, number], endTarget: [number, number, number]) => [
    interpolate(progress, [0, 1], [startTarget[0], endTarget[0]]),
    interpolate(progress, [0, 1], [startTarget[1], endTarget[1]]),
    interpolate(progress, [0, 1], [startTarget[2], endTarget[2]]),
  ],
};

// Interpolate helper (re-export from remotion)
import { interpolate } from "remotion";