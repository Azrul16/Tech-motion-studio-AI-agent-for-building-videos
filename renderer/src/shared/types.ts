/* TechMotion Studio V2 - Shared Type Definitions */

// Scene Graph Types
export interface SceneGraph {
  schema_version: number;
  duration_frames: number;
  fps: number;
  shots: Shot[];
  global_objects: SceneObject[];
  continuity_groups: ContinuityGroup[];
}

export interface Shot {
  shot_id: string;
  intent: string;
  continuity_group?: string;
  knowledge_refs: string[];
  start_frame: number;
  end_frame: number;
  objects: SceneObject[];
  actions: Action[];
  camera: CameraConfig;
  layout: LayoutConfig;
  background: BackgroundConfig;
  source_ids: string[];
}

export interface SceneObject {
  id: string;
  type: ObjectType;
  position?: [number, number, number];
  rotation?: [number, number, number];
  scale?: [number, number, number];
  material?: string;
  props?: Record<string, any>;
  visible_from?: number;
  visible_to?: number;
  parent?: string;
}

export type ObjectType =
  | "laptop"
  | "phone"
  | "monitor"
  | "browser"
  | "serverRack"
  | "router"
  | "packet"
  | "cable"
  | "globe"
  | "codeEditor"
  | "dataChart"
  | "timeline"
  | "neuralNetwork"
  | "container"
  | "database"
  | "cache"
  | "function"
  | "token"
  | "tensor"
  | "custom";

export interface Action {
  target: string;
  kind: ActionKind;
  start: number;
  end: number;
  params: Record<string, any>;
}

export type ActionKind =
  | "typeText"
  | "travel"
  | "pulse"
  | "rotate"
  | "scale"
  | "fade"
  | "morph"
  | "highlight"
  | "reveal"
  | "click"
  | "input"
  | "transform"
  | "custom";

export interface CameraConfig {
  type: "perspective" | "orthographic";
  preset?: "isometric" | "front" | "side" | "top" | "closeup" | "wide";
  position?: [number, number, number];
  target?: [number, number, number];
  fov?: number;
  motion?: CameraMotion;
}

export type CameraMotion =
  | "static"
  | "slowDolly"
  | "orbit"
  | "pushThrough"
  | "focusShift"
  | "zoom"
  | "pan"
  | "custom";

export interface LayoutConfig {
  landscape: LayoutStrategy;
  portrait: LayoutStrategy;
}

export interface LayoutStrategy {
  strategy: "sideBySide" | "verticalStack" | "verticalDepth" | "centered" | "grid" | "custom";
  focus?: string[];
  constraints?: Record<string, any>;
}

export interface BackgroundConfig {
  type: "studio" | "gradient" | "grid" | "solid" | "custom";
  lighting?: "rimBlue" | "rimWarm" | "keyFill" | "dramatic" | "flat";
  color?: string;
  gradient?: string[];
}

export interface ContinuityGroup {
  id: string;
  objects: string[];
  preservedProperties: ("position" | "material" | "labels" | "scale" | "rotation")[];
}

export interface CameraMotionConfig {
  type: CameraMotion;
  params?: Record<string, any>;
}

// Knowledge Graph Types
export interface KnowledgeGraph {
  entities: Entity[];
  relations: Relation[];
  events: Event[];
  claims: Claim[];
}

export interface Entity {
  id: string;
  type: EntityType;
  label: string;
  properties: Record<string, any>;
  source_ids: string[];
  confidence: number;
}

export type EntityType =
  | "device"
  | "server"
  | "router"
  | "domain"
  | "ip_address"
  | "protocol"
  | "software"
  | "function"
  | "variable"
  | "class"
  | "file"
  | "process"
  | "container"
  | "network"
  | "cable"
  | "data_center"
  | "organization"
  | "person"
  | "concept"
  | "metric"
  | "custom";

export interface Relation {
  id: string;
  type: RelationType;
  from: string;
  to: string;
  properties: Record<string, any>;
  source_ids: string[];
  confidence: number;
}

export type RelationType =
  | "sends_to"
  | "receives_from"
  | "contains"
  | "resolves_to"
  | "transforms_to"
  | "depends_on"
  | "maps_to"
  | "hosts"
  | "runs_on"
  | "connects_to"
  | "encapsulates"
  | "references"
  | "inherits"
  | "implements"
  | "custom";

export interface Event {
  id: string;
  type: string;
  actor: string;
  input?: string[];
  output?: string[];
  prerequisite?: string[];
  condition?: string;
  state_change?: Record<string, any>;
  timestamp?: number;
  frame_start?: number;
  frame_end?: number;
  source_ids: string[];
  narration_anchor?: string;
}

export interface Claim {
  id: string;
  statement: string;
  type: "factual" | "illustrative" | "uncertain" | "simplified";
  evidence: string[];
  confidence: number;
  related_entities: string[];
}

// Narration/Alignment Types
export interface NarrationAlignment {
  script: string;
  asr_segments: ASRSegment[];
  aligned_clauses: AlignedClause[];
  mismatches: AlignmentMismatch[];
}

export interface ASRSegment {
  start: number;
  end: number;
  text: string;
  confidence: number;
  words?: ASRWord[];
}

export interface ASRWord {
  word: string;
  start: number;
  end: number;
  confidence: number;
}

export interface AlignedClause {
  script_text: string;
  asr_text: string;
  start_frame: number;
  end_frame: number;
  confidence: number;
  matched_words: string[];
  unmatched_script: string[];
  unmatched_asr: string[];
}

export interface AlignmentMismatch {
  type: "extra_word" | "missing_word" | "different_word" | "timing_drift";
  script_index?: number;
  asr_index?: number;
  details: string;
}

// Research Types
export interface ResearchSource {
  id: string;
  title: string;
  url: string;
  publisher?: string;
  date?: string;
  fetched_at: string;
  content_hash: string;
  excerpt: string;
  relevance_score: number;
}

export interface EvidenceRecord {
  claim_id: string;
  source_ids: string[];
  supports: boolean;
  excerpt: string;
  notes?: string;
}

// Quality Types
export interface QualityReport {
  project_id: string;
  generated_at: string;
  gates: {
    semantic: GateResult;
    visual: GateResult;
    technical: GateResult;
  };
  issues: QualityIssue[];
  overall_status: "pass" | "needs_review" | "fail";
}

export interface GateResult {
  status: "pass" | "warn" | "fail";
  checks: CheckResult[];
}

export interface CheckResult {
  id: string;
  name: string;
  status: "pass" | "warn" | "fail";
  message: string;
  details?: any;
}

export interface QualityIssue {
  id: string;
  severity: "critical" | "major" | "minor" | "info";
  category: "semantic" | "visual" | "technical" | "continuity";
  shot_id?: string;
  frame?: number;
  message: string;
  evidence?: any;
  suggested_fix?: string;
  status: "open" | "fixed" | "acknowledged" | "wont_fix";
}

// Render Job Types
export interface RenderJob {
  id: string;
  project_id: string;
  composition_id: string;
  orientation: "landscape" | "portrait";
  quality: "draft" | "final";
  width: number;
  height: number;
  fps: number;
  scene_graph: SceneGraph;
  audio_path: string;
  output_path: string;
  status: RenderJobStatus;
  progress: number;
  current_frame: number;
  total_frames: number;
  started_at?: string;
  completed_at?: string;
  error?: string;
}

export type RenderJobStatus =
  | "queued"
  | "preparing"
  | "rendering"
  | "encoding"
  | "muxing"
  | "completed"
  | "failed"
  | "cancelled";

// Settings
export interface AppSettings {
  ollama: {
    host: string;
    port: number;
    model: string;
    fallback_model: string;
  };
  whisper: {
    model: string;
    device: string;
    compute_type: string;
  };
  renderer: {
    chromium_path?: string;
    concurrency: number;
  };
  output: {
    default_quality: "draft" | "final";
    default_orientations: ("landscape" | "portrait")[];
    burn_captions: boolean;
    enable_sfx: boolean;
    enable_music: boolean;
  };
  research: {
    enabled: boolean;
    providers: string[];
    searxng_endpoint?: string;
  };
}