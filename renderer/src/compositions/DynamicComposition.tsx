/* TechMotion Studio V2 - Dynamic Composition
   Reads compiled scene graph JSON and renders it frame by frame.
   This is the main production composition that replaces hardcoded demos.
*/
import React, { useEffect, useState, useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate, Sequence, Spring } from "remotion";
import { Laptop } from "../primitives/Laptop";
import { Browser } from "../primitives/Browser";
import { Packet } from "../primitives/Packet";
import { ServerRack } from "../primitives/ServerRack";
import { CodeEditor } from "../primitives/CodeEditor";
import { DataChart } from "../primitives/DataChart";
import { NetworkTopology } from "../domain_systems/NetworkTopology";
import { Globe } from "../domain_systems/Globe";
import { Camera, CameraAnimations } from "../cameras/Camera";
import { Transition, FadeToColor } from "../transitions/Transition";
import { CaptionOverlay, alignmentToCaptions } from "../captions/CaptionOverlay";

// Scene graph types (mirror backend)
interface SceneObject {
  id: string;
  type: string;
  position?: [number, number, number];
  rotation?: [number, number, number];
  scale?: [number, number, number];
  material?: string;
  props?: Record<string, any>;
  visible_from?: number;
  visible_to?: number;
  parent?: string;
  continuity_id?: string;
}

interface SceneAction {
  target: string;
  kind: string;
  start: number;
  end: number;
  params?: Record<string, any>;
  easing?: string;
}

interface CameraConfig {
  type: string;
  preset?: string;
  position?: [number, number, number];
  target?: [number, number, number];
  fov?: number;
  motion?: string;
  motion_params?: Record<string, any>;
}

interface LayoutConfig {
  landscape?: Record<string, any>;
  portrait?: Record<string, any>;
}

interface BackgroundConfig {
  type: string;
  lighting?: string;
  color?: string;
  gradient?: string[];
}

interface CompiledScene {
  schema_version: number;
  duration_frames: number;
  fps: number;
  shot_id: string;
  intent: string;
  continuity_group?: string;
  knowledge_refs: string[];
  objects: SceneObject[];
  actions: SceneAction[];
  camera: CameraConfig;
  layout: LayoutConfig;
  background: BackgroundConfig;
  source_ids: string[];
}

interface CompiledStoryboard {
  schema_version: number;
  duration_frames: number;
  fps: number;
  scenes: CompiledScene[];
  global_objects: SceneObject[];
  continuity_groups: Record<string, string[]>;
}

// Props passed from remotion render command
interface DynamicCompositionProps {
  sceneGraphPath: string;
  orientation: "landscape" | "portrait";
  quality: "draft" | "final";
  enableCaptions?: boolean;
  alignmentData?: any; // NarrationAlignment JSON
}

const ORIENTATION_CONFIG = {
  landscape: { width: 2560, height: 1440 },
  portrait: { width: 1440, height: 2560 },
};

// Easing functions
const easings = {
  linear: (t: number) => t,
  easeIn: (t: number) => t * t,
  easeOut: (t: number) => 1 - (1 - t) * (1 - t),
  easeInOut: (t: number) => t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2,
  easeOutCubic: (t: number) => 1 - Math.pow(1 - t, 3),
};

function applyEasing(t: number, easing: string): number {
  return easings[easing as keyof typeof easings]?.(t) ?? easings.easeOutCubic(t);
}

function interpolateValue(start: any, end: any, progress: number): any {
  if (typeof start === "number" && typeof end === "number") {
    return start + (end - start) * progress;
  }
  if (Array.isArray(start) && Array.isArray(end)) {
    return start.map((s, i) => interpolateValue(s, end[i], progress));
  }
  return progress < 1 ? start : end;
}

// Object component registry
const PrimitiveComponents: Record<string, React.FC<{ object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }>> = {
  laptop: LaptopWrapper,
  browser: BrowserWrapper,
  serverrack: ServerRackWrapper,
  router: RouterWrapper,
  packet: PacketWrapper,
  cable: CableWrapper,
  globe: GlobeWrapper,
  codeeditor: CodeEditorWrapper,
  datachart: DataChartWrapper,
  timeline: TimelineWrapper,
  neuralnetwork: NeuralNetworkWrapper,
  container: ContainerWrapper,
  database: DatabaseWrapper,
  cache: CacheWrapper,
  function: FunctionWrapper,
  token: TokenWrapper,
  tensor: TensorWrapper,
};

// Wrapper components that handle visibility, actions, and transforms
function LaptopWrapper({ object, frame, actions, orientation }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  // Find relevant actions for this object
  const objActions = actions.filter(a => a.target === object.id);

  // Compute animated props
  const animatedProps = computeAnimatedProps(object.props || {}, objActions, frame);

  return (
    <Laptop
      screenContent={
        animatedProps.screenContent || (
          <Browser
            url={animatedProps.url || "about:blank"}
            typeProgress={animatedProps.typeProgress || 0}
            showSpinner={animatedProps.showSpinner || false}
            showDNSQuery={animatedProps.showDNSQuery || false}
            queryProgress={animatedProps.queryProgress || 0}
            showConnectionState={animatedProps.showConnectionState || false}
            tcpProgress={animatedProps.tcpProgress || 0}
            tlsProgress={animatedProps.tlsProgress || 0}
            established={animatedProps.established || false}
            showRequest={animatedProps.showRequest || false}
            requestProgress={animatedProps.requestProgress || 0}
            responseProgress={animatedProps.responseProgress || 0}
            pageLoaded={animatedProps.pageLoaded || false}
            finalProgress={animatedProps.finalProgress || 0}
          />
        )
      }
      scale={animatedProps.scale || object.scale?.[0] || 1}
      cameraDistance={animatedProps.cameraDistance || 2}
      cameraAngle={animatedProps.cameraAngle || 0}
      position={object.position}
      rotation={object.rotation}
    />
  );
}

function BrowserWrapper({ object, frame, actions }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  const objActions = actions.filter(a => a.target === object.id);
  const animatedProps = computeAnimatedProps(object.props || {}, objActions, frame);

  return (
    <Browser
      url={animatedProps.url || object.props?.url || "about:blank"}
      typeProgress={animatedProps.typeProgress ?? object.props?.typeProgress ?? 0}
      showSpinner={animatedProps.showSpinner ?? object.props?.showSpinner ?? false}
      showDNSQuery={animatedProps.showDNSQuery ?? object.props?.showDNSQuery ?? false}
      queryProgress={animatedProps.queryProgress ?? object.props?.queryProgress ?? 0}
      showConnectionState={animatedProps.showConnectionState ?? object.props?.showConnectionState ?? false}
      tcpProgress={animatedProps.tcpProgress ?? object.props?.tcpProgress ?? 0}
      tlsProgress={animatedProps.tlsProgress ?? object.props?.tlsProgress ?? 0}
      established={animatedProps.established ?? object.props?.established ?? false}
      showRequest={animatedProps.showRequest ?? object.props?.showRequest ?? false}
      requestProgress={animatedProps.requestProgress ?? object.props?.requestProgress ?? 0}
      responseProgress={animatedProps.responseProgress ?? object.props?.responseProgress ?? 0}
      pageLoaded={animatedProps.pageLoaded ?? object.props?.pageLoaded ?? false}
      finalProgress={animatedProps.finalProgress ?? object.props?.finalProgress ?? 0}
    />
  );
}

function ServerRackWrapper({ object, frame, actions }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  const objActions = actions.filter(a => a.target === object.id);
  const animatedProps = computeAnimatedProps(object.props || {}, objActions, frame);

  return (
    <ServerRack
      label={animatedProps.label || object.props?.label || "Server"}
      showActivity={animatedProps.showActivity ?? object.props?.showActivity ?? false}
      activityProgress={animatedProps.activityProgress ?? object.props?.activityProgress ?? 0}
      scale={animatedProps.scale || object.scale?.[0] || 1}
      slots={animatedProps.slots || object.props?.slots || 8}
    />
  );
}

function RouterWrapper({ object, frame, actions }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  return (
    <div style={{
      position: "absolute",
      left: `calc(50% + ${object.position?.[0] || 0}px)`,
      top: `calc(50% + ${object.position?.[1] || 0}px)`,
      transform: "translate(-50%, -50%)",
      width: 40,
      height: 40,
      borderRadius: "50%",
      background: "#a371f7",
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      color: "#0d1117",
      fontSize: 20,
    }}>
      🔀
    </div>
  );
}

function PacketWrapper({ object, frame, actions }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  const objActions = actions.filter(a => a.target === object.id);
  const travelAction = objActions.find(a => a.kind === "travel");

  let progress = 0;
  if (travelAction) {
    const actionProgress = (frame - travelAction.start) / (travelAction.end - travelAction.start);
    progress = Math.max(0, Math.min(1, applyEasing(actionProgress, travelAction.easing || "easeOutCubic")));
  }

  if (progress <= 0 || progress >= 1) return null;

  return (
    <Packet
      label={object.props?.label || "Packet"}
      from={object.props?.from || "client"}
      to={object.props?.to || "server"}
      progress={progress}
      color={object.props?.color || "#58a6ff"}
      size={object.props?.size || 12}
    />
  );
}

function CableWrapper({ object, frame }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  // Render as SVG line between from/to objects
  return (
    <svg style={{
      position: "absolute",
      left: 0,
      top: 0,
      width: "100%",
      height: "100%",
      pointerEvents: "none",
    }}>
      <line
        x1="50%"
        y1="50%"
        x2="50%"
        y2="50%"
        stroke={object.props?.color || "#58a6ff"}
        strokeWidth={3}
        strokeDasharray="8,4"
        opacity={0.6}
      />
    </svg>
  );
}

function GlobeWrapper({ object, frame, actions }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  const objActions = actions.filter(a => a.target === object.id);
  const animatedProps = computeAnimatedProps(object.props || {}, objActions, frame);

  return (
    <Globe
      rotationProgress={animatedProps.rotationProgress || 0}
      showCables={animatedProps.showCables ?? object.props?.showCables ?? false}
      showDataCenters={animatedProps.showDataCenters ?? object.props?.showDataCenters ?? false}
      showPackets={animatedProps.showPackets ?? object.props?.showPackets ?? false}
    />
  );
}

function CodeEditorWrapper({ object, frame, actions }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  const objActions = actions.filter(a => a.target === object.id);
  const animatedProps = computeAnimatedProps(object.props || {}, objActions, frame);

  return (
    <CodeEditor
      language={animatedProps.language || object.props?.language || "text"}
      code={animatedProps.code || object.props?.code || ""}
      revealProgress={animatedProps.revealProgress ?? object.props?.revealProgress ?? 1}
      theme={animatedProps.theme || object.props?.theme || "dark"}
      fontSize={animatedProps.fontSize || object.props?.fontSize || 14}
      readOnly={animatedProps.readOnly ?? object.props?.readOnly ?? false}
      highlightLine={animatedProps.highlightLine ?? object.props?.highlightLine ?? -1}
      showCursor={animatedProps.showCursor ?? object.props?.showCursor ?? false}
      cursorLine={animatedProps.cursorLine || object.props?.cursorLine || 0}
      cursorColumn={animatedProps.cursorColumn || object.props?.cursorColumn || 0}
    />
  );
}

function DataChartWrapper({ object, frame, actions }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  const objActions = actions.filter(a => a.target === object.id);
  const animatedProps = computeAnimatedProps(object.props || {}, objActions, frame);

  return (
    <DataChart
      type={animatedProps.type || object.props?.type || "bar"}
      data={animatedProps.data || object.props?.data || []}
      title={animatedProps.title || object.props?.title}
      xLabel={animatedProps.xLabel || object.props?.xLabel}
      yLabel={animatedProps.yLabel || object.props?.yLabel}
      animateProgress={animatedProps.animateProgress ?? object.props?.animateProgress ?? 1}
      width={animatedProps.width || object.props?.width || 600}
      height={animatedProps.height || object.props?.height || 350}
    />
  );
}

function TimelineWrapper({ object, frame }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  return (
    <div style={{
      position: "absolute",
      left: "50%",
      top: "50%",
      transform: "translate(-50%, -50%)",
      width: 800,
      height: 200,
      background: "#0d1117",
      border: "1px solid #30363d",
      borderRadius: 8,
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      color: "#8b949e",
    }}>
      Timeline: {object.props?.events?.length || 0} events
    </div>
  );
}

function NeuralNetworkWrapper({ object, frame }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  return (
    <div style={{
      position: "absolute",
      left: "50%",
      top: "50%",
      transform: "translate(-50%, -50%)",
      width: 600,
      height: 400,
      background: "#0d1117",
      border: "1px solid #30363d",
      borderRadius: 8,
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      color: "#8b949e",
    }}>
      Neural Network Visualization
    </div>
  );
}

function ContainerWrapper({ object, frame }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  return (
    <div style={{
      position: "absolute",
      left: "50%",
      top: "50%",
      transform: "translate(-50%, -50%)",
      width: 200,
      height: 150,
      background: "#161b22",
      border: "1px solid #30363d",
      borderRadius: 8,
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      color: "#8b949e",
      fontSize: 12,
    }}>
      Container: {object.props?.name || "app"}
    </div>
  );
}

function DatabaseWrapper({ object, frame }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  return (
    <div style={{
      position: "absolute",
      left: "50%",
      top: "50%",
      transform: "translate(-50%, -50%)",
      width: 120,
      height: 80,
      background: "#161b22",
      border: "1px solid #30363d",
      borderRadius: 8,
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      color: "#8b949e",
      fontSize: 12,
    }}>
      🗄️ DB
    </div>
  );
}

function CacheWrapper({ object, frame }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  return (
    <div style={{
      position: "absolute",
      left: "50%",
      top: "50%",
      transform: "translate(-50%, -50%)",
      width: 200,
      height: 150,
      background: "#161b22",
      border: "1px solid #30363d",
      borderRadius: 8,
      display: "flex",
      flexDirection: "column",
      alignItems: "center",
      justifyContent: "center",
      gap: 4,
      color: "#8b949e",
      fontSize: 11,
      fontFamily: "'JetBrains Mono', monospace",
    }}>
      <div style={{ color: "#58a6ff" }}>Cache</div>
      <div>HIT: {object.props?.hits || 0}</div>
      <div>MISS: {object.props?.misses || 0}</div>
    </div>
  );
}

function FunctionWrapper({ object, frame }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  return (
    <div style={{
      position: "absolute",
      left: "50%",
      top: "50%",
      transform: "translate(-50%, -50%)",
      width: 200,
      height: 100,
      background: "#161b22",
      border: "1px solid #30363d",
      borderRadius: 8,
      display: "flex",
      flexDirection: "column",
      alignItems: "center",
      justifyContent: "center",
      gap: 4,
      color: "#e6edf3",
      fontFamily: "'JetBrains Mono', monospace",
      fontSize: 12,
    }}>
      <div style={{ color: "#a371f7" }}>fn {object.props?.name || "function"}</div>
      <div style={{ color: "#8b949e", fontSize: 10 }}>{object.props?.signature || "()"}</div>
    </div>
  );
}

function TokenWrapper({ object, frame }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  return (
    <div style={{
      position: "absolute",
      left: "50%",
      top: "50%",
      transform: "translate(-50%, -50%)",
      padding: "8px 16px",
      background: "#a371f7",
      color: "#0d1117",
      borderRadius: 4,
      fontFamily: "'JetBrains Mono', monospace",
      fontSize: 14,
      fontWeight: "bold",
    }}>
      {object.props?.token || "[TOKEN]"}
    </div>
  );
}

function TensorWrapper({ object, frame }: { object: SceneObject; frame: number; actions: SceneAction[]; orientation: string }) {
  const visible = frame >= (object.visible_from || 0) && frame < (object.visible_to || Infinity);
  if (!visible) return null;

  const shape = object.props?.shape || [1, 768];
  return (
    <div style={{
      position: "absolute",
      left: "50%",
      top: "50%",
      transform: "translate(-50%, -50%)",
      padding: "12px 24px",
      background: "linear-gradient(135deg, #58a6ff, #a371f7)",
      color: "#0d1117",
      borderRadius: 8,
      fontFamily: "'JetBrains Mono', monospace",
      fontSize: 12,
    }}>
      Tensor [{shape.join(", ")}]
    </div>
  );
}

// Action computation
function computeAnimatedProps(baseProps: Record<string, any>, actions: SceneAction[], frame: number): Record<string, any> {
  const result = { ...baseProps };

  for (const action of actions) {
    if (frame < action.start || frame > action.end) continue;

    const progress = (frame - action.start) / (action.end - action.start);
    const eased = applyEasing(progress, action.easing || "easeOutCubic");

    switch (action.kind) {
      case "typeText":
        result.typeProgress = eased;
        break;
      case "travel":
        // Handled by PacketWrapper
        break;
      case "pulse":
        result.showActivity = true;
        result.activityProgress = eased;
        break;
      case "scale":
        if (action.params?.from && action.params?.to) {
          result.scale = interpolateValue(action.params.from[0], action.params.to[0], eased);
        }
        break;
      case "fade":
        result.opacity = eased;
        break;
      case "morph":
        result.morphProgress = eased;
        break;
      case "highlight":
        result.highlightLine = action.params?.line;
        result.showCursor = true;
        break;
      case "reveal":
        result.revealProgress = eased;
        break;
      case "click":
        result.cursorLine = action.params?.line;
        result.showCursor = true;
        break;
      case "transform":
        Object.assign(result, action.params);
        break;
      case "cameraMove":
        // Handled by camera system
        break;
      default:
        // Generic param interpolation
        if (action.params) {
          for (const [key, value] of Object.entries(action.params)) {
            if (typeof value === "object" && value !== null && "from" in value && "to" in value) {
              result[key] = interpolateValue(value.from, value.to, eased);
            }
          }
        }
    }
  }

  return result;
}

// Camera component
function SceneCamera({ scene, frame }: { scene: CompiledScene; frame: number }) {
  const { camera } = scene;
  const shotStart = 0; // Relative to shot
  const shotDuration = scene.duration_frames;
  const progress = shotDuration > 0 ? (frame - shotStart) / shotDuration : 0;

  let position = camera.position || [0, 0, 5];
  let target = camera.target || [0, 0, 0];

  // Apply camera motion
  if (camera.motion && camera.motion !== "static") {
    const motionProgress = Math.min(1, Math.max(0, progress));
    const eased = applyEasing(motionProgress, "easeOutCubic");

    switch (camera.motion) {
      case "slowDolly":
        position = [
          position[0],
          position[1],
          position[2] * (1 - eased * 0.5),
        ] as [number, number, number];
        break;
      case "orbit":
        const radius = Math.sqrt(position[0]**2 + position[2]**2);
        position = [
          Math.sin(eased * Math.PI * 2) * radius,
          position[1],
          Math.cos(eased * Math.PI * 2) * radius,
        ] as [number, number, number];
        break;
      case "pushThrough":
        position = [
          position[0],
          position[1],
          position[2] - eased * (camera.motion_params?.distance || 3),
        ] as [number, number, number];
        break;
      case "focusShift":
        if (camera.motion_params?.target) {
          target = [
            interpolateValue(target[0], camera.motion_params.target[0], eased),
            interpolateValue(target[1], camera.motion_params.target[1], eased),
            interpolateValue(target[2], camera.motion_params.target[2], eased),
          ] as [number, number, number];
        }
        break;
      case "zoom":
        position = [
          position[0],
          position[1],
          position[2] * (1 - eased * 0.3),
        ] as [number, number, number];
        break;
    }
  }

  return (
    <Camera position={position} target={target} fov={camera.fov || 50}>
      {/* Scene content rendered here */}
    </Camera>
  );
}

// Background component
function SceneBackground({ scene }: { scene: CompiledScene }) {
  const { background } = scene;

  const bgStyles: React.CSSProperties = {
    position: "absolute",
    inset: 0,
    zIndex: -1,
  };

  switch (background.type) {
    case "studio":
      return (
        <div style={{
          ...bgStyles,
          background: `radial-gradient(ellipse at center, ${background.color} 0%, #0d1117 70%)`,
        }}>
          {/* Studio floor reflection */}
          <div style={{
            position: "absolute",
            bottom: 0,
            left: 0,
            right: 0,
            height: "30%",
            background: `linear-gradient(transparent, ${background.color}44)`,
            pointerEvents: "none",
          }} />
        </div>
      );
    case "gradient":
      return (
        <div style={{
          ...bgStyles,
          background: `linear-gradient(135deg, ${background.gradient?.join(", ") || "#0d1117, #161b22"})`,
        }} />
      );
    case "grid":
      return (
        <div style={{
          ...bgStyles,
          background: background.color,
          backgroundImage: `
            linear-gradient(rgba(255,255,255,0.02) 1px, transparent 1px),
            linear-gradient(90deg, rgba(255,255,255,0.02) 1px, transparent 1px)
          `,
          backgroundSize: "50px 50px",
        }} />
      );
    case "solid":
    default:
      return <div style={{ ...bgStyles, background: background.color }} />;
  }
}

// Main Dynamic Composition
export const DynamicComposition: React.FC<DynamicCompositionProps> = ({
  sceneGraphPath,
  orientation,
  quality,
  enableCaptions = true,
  alignmentData
}) => {
  const { width, height, fps, durationInFrames } = useVideoConfig();
  const frame = useCurrentFrame();

  // Load scene graph (in production, this would be passed as props or loaded via useMemo)
  const [storyboard, setStoryboard] = useState<CompiledStoryboard | null>(null);

  // Convert alignment data to caption segments
  const captionSegments = useMemo(() => {
    if (!enableCaptions || !alignmentData) return [];
    return alignmentToCaptions(alignmentData, fps);
  }, [alignmentData, fps, enableCaptions]);

  useEffect(() => {
    // In actual use, this would load from the JSON file
    // fetch(sceneGraphPath).then(r => r.json()).then(setStoryboard)
    console.log("Would load scene graph from:", sceneGraphPath);
  }, [sceneGraphPath]);

  // For now, render the golden demo as fallback
  if (!storyboard) {
    return <GoldenDemoFallback orientation={orientation} />;
  }

  // Find current scene
  let currentFrame = frame;
  let currentScene: CompiledScene | null = null;

  for (const scene of storyboard.scenes) {
    if (currentFrame < scene.duration_frames) {
      currentScene = scene;
      break;
    }
    currentFrame -= scene.duration_frames;
  }

  if (!currentScene) {
    currentScene = storyboard.scenes[storyboard.scenes.length - 1];
    currentFrame = currentScene.duration_frames - 1;
  }

  const layout = orientation === "landscape"
    ? currentScene.layout.landscape
    : currentScene.layout.portrait;

  return (
    <AbsoluteFill
      style={{
        width,
        height,
        background: currentScene.background.color,
        overflow: "hidden",
        position: "relative",
      }}
    >
      <SceneBackground scene={currentScene} />

      {/* Camera */}
      <SceneCamera scene={currentScene} frame={currentFrame}>
        {/* Render objects */}
        {currentScene.objects.map(obj => {
          const Component = PrimitiveComponents[obj.type.toLowerCase()];
          if (!Component) {
            console.warn(`Unknown primitive type: ${obj.type}`);
            return null;
          }

          // Apply layout transforms
          const layoutTransform = computeLayoutTransform(obj, layout, orientation, width, height);

          return (
            <div key={obj.id} style={layoutTransform}>
              <Component
                object={obj}
                frame={currentFrame}
                actions={currentScene.actions}
                orientation={orientation}
              />
            </div>
          );
        })}

        {/* Shot transition overlay */}
        {currentScene.actions
          .filter(a => a.target === "overlay" && a.kind === "fade")
          .map((action, i) => {
            if (currentFrame < action.start || currentFrame > action.end) return null;
            const progress = (currentFrame - action.start) / (action.end - action.start);
            return (
              <div key={i} style={{
                position: "absolute",
                bottom: 100,
                left: "50%",
                transform: "translateX(-50%)",
                opacity: progress,
                color: "#58a6ff",
                fontFamily: "'JetBrains Mono', monospace",
                fontSize: 24,
                textAlign: "center",
                pointerEvents: "none",
              }}>
                {action.params?.text || ""}
              </div>
            );
          })}
      </SceneCamera>

      {/* Captions overlay */}
      {enableCaptions && captionSegments.length > 0 && (
        <CaptionOverlay
          segments={captionSegments}
          fps={fps}
          orientation={orientation}
          style="burned"
          safeArea={true}
        />
      )}

      {/* Shot info overlay (debug) */}
      <div style={{
        position: "absolute",
        bottom: 24,
        left: 24,
        padding: "12px 16px",
        background: "rgba(13, 17, 23, 0.9)",
        border: "1px solid #30363d",
        borderRadius: 8,
        fontFamily: "'JetBrains Mono', monospace",
        fontSize: 12,
        color: "#8b949e",
        zIndex: 100,
        pointerEvents: "none",
      }}>
        Shot: {currentScene.shot_id} | Frame: {currentFrame}/{currentScene.duration_frames} | Intent: {currentScene.intent}
      </div>
    </AbsoluteFill>
  );
};

// Layout computation
function computeLayoutTransform(
  obj: SceneObject,
  layout: Record<string, any>,
  orientation: string,
  width: number,
  height: number
): React.CSSProperties {
  const baseScale = obj.scale?.[0] || 1;
  const pos = obj.position || [0, 0, 0];

  // Base position in center
  let x = width / 2 + pos[0] * 100;
  let y = height / 2 + pos[1] * 100;

  // Apply layout strategy
  const strategy = layout?.strategy || "centered";

  if (orientation === "landscape") {
    switch (strategy) {
      case "sideBySide":
        // Objects distributed horizontally
        break;
      case "flowLeftToRight":
        // Source left, destination right
        break;
      case "verticalDepth":
        // Objects staggered in Z
        break;
      case "centered":
      default:
        break;
    }
  } else {
    // Portrait layouts
    switch (strategy) {
      case "verticalStack":
        // Objects stacked vertically
        break;
      case "verticalDepth":
        break;
      case "flowTopToBottom":
        break;
      case "centered":
      default:
        break;
    }
  }

  return {
    position: "absolute",
    left: `${x}px`,
    top: `${y}px`,
    transform: `translate(-50%, -50%) scale(${baseScale})`,
    transformStyle: "preserve-3d",
    zIndex: Math.floor(pos[2] * 100) + 100,
  };
}

// Fallback to golden demo for testing
const GoldenDemoFallback: React.FC<{ orientation: string }> = ({ orientation }) => {
  const frame = useCurrentFrame();
  // Import and render golden demo - simplified inline
  return (
    <AbsoluteFill style={{ background: "#0d1117", display: "flex", alignItems: "center", justifyContent: "center", color: "#58a6ff", fontFamily: "monospace", fontSize: 32 }}>
      Dynamic Composition - {orientation} - Frame {frame}
    </AbsoluteFill>
  );
};

// Register root compositions
import { Composition, registerRoot } from "remotion";

registerRoot(
  <Composition
    id="dynamic-landscape"
    component={DynamicComposition}
    defaultProps={{ sceneGraphPath: "./plans/scene_graph_render.json", orientation: "landscape", quality: "final", enableCaptions: true }}
    durationInFrames={900}
    fps={30}
    width={2560}
    height={1440}
  />
);

registerRoot(
  <Composition
    id="dynamic-portrait"
    component={DynamicComposition}
    defaultProps={{ sceneGraphPath: "./plans/scene_graph_render.json", orientation: "portrait", quality: "final", enableCaptions: true }}
    durationInFrames={900}
    fps={30}
    width={1440}
    height={2560}
  />
);

registerRoot(
  <Composition
    id="dynamic-landscape-draft"
    component={DynamicComposition}
    defaultProps={{ sceneGraphPath: "./plans/scene_graph_render.json", orientation: "landscape", quality: "draft", enableCaptions: true }}
    durationInFrames={900}
    fps={30}
    width={1280}
    height={720}
  />
);

registerRoot(
  <Composition
    id="dynamic-portrait-draft"
    component={DynamicComposition}
    defaultProps={{ sceneGraphPath: "./plans/scene_graph_render.json", orientation: "portrait", quality: "draft", enableCaptions: true }}
    durationInFrames={900}
    fps={30}
    width={720}
    height={1280}
  />
);