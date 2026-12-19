"""Director module for shot planning and creative direction"""
import json
import logging
from dataclasses import dataclass, asdict, field
from typing import List, Dict, Optional, Any
from pathlib import Path
from enum import Enum

from ..knowledge.graph import KnowledgeGraph, Entity, Relation, Event, EntityType, RelationType
from ..alignment.aligner import NarrationAlignment, AlignedClause
from ..config import settings

logger = logging.getLogger(__name__)


class ShotType(str, Enum):
    ESTABLISHING = "establishing"
    HERO_CLOSEUP = "hero_closeup"
    MACRO_EXPLODED = "macro_exploded"
    PROCESS_ACTION = "process_action"
    COMPARISON = "comparison"
    INTERFACE_SIM = "interface_sim"
    TIMELINE_SEQUENCE = "timeline_sequence"
    EVIDENCE_INSERT = "evidence_insert"
    TRANSITION_FINALE = "transition_finale"


class ShotScale(str, Enum):
    EXTREME_WIDE = "extreme_wide"
    WIDE = "wide"
    MEDIUM = "medium"
    CLOSEUP = "closeup"
    EXTREME_CLOSEUP = "extreme_closeup"
    MACRO = "macro"


class CameraMotion(str, Enum):
    STATIC = "static"
    SLOW_DOLLY = "slow_dolly"
    ORBIT = "orbit"
    PUSH_THROUGH = "push_through"
    FOCUS_SHIFT = "focus_shift"
    ZOOM = "zoom"
    PAN = "pan"
    CRANE_UP = "crane_up"
    CRANE_DOWN = "crane_down"


class TransitionType(str, Enum):
    CUT = "cut"
    MATCH_CUT = "match_cut"
    ZOOM_THROUGH = "zoom_through"
    MORPH = "morph"
    CAMERA_CONTINUATION = "camera_continuation"
    DIRECTIONAL_WIPE = "directional_wipe"
    CROSSFADE = "crossfade"
    FADE_TO_COLOR = "fade_to_color"


@dataclass
class VisualIntent:
    """What the viewer should understand from this shot"""
    primary_action: str
    key_entities: List[str]
    relationship: str  # e.g., "client sends request to server"
    focal_point: str
    continuity_notes: str = ""


@dataclass
class Shot:
    shot_id: str
    shot_type: ShotType
    scale: ShotScale
    camera_motion: CameraMotion
    start_frame: int
    end_frame: int
    narration_text: str
    visual_intent: VisualIntent
    objects: List[str] = field(default_factory=list)  # Entity IDs from knowledge graph
    layout_landscape: Dict = field(default_factory=dict)
    layout_portrait: Dict = field(default_factory=dict)
    background: Dict = field(default_factory=dict)
    transition_in: TransitionType = TransitionType.CUT
    transition_out: TransitionType = TransitionType.CUT
    transition_duration: int = 0  # frames
    continuity_group: Optional[str] = None
    source_refs: List[str] = field(default_factory=list)

    def __post_init__(self):
        self.shot_type = ShotType(self.shot_type)
        self.scale = ShotScale(self.scale)
        self.camera_motion = CameraMotion(self.camera_motion)
        self.transition_in = TransitionType(self.transition_in)
        self.transition_out = TransitionType(self.transition_out)


@dataclass
class ShotList:
    shots: List[Shot]
    total_frames: int
    fps: int
    continuity_groups: Dict[str, List[str]] = field(default_factory=dict)


class Director:
    """Creates cinematic shot list from narration and knowledge graph"""

    # Shot type mapping based on content
    SHOT_TYPE_RULES = {
        # Hook/opening
        ("hook", "intro", "opening"): ShotType.ESTABLISHING,
        # Technical processes
        ("dns", "resolve", "query", "lookup"): ShotType.PROCESS_ACTION,
        ("tcp", "handshake", "connection", "tls", "ssl"): ShotType.PROCESS_ACTION,
        ("http", "request", "response", "api"): ShotType.PROCESS_ACTION,
        ("packet", "route", "hop", "network"): ShotType.PROCESS_ACTION,
        # Code/structure
        ("html", "dom", "structure", "markup"): ShotType.INTERFACE_SIM,
        ("css", "style", "layout", "render"): ShotType.COMPARISON,
        ("javascript", "js", "function", "event", "click", "interact"): ShotType.INTERFACE_SIM,
        # Hardware/infrastructure
        ("server", "rack", "datacenter", "cable", "fiber"): ShotType.MACRO_EXPLODED,
        ("global", "world", "internet", "backbone"): ShotType.ESTABLISHING,
        # Details
        ("cache", "hit", "miss"): ShotType.HERO_CLOSEUP,
        ("token", "tensor", "weight", "layer", "attention"): ShotType.MACRO_EXPLODED,
    }

    # Scale suggestions
    SCALE_RULES = {
        ShotType.ESTABLISHING: ShotScale.WIDE,
        ShotType.HERO_CLOSEUP: ShotScale.CLOSEUP,
        ShotType.MACRO_EXPLODED: ShotScale.MACRO,
        ShotType.PROCESS_ACTION: ShotScale.MEDIUM,
        ShotType.COMPARISON: ShotScale.MEDIUM,
        ShotType.INTERFACE_SIM: ShotScale.CLOSEUP,
        ShotType.TIMELINE_SEQUENCE: ShotScale.WIDE,
        ShotType.EVIDENCE_INSERT: ShotScale.CLOSEUP,
        ShotType.TRANSITION_FINALE: ShotScale.WIDE,
    }

    # Camera motion suggestions
    CAMERA_MOTION_RULES = {
        ShotType.ESTABLISHING: CameraMotion.SLOW_DOLLY,
        ShotType.HERO_CLOSEUP: CameraMotion.PUSH_THROUGH,
        ShotType.MACRO_EXPLODED: CameraMotion.ORBIT,
        ShotType.PROCESS_ACTION: CameraMotion.FOCUS_SHIFT,
        ShotType.COMPARISON: CameraMotion.STATIC,
        ShotType.INTERFACE_SIM: CameraMotion.STATIC,
        ShotType.TIMELINE_SEQUENCE: CameraMotion.PAN,
        ShotType.EVIDENCE_INSERT: CameraMotion.ZOOM,
        ShotType.TRANSITION_FINALE: CameraMotion.CRANE_UP,
    }

    def __init__(self, fps: int = 30):
        self.fps = fps
        self.shot_counter = 0

    def _new_shot_id(self) -> str:
        self.shot_counter += 1
        return f"shot_{self.shot_counter:03d}"

    def analyze_narration(self, alignment: NarrationAlignment) -> List[Dict]:
        """Analyze aligned clauses to determine shot boundaries and content"""
        segments = []

        for clause in alignment.aligned_clauses:
            # Determine shot type from content
            shot_type = self._classify_shot_type(clause.script_text)
            scale = self.SCALE_RULES.get(shot_type, ShotScale.MEDIUM)
            camera_motion = self.CAMERA_MOTION_RULES.get(shot_type, CameraMotion.STATIC)

            # Extract key entities from clause
            key_entities = self._extract_key_entities(clause)

            segments.append({
                "text": clause.script_text,
                "asr_text": clause.asr_text,
                "start_frame": clause.start_frame,
                "end_frame": clause.end_frame,
                "confidence": clause.confidence,
                "shot_type": shot_type,
                "scale": scale,
                "camera_motion": camera_motion,
                "key_entities": key_entities,
                "source": clause.source,
            })

        return segments

    def _classify_shot_type(self, text: str) -> ShotType:
        """Classify shot type based on narration text"""
        text_lower = text.lower()

        for keywords, shot_type in self.SHOT_TYPE_RULES.items():
            for kw in keywords:
                if kw in text_lower:
                    return shot_type

        # Default based on sentence structure
        if any(w in text_lower for w in ["first", "then", "next", "after", "before", "finally"]):
            return ShotType.TIMELINE_SEQUENCE
        if any(w in text_lower for w in ["compare", "versus", "vs", "difference", "before", "after"]):
            return ShotType.COMPARISON
        if any(w in text_lower for w in ["show", "see", "look", "watch", "observe"]):
            return ShotType.HERO_CLOSEUP

        return ShotType.PROCESS_ACTION

    def _extract_key_entities(self, clause: AlignedClause) -> List[str]:
        """Extract key technical entities from clause"""
        # Simple extraction - in practice would use NER
        entities = []
        text = clause.script_text.lower()

        tech_terms = [
            "browser", "client", "server", "router", "dns", "resolver",
            "domain", "ip", "address", "packet", "request", "response",
            "tcp", "tls", "ssl", "http", "https", "html", "css", "javascript",
            "cache", "connection", "handshake", "query", "answer",
            "cable", "fiber", "datacenter", "server rack", "globe",
            "function", "variable", "class", "object", "token", "tensor",
        ]

        for term in tech_terms:
            if term in text:
                entities.append(term)

        return entities

    def create_shot_list(
        self,
        alignment: NarrationAlignment,
        knowledge_graph: KnowledgeGraph,
        research_sources: List = None,
    ) -> ShotList:
        """Create complete shot list from narration and knowledge"""
        analyzed = self.analyze_narration(alignment)

        shots = []
        continuity_groups = {}

        for i, seg in enumerate(analyzed):
            shot = self._create_shot(seg, i, alignment, knowledge_graph)
            shots.append(shot)

            # Group by continuity
            if shot.continuity_group:
                if shot.continuity_group not in continuity_groups:
                    continuity_groups[shot.continuity_group] = []
                continuity_groups[shot.continuity_group].append(shot.shot_id)

        # Determine transitions between shots
        for i in range(len(shots) - 1):
            current = shots[i]
            next_shot = shots[i + 1]

            current.transition_out = self._determine_transition(current, next_shot)
            next_shot.transition_in = current.transition_out

            # Transition duration (overlap)
            if current.transition_out != TransitionType.CUT:
                current.transition_duration = 15  # 0.5s at 30fps
                next_shot.transition_duration = 15

        total_frames = max(s.end_frame for s in shots) if shots else 0

        return ShotList(
            shots=shots,
            total_frames=total_frames,
            fps=self.fps,
            continuity_groups=continuity_groups,
        )

    def _create_shot(
        self,
        seg: Dict,
        index: int,
        alignment: NarrationAlignment,
        knowledge_graph: KnowledgeGraph,
    ) -> Shot:
        """Create a single shot from analyzed segment"""
        shot_id = self._new_shot_id()

        # Determine continuity group
        continuity_group = self._determine_continuity_group(seg, index, alignment)

        # Build visual intent
        visual_intent = VisualIntent(
            primary_action=self._describe_action(seg),
            key_entities=seg["key_entities"],
            relationship=self._describe_relationship(seg, knowledge_graph),
            focal_point=seg["key_entities"][0] if seg["key_entities"] else "center",
            continuity_notes=f"Part of {continuity_group}" if continuity_group else "",
        )

        # Layout strategies
        layout_landscape = self._get_layout_strategy(seg["shot_type"], "landscape")
        layout_portrait = self._get_layout_strategy(seg["shot_type"], "portrait")

        # Background theme
        background = self._get_background_theme(seg["shot_type"])

        return Shot(
            shot_id=shot_id,
            shot_type=seg["shot_type"],
            scale=seg["scale"],
            camera_motion=seg["camera_motion"],
            start_frame=seg["start_frame"],
            end_frame=seg["end_frame"],
            narration_text=seg["text"],
            visual_intent=visual_intent,
            objects=seg["key_entities"],
            layout_landscape=layout_landscape,
            layout_portrait=layout_portrait,
            background=background,
            continuity_group=continuity_group,
            source_refs=seg.get("source_refs", []),
        )

    def _determine_continuity_group(self, seg: Dict, index: int, alignment: NarrationAlignment) -> Optional[str]:
        """Determine if shot belongs to a continuity group"""
        # Group consecutive shots of same type
        if index > 0:
            prev_seg = alignment.aligned_clauses[index - 1] if index - 1 < len(alignment.aligned_clauses) else None
            if prev_seg:
                prev_type = self._classify_shot_type(prev_seg.script_text)
                if prev_type == seg["shot_type"]:
                    return f"{seg['shot_type'].value}_sequence"

        # Specific continuity groups for known sequences
        if seg["shot_type"] in [ShotType.PROCESS_ACTION, ShotType.INTERFACE_SIM]:
            # Web journey continuity
            web_terms = ["browser", "client", "server", "dns", "http", "tcp", "tls", "html", "css", "javascript"]
            if any(term in " ".join(seg["key_entities"]) for term in web_terms):
                return "web_journey"

        return None

    def _describe_action(self, seg: Dict) -> str:
        """Describe the primary visual action"""
        action_map = {
            ShotType.ESTABLISHING: "Establish environment and context",
            ShotType.HERO_CLOSEUP: "Focus on key object with detail",
            ShotType.MACRO_EXPLODED: "Show internal structure/cross-section",
            ShotType.PROCESS_ACTION: "Animate process flow or data movement",
            ShotType.COMPARISON: "Show before/after or side-by-side comparison",
            ShotType.INTERFACE_SIM: "Simulate UI interaction or code execution",
            ShotType.TIMELINE_SEQUENCE: "Show temporal sequence of events",
            ShotType.EVIDENCE_INSERT: "Present supporting evidence/data",
            ShotType.TRANSITION_FINALE: "Return to opening or conclude journey",
        }
        return action_map.get(seg["shot_type"], "Show technical process")

    def _describe_relationship(self, seg: Dict, kg: KnowledgeGraph) -> str:
        """Describe entity relationships for this shot"""
        entities = seg["key_entities"]
        if len(entities) < 2:
            return f"Focus on {entities[0]}" if entities else "General view"

        # Look up relations in knowledge graph
        for e1_name in entities:
            for e2_name in entities:
                if e1_name == e2_name:
                    continue
                # Find entities in KG
                e1 = next((e for e in kg.entities.values() if e.label.lower() == e1_name.lower()), None)
                e2 = next((e for e in kg.entities.values() if e.label.lower() == e2_name.lower()), None)
                if e1 and e2:
                    rels = kg.get_related(e1.id)
                    for rel in rels:
                        if rel.to_entity == e2.id:
                            return f"{e1.label} {rel.type.value} {e2.label}"
                        if rel.from_entity == e2.id:
                            return f"{e2.label} {rel.type.value} {e1.label}"

        return f"{entities[0]} interacts with {entities[1]}"

    def _get_layout_strategy(self, shot_type: ShotType, orientation: str) -> Dict:
        """Get layout strategy for shot type and orientation"""
        strategies = {
            ShotType.ESTABLISHING: {
                "landscape": {"strategy": "wide_environment", "focus": ["center"]},
                "portrait": {"strategy": "vertical_environment", "focus": ["center"]},
            },
            ShotType.HERO_CLOSEUP: {
                "landscape": {"strategy": "centered_hero", "focus": ["hero"]},
                "portrait": {"strategy": "vertical_hero", "focus": ["hero"]},
            },
            ShotType.MACRO_EXPLODED: {
                "landscape": {"strategy": "side_by_side_layers", "focus": ["layers"]},
                "portrait": {"strategy": "vertical_layers", "focus": ["layers"]},
            },
            ShotType.PROCESS_ACTION: {
                "landscape": {"strategy": "flow_left_to_right", "focus": ["source", "destination"]},
                "portrait": {"strategy": "flow_top_to_bottom", "focus": ["source", "destination"]},
            },
            ShotType.COMPARISON: {
                "landscape": {"strategy": "side_by_side", "focus": ["before", "after"]},
                "portrait": {"strategy": "vertical_split", "focus": ["before", "after"]},
            },
            ShotType.INTERFACE_SIM: {
                "landscape": {"strategy": "screen_centered", "focus": ["interface"]},
                "portrait": {"strategy": "screen_full", "focus": ["interface"]},
            },
            ShotType.TIMELINE_SEQUENCE: {
                "landscape": {"strategy": "horizontal_timeline", "focus": ["events"]},
                "portrait": {"strategy": "vertical_timeline", "focus": ["events"]},
            },
            ShotType.EVIDENCE_INSERT: {
                "landscape": {"strategy": "overlay_on_context", "focus": ["evidence", "context"]},
                "portrait": {"strategy": "card_overlay", "focus": ["evidence"]},
            },
            ShotType.TRANSITION_FINALE: {
                "landscape": {"strategy": "return_to_establishing", "focus": ["hero"]},
                "portrait": {"strategy": "return_to_establishing", "focus": ["hero"]},
            },
        }
        return strategies.get(shot_type, {}).get(orientation, {"strategy": "centered", "focus": ["center"]})

    def _get_background_theme(self, shot_type: ShotType) -> Dict:
        """Get background theme for shot type"""
        themes = {
            ShotType.ESTABLISHING: {"type": "studio", "lighting": "rim_blue", "color": "#0d1117"},
            ShotType.HERO_CLOSEUP: {"type": "studio", "lighting": "key_fill", "color": "#0d1117"},
            ShotType.MACRO_EXPLODED: {"type": "studio", "lighting": "dramatic", "color": "#0d1117"},
            ShotType.PROCESS_ACTION: {"type": "studio", "lighting": "rim_blue", "color": "#0d1117"},
            ShotType.COMPARISON: {"type": "gradient", "lighting": "flat", "gradient": ["#0d1117", "#161b22"]},
            ShotType.INTERFACE_SIM: {"type": "studio", "lighting": "key_fill", "color": "#0d1117"},
            ShotType.TIMELINE_SEQUENCE: {"type": "grid", "lighting": "flat", "color": "#0d1117"},
            ShotType.EVIDENCE_INSERT: {"type": "studio", "lighting": "rim_warm", "color": "#161b22"},
            ShotType.TRANSITION_FINALE: {"type": "studio", "lighting": "rim_blue", "color": "#0d1117"},
        }
        return themes.get(shot_type, {"type": "studio", "lighting": "rim_blue", "color": "#0d1117"})

    def _determine_transition(self, current: Shot, next_shot: Shot) -> TransitionType:
        """Determine transition between shots"""
        # Same continuity group = camera continuation or match cut
        if current.continuity_group and current.continuity_group == next_shot.continuity_group:
            if current.shot_type == next_shot.shot_type:
                return TransitionType.CAMERA_CONTINUATION
            return TransitionType.MATCH_CUT

        # Process to process = focus shift
        if current.shot_type == ShotType.PROCESS_ACTION and next_shot.shot_type == ShotType.PROCESS_ACTION:
            return TransitionType.MATCH_CUT

        # Establishing to detail = push through
        if current.shot_type == ShotType.ESTABLISHING and next_shot.shot_type in [ShotType.HERO_CLOSEUP, ShotType.PROCESS_ACTION]:
            return TransitionType.ZOOM_THROUGH

        # Detail to establishing = crane up
        if current.shot_type in [ShotType.HERO_CLOSEUP, ShotType.PROCESS_ACTION] and next_shot.shot_type == ShotType.ESTABLISHING:
            return TransitionType.CAMERA_CONTINUATION

        # Comparison = morph
        if current.shot_type == ShotType.COMPARISON or next_shot.shot_type == ShotType.COMPARISON:
            return TransitionType.MORPH

        # Default
        return TransitionType.CUT


def create_shot_list(
    alignment: NarrationAlignment,
    knowledge_graph: KnowledgeGraph,
    research_sources: List = None,
    fps: int = 30,
) -> ShotList:
    """Convenience function to create shot list"""
    director = Director(fps)
    return director.create_shot_list(alignment, knowledge_graph, research_sources)
