/* TechMotion Studio V2 - Laptop Primitive */
import React from "react";
import { AbsoluteFill, interpolate } from "remotion";

interface LaptopProps {
  screenContent: React.ReactNode;
  scale?: number;
  cameraDistance?: number;
  cameraAngle?: number;
  position?: [number, number, number];
  rotation?: [number, number, number];
}

export const Laptop: React.FC<LaptopProps> = ({
  screenContent,
  scale = 1,
  cameraDistance = 2,
  cameraAngle = 0,
  position = [0, 0, 0],
  rotation = [0, 0, 0],
}) => {
  const laptopWidth = 400 * scale;
  const laptopHeight = 250 * scale;
  const screenWidth = 360 * scale;
  const screenHeight = 200 * scale;
  const baseHeight = 20 * scale;
  const bezel = 20 * scale;

  return (
    <AbsoluteFill
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        perspective: "1000px",
        transform: `translate3d(${position[0]}px, ${position[1]}px, ${position[2]}px) rotateX(${rotation[0]}rad) rotateY(${rotation[1]}rad) rotateZ(${rotation[2]}rad)`,
      }}
    >
      <div
        style={{
          width: laptopWidth,
          height: laptopHeight + baseHeight,
          position: "relative",
          transform: `rotateX(${cameraAngle}rad) translateZ(-${cameraDistance * 100}px)`,
          transformStyle: "preserve-3d",
        }}
      >
        {/* Screen */}
        <div
          style={{
            width: screenWidth,
            height: screenHeight,
            position: "absolute",
            top: bezel,
            left: (laptopWidth - screenWidth) / 2,
            background: "#0d1117",
            borderRadius: `${8 * scale}px`,
            border: `${2 * scale}px solid #30363d`,
            overflow: "hidden",
            boxShadow: `
              0 0 0 ${2 * scale}px #30363d,
              0 ${10 * scale}px ${30 * scale}px rgba(0,0,0,0.5),
              inset 0 0 ${20 * scale}px rgba(88, 166, 255, 0.1)
            `,
          }}
        >
          {screenContent}
        </div>

        {/* Camera notch */}
        <div
          style={{
            width: `${60 * scale}px`,
            height: `${6 * scale}px`,
            background: "#161b22",
            borderRadius: `${3 * scale}px`,
            position: "absolute",
            top: `${bezel - 3 * scale}px`,
            left: "50%",
            transform: "translateX(-50%)",
            border: `${1 * scale}px solid #30363d`,
          }}
        />

        {/* Keyboard base */}
        <div
          style={{
            width: `${laptopWidth * 1.1}px`,
            height: `${baseHeight}px`,
            position: "absolute",
            bottom: 0,
            left: "50%",
            transform: "translateX(-50%)",
            background: "linear-gradient(180deg, #161b22 0%, #0d1117 100%)",
            borderRadius: `${8 * scale}px ${8 * scale}px 0 0`,
            border: `${2 * scale}px solid #30363d`,
            borderBottom: "none",
            boxShadow: `inset 0 ${2 * scale}px ${4 * scale}px rgba(0,0,0,0.3)`,
          }}
        >
          {/* Trackpad */}
          <div
            style={{
              width: `${100 * scale}px`,
              height: `${60 * scale}px`,
              position: "absolute",
              bottom: `${10 * scale}px`,
              left: "50%",
              transform: "translateX(-50%)",
              background: "#0d1117",
              borderRadius: `${4 * scale}px`,
              border: `${1 * scale}px solid #21262d`,
            }}
          />
        </div>

        {/* Hinge */}
        <div
          style={{
            width: `${80 * scale}px`,
            height: `${8 * scale}px`,
            position: "absolute",
            top: `${bezel - 8 * scale}px`,
            left: "50%",
            transform: "translateX(-50%)",
            background: "linear-gradient(90deg, #30363d, #484f58, #30363d)",
            borderRadius: `${4 * scale}px`,
          }}
        />
      </div>
    </AbsoluteFill>
  );
};