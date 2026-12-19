/* TechMotion Studio V2 - Golden Demo Composition
   Demonstrates the visual engine with multiple distinct shots,
   procedural graphics, Bengali text, and cinematic transitions.
*/
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, Sequence, Spring } from "remotion";
import { Laptop } from "../primitives/Laptop";
import { Browser } from "../primitives/Browser";
import { Packet } from "../primitives/Packet";
import { ServerRack } from "../primitives/ServerRack";
import { NetworkTopology } from "../domain_systems/NetworkTopology";
import { CodeEditor } from "../primitives/CodeEditor";
import { DataChart } from "../primitives/DataChart";
import { Globe } from "../domain_systems/Globe";
import { Camera } from "../cameras/Camera";
import { Transition } from "../transitions/Transition";

// Shot definitions with frame ranges
const SHOTS = [
  { id: "hook", start: 0, end: 90, name: "Hook: Laptop & Browser" },
  { id: "dns", start: 90, end: 180, name: "DNS Resolution" },
  { id: "connection", start: 180, end: 270, name: "TCP/TLS Connection" },
  { id: "http", start: 270, end: 360, name: "HTTP Request/Response" },
  { id: "network", start: 360, end: 450, name: "Network Path" },
  { id: "html", start: 450, end: 540, name: "HTML Structure" },
  { id: "css", start: 540, end: 630, name: "CSS Styling" },
  { id: "js", start: 630, end: 720, name: "JavaScript Interaction" },
  { id: "globe", start: 720, end: 810, name: "Global Network" },
  { id: "conclusion", start: 810, end: 900, name: "Conclusion" },
];

export const GoldenDemo: React.FC = () => {
  const frame = useCurrentFrame();
  const totalFrames = 900;

  // Determine current shot
  const currentShot = SHOTS.find(s => frame >= s.start && frame < s.end) || SHOTS[SHOTS.length - 1];
  const shotProgress = (frame - currentShot.start) / (currentShot.end - currentShot.start);

  // Overall progress for transitions
  const overallProgress = frame / totalFrames;

  return (
    <AbsoluteFill style={{ background: "#0d1117", position: "relative", overflow: "hidden" }}>
      {/* Shot: Hook - Laptop with Browser */}
      <Sequence from={0} to={90}>
        <HookShot progress={shotProgress} />
      </Sequence>

      {/* Shot: DNS Resolution */}
      <Sequence from={90} to={180}>
        <DNSShot progress={shotProgress} />
      </Sequence>

      {/* Shot: TCP/TLS Connection */}
      <Sequence from={180} to={270}>
        <ConnectionShot progress={shotProgress} />
      </Sequence>

      {/* Shot: HTTP Request/Response */}
      <Sequence from={270} to={360}>
        <HTTPSHot progress={shotProgress} />
      </Sequence>

      {/* Shot: Network Path */}
      <Sequence from={360} to={450}>
        <NetworkShot progress={shotProgress} />
      </Sequence>

      {/* Shot: HTML Structure */}
      <Sequence from={450} to={540}>
        <HTMLShot progress={shotProgress} />
      </Sequence>

      {/* Shot: CSS Styling */}
      <Sequence from={540} to={630}>
        <CSSShot progress={shotProgress} />
      </Sequence>

      {/* Shot: JavaScript Interaction */}
      <Sequence from={630} to={720}>
        <JSShot progress={shotProgress} />
      </Sequence>

      {/* Shot: Global Network */}
      <Sequence from={720} to={810}>
        <GlobeShot progress={shotProgress} />
      </Sequence>

      {/* Shot: Conclusion */}
      <Sequence from={810} to={900}>
        <ConclusionShot progress={shotProgress} />
      </Sequence>

      {/* Shot indicator overlay */}
      <div
        style={{
          position: "absolute",
          bottom: 24,
          left: 24,
          padding: "12px 16px",
          background: "rgba(13, 17, 23, 0.9)",
          border: "1px solid #30363d",
          borderRadius: 8,
          fontFamily: "'JetBrains Mono', monospace",
          fontSize: 14,
          color: "#8b949e",
          zIndex: 100,
        }}
      >
        Shot: {currentShot.name} | Frame: {frame} | Progress: {(overallProgress * 100).toFixed(1)}%
      </div>
    </AbsoluteFill>
  );
};

// Shot Components

const HookShot: React.FC<{ progress: number }> = ({ progress }) => {
  const typeProgress = interpolate(progress, [0, 0.5], [0, 1]);
  const cameraProgress = interpolate(progress, [0.5, 1], [0, 1]);

  return (
    <AbsoluteFill style={{ display: "flex", alignItems: "center", justifyContent: "center", perspective: "1000px" }}>
      <Laptop
        screenContent={
          <Browser
            url="https://example.com"
            typeProgress={typeProgress}
            showSpinner={progress > 0.7}
          />
        }
        cameraDistance={interpolate(cameraProgress, [0, 1], [3, 1.5])}
        cameraAngle={interpolate(cameraProgress, [0, 1], [0, -0.3])}
      />
    </AbsoluteFill>
  );
};

const DNSShot: React.FC<{ progress: number }> = ({ progress }) => {
  const queryProgress = interpolate(progress, [0, 0.4], [0, 1]);
  const resolveProgress = interpolate(progress, [0.4, 0.8], [0, 1]);
  const answerProgress = interpolate(progress, [0.8, 1], [0, 1]);

  return (
    <AbsoluteFill style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 120, perspective: "1000px" }}>
      <Laptop
        screenContent={
          <Browser
            url="example.com"
            showDNSQuery={true}
            queryProgress={queryProgress}
          />
        }
        scale={0.7}
      />
      <ServerRack
        label="DNS Resolver"
        showActivity={resolveProgress > 0}
        activityProgress={resolveProgress}
        scale={0.7}
      />
      <Packet
        label="Query: example.com"
        from="laptop"
        to="resolver"
        progress={queryProgress}
        visible={queryProgress > 0 && queryProgress < 1}
      />
      <Packet
        label="Answer: 93.184.216.34"
        from="resolver"
        to="laptop"
        progress={answerProgress}
        visible={answerProgress > 0}
      />
    </AbsoluteFill>
  );
};

const ConnectionShot: React.FC<{ progress: number }> = ({ progress }) => {
  const tcpProgress = interpolate(progress, [0, 0.33], [0, 1]);
  const tlsProgress = interpolate(progress, [0.33, 0.66], [0, 1]);
  const establishedProgress = interpolate(progress, [0.66, 1], [0, 1]);

  return (
    <AbsoluteFill style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 100, perspective: "1000px" }}>
      <Laptop
        screenContent={
          <Browser
            url="https://example.com"
            showConnectionState={true}
            tcpProgress={tcpProgress}
            tlsProgress={tlsProgress}
            established={establishedProgress > 0.5}
          />
        }
        scale={0.6}
      />
      <ServerRack
        label="Origin Server"
        showActivity={establishedProgress > 0}
        activityProgress={establishedProgress}
        scale={0.6}
      />
      {tcpProgress > 0 && tcpProgress < 1 && (
        <Packet label="SYN" from="laptop" to="server" progress={tcpProgress} />
      )}
      {tcpProgress === 1 && tlsProgress < 1 && (
        <Packet label="SYN-ACK" from="server" to="laptop" progress={tlsProgress} />
      )}
      {tlsProgress > 0 && tlsProgress < 1 && (
        <Packet label="Client Hello" from="laptop" to="server" progress={tlsProgress} />
      )}
      {establishedProgress > 0 && (
        <Packet label="Encrypted App Data" from="laptop" to="server" progress={establishedProgress} />
      )}
    </AbsoluteFill>
  );
};

const HTTPSHot: React.FC<{ progress: number }> = ({ progress }) => {
  const requestProgress = interpolate(progress, [0, 0.4], [0, 1]);
  const responseProgress = interpolate(progress, [0.4, 1], [0, 1]);

  return (
    <AbsoluteFill style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 100, perspective: "1000px" }}>
      <Laptop
        screenContent={
          <Browser
            url="https://example.com/"
            showRequest={true}
            requestProgress={requestProgress}
            responseProgress={responseProgress}
          />
        }
        scale={0.6}
      />
      <ServerRack
        label="Origin Server"
        showActivity={responseProgress > 0}
        activityProgress={responseProgress}
        scale={0.6}
      />
      <Packet
        label="GET / HTTP/1.1"
        from="laptop"
        to="server"
        progress={requestProgress}
        visible={requestProgress > 0 && requestProgress < 1}
      />
      <Packet
        label="200 OK + HTML"
        from="server"
        to="laptop"
        progress={responseProgress}
        visible={responseProgress > 0}
      />
    </AbsoluteFill>
  );
};

const NetworkShot: React.FC<{ progress: number }> = ({ progress }) => {
  return (
    <AbsoluteFill style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
      <NetworkTopology
        progress={progress}
        showPackets={true}
        showFiberCrossSection={progress > 0.6}
      />
    </AbsoluteFill>
  );
};

const HTMLShot: React.FC<{ progress: number }> = ({ progress }) => {
  return (
    <AbsoluteFill style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
      <CodeEditor
        language="html"
        code={htmlCode}
        revealProgress={progress}
        theme="dark"
        fontSize={16}
      />
    </AbsoluteFill>
  );
};

const CSSShot: React.FC<{ progress: number }> = ({ progress }) => {
  return (
    <AbsoluteFill style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 40 }}>
      <div style={{ display: "flex", flexDirection: "column", gap: 20, alignItems: "center" }}>
        <CodeEditor
          language="html"
          code={htmlCode}
          revealProgress={1}
          theme="dark"
          fontSize={14}
          readOnly
        />
        <div style={{ color: "#8b949e", fontSize: 14 }}>Unstyled HTML</div>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 20, alignItems: "center" }}>
        <CodeEditor
          language="html"
          code={styledHtmlCode}
          revealProgress={progress}
          theme="dark"
          fontSize={14}
        />
        <div style={{ color: "#8b949e", fontSize: 14 }}>With CSS Applied</div>
      </div>
    </AbsoluteFill>
  );
};

const JSShot: React.FC<{ progress: number }> = ({ progress }) => {
  const clickProgress = interpolate(progress, [0.3, 0.7], [0, 1]);

  return (
    <AbsoluteFill style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
      <CodeEditor
        language="javascript"
        code={jsCode}
        revealProgress={progress}
        theme="dark"
        fontSize={14}
        highlightLine={clickProgress > 0.5 ? 8 : -1}
        showCursor={clickProgress > 0.5}
      />
    </AbsoluteFill>
  );
};

const GlobeShot: React.FC<{ progress: number }> = ({ progress }) => {
  return (
    <AbsoluteFill style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
      <Globe
        rotationProgress={progress}
        showCables={progress > 0.3}
        showDataCenters={progress > 0.5}
        showPackets={progress > 0.7}
      />
    </AbsoluteFill>
  );
};

const ConclusionShot: React.FC<{ progress: number }> = ({ progress }) => {
  const pullBackProgress = interpolate(progress, [0, 0.5], [0, 1]);
  const finalProgress = interpolate(progress, [0.5, 1], [0, 1]);

  return (
    <AbsoluteFill style={{ display: "flex", alignItems: "center", justifyContent: "center", perspective: "1000px" }}>
      <Laptop
        screenContent={
          <Browser
            url="https://example.com"
            pageLoaded={finalProgress > 0.5}
            finalProgress={finalProgress}
          />
        }
        cameraDistance={interpolate(pullBackProgress, [0, 1], [1.5, 3])}
        cameraAngle={interpolate(pullBackProgress, [0, 1], [-0.3, 0])}
        scale={interpolate(pullBackProgress, [0, 1], [0.8, 1])}
      />
      {finalProgress > 0.3 && (
        <div
          style={{
            position: "absolute",
            bottom: 100,
            left: "50%",
            transform: "translateX(-50%)",
            opacity: interpolate(finalProgress, [0.3, 0.6], [0, 1]),
            color: "#58a6ff",
            fontFamily: "'JetBrains Mono', monospace",
            fontSize: 24,
            textAlign: "center",
            pointerEvents: "none",
          }}
        >
          Page Loaded Successfully
        </div>
      )}
    </AbsoluteFill>
  );
};

// Sample code for demonstrations
const htmlCode = `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Example Domain</title>
</head>
<body>
    <div class="container">
        <h1>Example Domain</h1>
        <p>This domain is for use in illustrative examples in documents.</p>
        <button id="demo-btn">Click Me</button>
    </div>
</body>
</html>`;

const styledHtmlCode = `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Example Domain</title>
    <style>
        body { font-family: system-ui; background: #0d1117; color: #e6edf3; display: flex; justify-content: center; padding-top: 50px; }
        .container { text-align: center; max-width: 600px; }
        h1 { color: #58a6ff; font-size: 2.5rem; }
        p { color: #8b949e; line-height: 1.6; }
        button { background: #58a6ff; color: #0d1117; border: none; padding: 12px 24px; font-size: 1rem; border-radius: 6px; cursor: pointer; }
        button:hover { background: #79b8ff; }
    </style>
</head>
<body>
    <div class="container">
        <h1>Example Domain</h1>
        <p>This domain is for use in illustrative examples in documents.</p>
        <button id="demo-btn">Click Me</button>
    </div>
</body>
</html>`;

const jsCode = `// JavaScript Interaction Demo
const button = document.getElementById('demo-btn');
let clickCount = 0;

button.addEventListener('click', () => {
    clickCount++;
    button.textContent = \`Clicked \${clickCount} times\`;
    button.style.background = clickCount % 2 === 0 ? '#a371f7' : '#58a6ff';

    // Log to console
    console.log('Button clicked:', clickCount);
});

// Simulate programmatic click for demo
setTimeout(() => button.click(), 1000);`;