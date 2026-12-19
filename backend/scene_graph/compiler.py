"""Scene graph compiler for TechMotion Studio V2"""
import json
import logging
import uuid
from dataclasses import dataclass, asdict, field
from typing import List, Dict, Optional, Any, Union
from pathlib import Path
from enum import Enum

from ..director.planner import Shot, ShotList, ShotType, ShotScale, CameraMotion, TransitionType, VisualIntent
from ..knowledge.graph import KnowledgeGraph, Entity, EntityType, Relation, RelationType
from ..alignment.aligner import NarrationAlignment
from ..config import settings

logger = logging.getLogger(__name__)


class PrimitiveType(str, Enum):
    """Renderer primitive types"""
    LAPTOP = "laptop"
    PHONE = "phone"
    MONITOR = "monitor"
    BROWSER = "browser"
    SERVER_RACK = "serverRack"
    ROUTER = "router"
    PACKET = "packet"
    CABLE = "cable"
    GLOBE = "globe"
    CODE_EDITOR = "codeEditor"
    DATA_CHART = "dataChart"
    TIMELINE = "timeline"
    NEURAL_NETWORK = "neuralNetwork"
    CONTAINER = "container"
    DATABASE = "database"
    CACHE = "cache"
    FUNCTION = "function"
    TOKEN = "token"
    TENSOR = "tensor"
    CUSTOM = "custom"


class ActionKind(str, Enum):
    TYPE_TEXT = "typeText"
    TRAVEL = "travel"
    PULSE = "pulse"
    ROTATE = "rotate"
    SCALE = "scale"
    FADE = "fade"
    MORPH = "morph"
    HIGHLIGHT = "highlight"
    REVEAL = "reveal"
    CLICK = "click"
    INPUT = "input"
    TRANSFORM = "transform"
    CAMERA_MOVE = "cameraMove"


@dataclass
class SceneObject:
    id: str
    type: PrimitiveType
    position: Optional[List[float]] = None  # [x, y, z]
    rotation: Optional[List[float]] = None  # [x, y, z] euler
    scale: Optional[List[float]] = None  # [x, y, z]
    material: Optional[str] = None
    props: Dict[str, Any] = field(default_factory=dict)
    visible_from: int = 0
    visible_to: int = 999999
    parent: Optional[str] = None
    continuity_id: Optional[str] = None  # For cross-shot continuity


@dataclass
class SceneAction:
    target: str
    kind: ActionKind
    start: int
    end: int
    params: Dict[str, Any] = field(default_factory=dict)
    easing: str = "easeOutCubic"


@dataclass
class CameraConfig:
    type: str = "perspective"  # perspective, orthographic
    preset: Optional[str] = None  # isometric, front, side, top, closeup, wide
    position: Optional[List[float]] = None
    target: Optional[List[float]] = None
    fov: float = 50.0
    motion: Optional[str] = None  # static, slowDolly, orbit, pushThrough, focusShift, zoom, pan
    motion_params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LayoutConfig:
    landscape: Dict[str, Any] = field(default_factory=dict)
    portrait: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BackgroundConfig:
    type: str = "studio"  # studio, gradient, grid, solid, custom
    lighting: str = "rimBlue"  # rimBlue, rimWarm, keyFill, dramatic, flat
    color: str = "#0d1117"
    gradient: Optional[List[str]] = None


@dataclass
class CompiledScene:
    schema_version: int = 2
    duration_frames: int = 900
    fps: int = 30
    shot_id: str = ""
    intent: str = ""
    continuity_group: Optional[str] = None
    knowledge_refs: List[str] = field(default_factory=list)
    objects: List[SceneObject] = field(default_factory=list)
    actions: List[SceneAction] = field(default_factory=list)
    camera: CameraConfig = field(default_factory=CameraConfig)
    layout: LayoutConfig = field(default_factory=LayoutConfig)
    background: BackgroundConfig = field(default_factory=BackgroundConfig)
    source_ids: List[str] = field(default_factory=list)
    narration_text: str = ""
    start_frame: int = 0
    end_frame: int = 0


@dataclass
class CompiledStoryboard:
    duration_frames: int
    fps: int
    scenes: List[CompiledScene]
    schema_version: int = 2
    global_objects: List[SceneObject] = field(default_factory=list)
    continuity_groups: Dict[str, List[str]] = field(default_factory=dict)


class SceneGraphCompiler:
    """Compiles shot list and knowledge graph into renderer-ready scene graphs"""

    # Entity type to primitive mapping
    ENTITY_TO_PRIMITIVE = {
        EntityType.DEVICE: PrimitiveType.LAPTOP,
        EntityType.SERVER: PrimitiveType.SERVER_RACK,
        EntityType.ROUTER: PrimitiveType.ROUTER,
        EntityType.DOMAIN: PrimitiveType.BROWSER,  # Shown in browser address bar
        EntityType.IP_ADDRESS: PrimitiveType.PACKET,  # As packet label
        EntityType.PROTOCOL: PrimitiveType.PACKET,
        EntityType.SOFTWARE: PrimitiveType.CODE_EDITOR,
        EntityType.FUNCTION: PrimitiveType.FUNCTION,
        EntityType.CONTAINER: PrimitiveType.CONTAINER,
        EntityType.NETWORK: PrimitiveType.GLOBE,
        EntityType.CABLE: PrimitiveType.CABLE,
        EntityType.DATA_CENTER: PrimitiveType.SERVER_RACK,
    }

    # Shot type to default objects
    SHOT_DEFAULT_OBJECTS = {
        ShotType.ESTABLISHING: [PrimitiveType.LAPTOP],
        ShotType.HERO_CLOSEUP: [PrimitiveType.LAPTOP, PrimitiveType.BROWSER],
        ShotType.MACRO_EXPLODED: [PrimitiveType.LAPTOP, PrimitiveType.SERVER_RACK],
        ShotType.PROCESS_ACTION: [PrimitiveType.LAPTOP, PrimitiveType.SERVER_RACK, PrimitiveType.PACKET],
        ShotType.COMPARISON: [PrimitiveType.CODE_EDITOR, PrimitiveType.CODE_EDITOR],
        ShotType.INTERFACE_SIM: [PrimitiveType.LAPTOP, PrimitiveType.BROWSER, PrimitiveType.CODE_EDITOR],
        ShotType.TIMELINE_SEQUENCE: [PrimitiveType.TIMELINE],
        ShotType.EVIDENCE_INSERT: [PrimitiveType.DATA_CHART],
        ShotType.TRANSITION_FINALE: [PrimitiveType.LAPTOP, PrimitiveType.BROWSER],
    }

    def __init__(self, fps: int = 30):
        self.fps = fps
        self.object_counter = 0
        self.action_counter = 0
        self.continuity_map: Dict[str, str] = {}  # entity_id -> continuity_id

    def _new_object_id(self, prefix: str = "obj") -> str:
        self.object_counter += 1
        return f"{prefix}_{self.object_counter}"

    def _new_action_id(self) -> str:
        self.action_counter += 1
        return f"act_{self.action_counter}"

    def _get_continuity_id(self, entity_key: str) -> str:
        """Get or create continuity ID for cross-shot object persistence"""
        if entity_key not in self.continuity_map:
            self.continuity_map[entity_key] = f"cont_{uuid.uuid4().hex[:8]}"
        return self.continuity_map[entity_key]

    def compile_shot(
        self,
        shot: Shot,
        knowledge_graph: KnowledgeGraph,
        global_objects: List[SceneObject] = None,
    ) -> CompiledScene:
        """Compile a single shot into a scene graph"""
        scene = CompiledScene(
            duration_frames=shot.end_frame - shot.start_frame,
            fps=self.fps,
            shot_id=shot.shot_id,
            intent=shot.visual_intent.primary_action,
            continuity_group=shot.continuity_group,
            knowledge_refs=shot.objects,
            narration_text=shot.narration_text,
            start_frame=shot.start_frame,
            end_frame=shot.end_frame,
        )

        # Create objects for this shot
        objects = self._create_shot_objects(shot, knowledge_graph, global_objects)
        scene.objects = objects

        # Create actions for this shot
        actions = self._create_shot_actions(shot, objects, knowledge_graph)
        scene.actions = actions

        # Camera config
        scene.camera = self._create_camera_config(shot)

        # Layout config
        scene.layout = LayoutConfig(
            landscape=shot.layout_landscape,
            portrait=shot.layout_portrait,
        )

        # Background
        scene.background = BackgroundConfig(**shot.background)

        # Source refs
        scene.source_ids = shot.source_refs

        return scene

    def _create_shot_objects(
        self,
        shot: Shot,
        kg: KnowledgeGraph,
        global_objects: List[SceneObject] = None,
    ) -> List[SceneObject]:
        """Create scene objects for a shot"""
        objects = []

        # Start with global objects that are visible in this shot
        if global_objects:
            for gobj in global_objects:
                if gobj.visible_from <= shot.start_frame < gobj.visible_to:
                    # Clone with shot-local timing
                    obj = SceneObject(
                        id=gobj.id,
                        type=gobj.type,
                        position=gobj.position,
                        rotation=gobj.rotation,
                        scale=gobj.scale,
                        material=gobj.material,
                        props=gobj.props.copy(),
                        visible_from=max(gobj.visible_from, shot.start_frame),
                        visible_to=min(gobj.visible_to, shot.end_frame),
                        parent=gobj.parent,
                        continuity_id=gobj.continuity_id,
                    )
                    objects.append(obj)

        # Add shot-specific objects based on shot type and key entities
        shot_objects = self._create_objects_for_shot_type(shot, kg)
        objects.extend(shot_objects)

        return objects

    def _create_objects_for_shot_type(
        self,
        shot: Shot,
        kg: KnowledgeGraph,
    ) -> List[SceneObject]:
        """Create objects specific to shot type"""
        objects = []

        # Get entities referenced in this shot
        shot_entities = []
        for entity_key in shot.objects:
            entity = kg.entities.get(entity_key)
            if entity:
                shot_entities.append(entity)

        # Create objects based on shot type
        if shot.shot_type == ShotType.ESTABLISHING:
            # Laptop as hero
            laptop = SceneObject(
                id=self._new_object_id("laptop"),
                type=PrimitiveType.LAPTOP,
                position=[0, 0, 0],
                scale=[1, 1, 1],
                material="brushedMetal",
                props={
                    "screen": "browserOriginal",
                    "url": self._get_entity_prop(shot_entities, "domain", "example.com"),
                    "angle": -0.2,
                },
                visible_from=shot.start_frame,
                visible_to=shot.end_frame,
                continuity_id=self._get_continuity_id("hero_laptop"),
            )
            objects.append(laptop)

        elif shot.shot_type == ShotType.HERO_CLOSEUP:
            # Browser closeup
            browser = SceneObject(
                id=self._new_object_id("browser"),
                type=PrimitiveType.BROWSER,
                position=[0, 0, 0],
                scale=[1.2, 1.2, 1],
                props={
                    "url": self._get_entity_prop(shot_entities, "domain", "example.com"),
                    "showAddressBar": True,
                    "typeProgress": 0,
                },
                visible_from=shot.start_frame,
                visible_to=shot.end_frame,
                continuity_id=self._get_continuity_id("browser_closeup"),
            )
            objects.append(browser)

        elif shot.shot_type == ShotType.PROCESS_ACTION:
            # Client and server with packet
            client = SceneObject(
                id=self._new_object_id("client"),
                type=PrimitiveType.LAPTOP,
                position=[-2, 0, 0],
                scale=[0.7, 0.7, 0.7],
                material="brushedMetal",
                props={"screen": "browserOriginal", "label": "Client"},
                visible_from=shot.start_frame,
                visible_to=shot.end_frame,
                continuity_id=self._get_continuity_id("client"),
            )
            objects.append(client)

            server = SceneObject(
                id=self._new_object_id("server"),
                type=PrimitiveType.SERVER_RACK,
                position=[2, 0, 0],
                scale=[0.7, 0.7, 0.7],
                material="darkSteel",
                props={"label": "Server", "slots": 4},
                visible_from=shot.start_frame,
                visible_to=shot.end_frame,
                continuity_id=self._get_continuity_id("server"),
            )
            objects.append(server)

            # Connector
            connector = SceneObject(
                id=self._new_object_id("connector"),
                type=PrimitiveType.CABLE,
                position=[0, 0, 0],
                props={"style": "fiberGlow", "from": "client", "to": "server"},
                visible_from=shot.start_frame,
                visible_to=shot.end_frame,
            )
            objects.append(connector)

            # Packet
            packet = SceneObject(
                id=self._new_object_id("packet"),
                type=PrimitiveType.PACKET,
                position=[0, 0, 0],
                props={
                    "label": self._get_packet_label(shot),
                    "from": "client",
                    "to": "server",
                },
                visible_from=shot.start_frame,
                visible_to=shot.end_frame,
            )
            objects.append(packet)

        elif shot.shot_type == ShotType.COMPARISON:
            # Two code editors side by side
            for i, label in enumerate(["before", "after"]):
                editor = SceneObject(
                    id=self._new_object_id(f"editor_{label}"),
                    type=PrimitiveType.CODE_EDITOR,
                    position=[-1 + i * 2, 0, 0],
                    scale=[0.8, 0.8, 1],
                    props={
                        "language": "html",
                        "theme": "dark",
                        "label": label.capitalize(),
                    },
                    visible_from=shot.start_frame,
                    visible_to=shot.end_frame,
                )
                objects.append(editor)

        elif shot.shot_type == ShotType.INTERFACE_SIM:
            # Laptop with browser and code
            laptop = SceneObject(
                id=self._new_object_id("laptop"),
                type=PrimitiveType.LAPTOP,
                position=[0, 0, 0],
                scale=[0.8, 0.8, 0.8],
                material="brushedMetal",
                props={
                    "screen": "browserOriginal",
                    "url": self._get_entity_prop(shot_entities, "domain", "example.com"),
                },
                visible_from=shot.start_frame,
                visible_to=shot.end_frame,
                continuity_id=self._get_continuity_id("hero_laptop"),
            )
            objects.append(laptop)

            # Code editor overlay
            editor = SceneObject(
                id=self._new_object_id("code"),
                type=PrimitiveType.CODE_EDITOR,
                position=[2, 0.5, 0],
                scale=[0.5, 0.5, 1],
                props={
                    "language": "javascript",
                    "theme": "dark",
                    "showCursor": True,
                },
                visible_from=shot.start_frame,
                visible_to=shot.end_frame,
            )
            objects.append(editor)

        elif shot.shot_type == ShotType.MACRO_EXPLODED:
            # Exploded view of device/server
            if "server" in [e.label.lower() for e in shot_entities]:
                server = SceneObject(
                    id=self._new_object_id("server_exploded"),
                    type=PrimitiveType.SERVER_RACK,
                    position=[0, 0, 0],
                    scale=[1, 1, 1],
                    material="darkSteel",
                    props={"exploded": True, "showInternals": True, "slots": 8},
                    visible_from=shot.start_frame,
                    visible_to=shot.end_frame,
                )
                objects.append(server)
            else:
                laptop = SceneObject(
                    id=self._new_object_id("laptop_exploded"),
                    type=PrimitiveType.LAPTOP,
                    position=[0, 0, 0],
                    scale=[1, 1, 1],
                    material="brushedMetal",
                    props={"exploded": True, "showInternals": True},
                    visible_from=shot.start_frame,
                    visible_to=shot.end_frame,
                )
                objects.append(laptop)

        elif shot.shot_type == ShotType.TIMELINE_SEQUENCE:
            timeline = SceneObject(
                id=self._new_object_id("timeline"),
                type=PrimitiveType.TIMELINE,
                position=[0, 0, 0],
                scale=[1.5, 1, 1],
                props={
                    "events": self._get_timeline_events(shot, kg),
                    "orientation": "horizontal",
                },
                visible_from=shot.start_frame,
                visible_to=shot.end_frame,
            )
            objects.append(timeline)

        elif shot.shot_type == ShotType.EVIDENCE_INSERT:
            chart = SceneObject(
                id=self._new_object_id("chart"),
                type=PrimitiveType.DATA_CHART,
                position=[0, 0, 0],
                scale=[1, 1, 1],
                props={
                    "type": "bar",
                    "title": "Evidence",
                    "data": self._get_chart_data(shot, kg),
                },
                visible_from=shot.start_frame,
                visible_to=shot.end_frame,
            )
            objects.append(chart)

        elif shot.shot_type == ShotType.TRANSITION_FINALE:
            # Return to establishing shot
            laptop = SceneObject(
                id=self._new_object_id("laptop"),
                type=PrimitiveType.LAPTOP,
                position=[0, 0, 0],
                scale=[1, 1, 1],
                material="brushedMetal",
                props={
                    "screen": "browserOriginal",
                    "url": self._get_entity_prop(shot_entities, "domain", "example.com"),
                    "pageLoaded": True,
                },
                visible_from=shot.start_frame,
                visible_to=shot.end_frame,
                continuity_id=self._get_continuity_id("hero_laptop"),
            )
            objects.append(laptop)

        return objects

    def _get_entity_prop(self, entities: List[Entity], prop_type: str, default: str) -> str:
        """Get property from shot entities"""
        for e in entities:
            if prop_type in e.label.lower() or e.type.value == prop_type:
                return e.label
        return default

    def _get_packet_label(self, shot: Shot) -> str:
        """Determine packet label from shot context"""
        text = shot.narration_text.lower()
        if "dns" in text or "query" in text:
            return "DNS Query"
        elif "syn" in text or "handshake" in text:
            return "SYN"
        elif "tls" in text or "client hello" in text:
            return "Client Hello"
        elif "http" in text or "get" in text:
            return "GET /"
        elif "response" in text or "answer" in text:
            return "Response"
        return "Packet"

    def _get_timeline_events(self, shot: Shot, kg: KnowledgeGraph) -> List[Dict]:
        """Get timeline events for this shot"""
        events = []
        for event in kg.events.values():
            if event.frame_start and event.frame_end:
                if event.frame_start >= shot.start_frame and event.frame_end <= shot.end_frame:
                    events.append({
                        "id": event.id,
                        "label": event.narration_anchor or event.type,
                        "start": event.frame_start,
                        "end": event.frame_end,
                        "actor": event.actor,
                    })
        return events

    def _get_chart_data(self, shot: Shot, kg: KnowledgeGraph) -> List[Dict]:
        """Get chart data for evidence insert"""
        # Placeholder - would extract from claims/evidence
        return [
            {"label": "Source A", "value": 85, "color": "#58a6ff"},
            {"label": "Source B", "value": 92, "color": "#3fb950"},
            {"label": "Source C", "value": 78, "color": "#a371f7"},
        ]

    def _create_shot_actions(
        self,
        shot: Shot,
        objects: List[SceneObject],
        kg: KnowledgeGraph,
    ) -> List[SceneAction]:
        """Create actions for a shot"""
        actions = []

        # Find key objects
        laptop = next((o for o in objects if o.type == PrimitiveType.LAPTOP), None)
        browser = next((o for o in objects if o.type == PrimitiveType.BROWSER), None)
        server = next((o for o in objects if o.type == PrimitiveType.SERVER_RACK), None)
        packet = next((o for o in objects if o.type == PrimitiveType.PACKET), None)
        connector = next((o for o in objects if o.type == PrimitiveType.CABLE), None)
        editor = next((o for o in objects if o.type == PrimitiveType.CODE_EDITOR), None)
        chart = next((o for o in objects if o.type == PrimitiveType.DATA_CHART), None)

        shot_duration = shot.end_frame - shot.start_frame

        if shot.shot_type == ShotType.ESTABLISHING:
            # Type URL in browser
            if browser:
                actions.append(SceneAction(
                    target=browser.id,
                    kind=ActionKind.TYPE_TEXT,
                    start=shot.start_frame,
                    end=shot.start_frame + int(shot_duration * 0.4),
                    params={"field": "url", "text": browser.props.get("url", "example.com")},
                ))

            # Camera dolly
            actions.append(SceneAction(
                target="camera",
                kind=ActionKind.CAMERA_MOVE,
                start=shot.start_frame + int(shot_duration * 0.5),
                end=shot.end_frame,
                params={"type": "pushThrough", "distance": 1.5},
            ))

        elif shot.shot_type == ShotType.HERO_CLOSEUP:
            # Type URL
            if browser:
                actions.append(SceneAction(
                    target=browser.id,
                    kind=ActionKind.TYPE_TEXT,
                    start=shot.start_frame,
                    end=shot.start_frame + int(shot_duration * 0.6),
                    params={"field": "url", "text": browser.props.get("url", "example.com")},
                ))

            # Show spinner
            actions.append(SceneAction(
                target=browser.id,
                kind=ActionKind.HIGHLIGHT,
                start=shot.start_frame + int(shot_duration * 0.7),
                end=shot.end_frame,
                params={"element": "spinner", "visible": True},
            ))

        elif shot.shot_type == ShotType.PROCESS_ACTION:
            text = shot.narration_text.lower()

            if "dns" in text or "query" in text:
                # DNS query/response
                if packet and connector:
                    actions.append(SceneAction(
                        target=packet.id,
                        kind=ActionKind.TRAVEL,
                        start=shot.start_frame + int(shot_duration * 0.1),
                        end=shot.start_frame + int(shot_duration * 0.5),
                        params={"path": connector.id, "direction": "forward"},
                    ))
                    actions.append(SceneAction(
                        target=server.id if server else "",
                        kind=ActionKind.PULSE,
                        start=shot.start_frame + int(shot_duration * 0.5),
                        end=shot.start_frame + int(shot_duration * 0.7),
                        params={"intensity": 0.8},
                    ))
                    actions.append(SceneAction(
                        target=packet.id,
                        kind=ActionKind.TRAVEL,
                        start=shot.start_frame + int(shot_duration * 0.7),
                        end=shot.end_frame,
                        params={"path": connector.id, "direction": "reverse"},
                    ))

            elif "tcp" in text or "handshake" in text or "tls" in text:
                # Connection handshake
                if packet and connector:
                    actions.append(SceneAction(
                        target=packet.id,
                        kind=ActionKind.TRAVEL,
                        start=shot.start_frame,
                        end=shot.start_frame + int(shot_duration * 0.33),
                        params={"path": connector.id, "direction": "forward", "label": "SYN"},
                    ))
                    actions.append(SceneAction(
                        target=packet.id,
                        kind=ActionKind.TRAVEL,
                        start=shot.start_frame + int(shot_duration * 0.33),
                        end=shot.start_frame + int(shot_duration * 0.66),
                        params={"path": connector.id, "direction": "reverse", "label": "SYN-ACK"},
                    ))
                    actions.append(SceneAction(
                        target=packet.id,
                        kind=ActionKind.TRAVEL,
                        start=shot.start_frame + int(shot_duration * 0.66),
                        end=shot.end_frame,
                        params={"path": connector.id, "direction": "forward", "label": "Encrypted"},
                    ))

            elif "http" in text or "request" in text or "response" in text:
                # HTTP request/response
                if packet and connector:
                    actions.append(SceneAction(
                        target=packet.id,
                        kind=ActionKind.TRAVEL,
                        start=shot.start_frame,
                        end=shot.start_frame + int(shot_duration * 0.4),
                        params={"path": connector.id, "direction": "forward", "label": "GET /"},
                    ))
                    actions.append(SceneAction(
                        target=packet.id,
                        kind=ActionKind.TRAVEL,
                        start=shot.start_frame + int(shot_duration * 0.4),
                        end=shot.end_frame,
                        params={"path": connector.id, "direction": "reverse", "label": "200 OK"},
                    ))

        elif shot.shot_type == ShotType.COMPARISON:
            # Reveal code progressively
            for i, obj in enumerate([o for o in objects if o.type == PrimitiveType.CODE_EDITOR]):
                actions.append(SceneAction(
                    target=obj.id,
                    kind=ActionKind.REVEAL,
                    start=shot.start_frame + int(shot_duration * 0.2 * i),
                    end=shot.end_frame,
                    params={"progress": 1.0},
                ))

        elif shot.shot_type == ShotType.INTERFACE_SIM:
            # Show code, then highlight interaction
            if editor:
                actions.append(SceneAction(
                    target=editor.id,
                    kind=ActionKind.REVEAL,
                    start=shot.start_frame,
                    end=shot.start_frame + int(shot_duration * 0.5),
                    params={"progress": 1.0},
                ))
                actions.append(SceneAction(
                    target=editor.id,
                    kind=ActionKind.HIGHLIGHT,
                    start=shot.start_frame + int(shot_duration * 0.5),
                    end=shot.end_frame,
                    params={"line": 8, "type": "click"},
                ))

        elif shot.shot_type == ShotType.MACRO_EXPLODED:
            # Explode animation
            for obj in objects:
                if obj.props.get("exploded"):
                    actions.append(SceneAction(
                        target=obj.id,
                        kind=ActionKind.SCALE,
                        start=shot.start_frame,
                        end=shot.start_frame + int(shot_duration * 0.5),
                        params={"from": [1, 1, 1], "to": [1.5, 1.5, 1.5]},
                    ))

        elif shot.shot_type == ShotType.TIMELINE_SEQUENCE:
            # Reveal timeline events
            actions.append(SceneAction(
                target="timeline",
                kind=ActionKind.REVEAL,
                start=shot.start_frame,
                end=shot.end_frame,
                params={"progress": 1.0},
            ))

        elif shot.shot_type == ShotType.EVIDENCE_INSERT:
            # Animate chart
            if chart:
                actions.append(SceneAction(
                    target=chart.id,
                    kind=ActionKind.REVEAL,
                    start=shot.start_frame,
                    end=shot.end_frame,
                    params={"animateProgress": 1.0},
                ))

        elif shot.shot_type == ShotType.TRANSITION_FINALE:
            # Camera pull back
            actions.append(SceneAction(
                target="camera",
                kind=ActionKind.CAMERA_MOVE,
                start=shot.start_frame,
                end=shot.start_frame + int(shot_duration * 0.5),
                params={"type": "pullBack", "distance": 2.0},
            ))
            # Show "Page Loaded"
            actions.append(SceneAction(
                target="overlay",
                kind=ActionKind.FADE,
                start=shot.start_frame + int(shot_duration * 0.5),
                end=shot.end_frame,
                params={"text": "Page Loaded Successfully", "opacity": 1.0},
            ))

        if not actions and objects:
            actions.append(SceneAction(objects[0].id, ActionKind.FADE, shot.start_frame,
                                       min(shot.end_frame, shot.start_frame + max(1, self.fps // 2)),
                                       params={"from": 0, "to": 1}))
        return actions

    def _create_camera_config(self, shot: Shot) -> CameraConfig:
        """Create camera configuration for shot"""
        presets = {
            ShotType.ESTABLISHING: "isometric",
            ShotType.HERO_CLOSEUP: "closeup",
            ShotType.MACRO_EXPLODED: "isometric",
            ShotType.PROCESS_ACTION: "isometric",
            ShotType.COMPARISON: "front",
            ShotType.INTERFACE_SIM: "front",
            ShotType.TIMELINE_SEQUENCE: "top",
            ShotType.EVIDENCE_INSERT: "front",
            ShotType.TRANSITION_FINALE: "wide",
        }

        return CameraConfig(
            type="perspective",
            preset=presets.get(shot.shot_type, "isometric"),
            motion=shot.camera_motion.value,
            fov=50.0,
        )

    def compile_storyboard(
        self,
        shot_list: ShotList,
        knowledge_graph: KnowledgeGraph,
    ) -> CompiledStoryboard:
        """Compile full storyboard from shot list"""
        scenes = []
        global_objects = []

        for shot in shot_list.shots:
            scene = self.compile_shot(shot, knowledge_graph, global_objects)
            scenes.append(scene)

            # Track objects for continuity
            for obj in scene.objects:
                if obj.continuity_id:
                    # Check if already in global_objects
                    existing = next((g for g in global_objects if g.continuity_id == obj.continuity_id), None)
                    if not existing:
                        global_obj = SceneObject(
                            id=obj.id,
                            type=obj.type,
                            position=obj.position,
                            rotation=obj.rotation,
                            scale=obj.scale,
                            material=obj.material,
                            props=obj.props,
                            visible_from=obj.visible_from,
                            visible_to=obj.visible_to,
                            parent=obj.parent,
                            continuity_id=obj.continuity_id,
                        )
                        global_objects.append(global_obj)
                    else:
                        # Extend visibility
                        existing.visible_to = max(existing.visible_to, obj.visible_to)

        return CompiledStoryboard(
            schema_version=2,
            duration_frames=shot_list.total_frames,
            fps=shot_list.fps,
            scenes=scenes,
            global_objects=global_objects,
            continuity_groups=shot_list.continuity_groups,
        )

    def save_storyboard(self, storyboard: CompiledStoryboard, path: Path):
        """Save compiled storyboard to JSON"""
        data = {
            "schema_version": storyboard.schema_version,
            "duration_frames": storyboard.duration_frames,
            "fps": storyboard.fps,
            "scenes": [self._scene_to_dict(s) for s in storyboard.scenes],
            "global_objects": [asdict(g) for g in storyboard.global_objects],
            "continuity_groups": storyboard.continuity_groups,
        }
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False))

    def _scene_to_dict(self, scene: CompiledScene) -> Dict:
        return {
            "schema_version": scene.schema_version,
            "duration_frames": scene.duration_frames,
            "fps": scene.fps,
            "shot_id": scene.shot_id,
            "intent": scene.intent,
            "continuity_group": scene.continuity_group,
            "knowledge_refs": scene.knowledge_refs,
            "objects": [asdict(o) for o in scene.objects],
            "actions": [asdict(a) for a in scene.actions],
            "camera": asdict(scene.camera),
            "layout": asdict(scene.layout),
            "background": asdict(scene.background),
            "source_ids": scene.source_ids,
            "narration_text": scene.narration_text,
            "start_frame": scene.start_frame,
            "end_frame": scene.end_frame,
        }

    @classmethod
    def load_storyboard(cls, path: Path) -> CompiledStoryboard:
        """Load storyboard from JSON"""
        data = json.loads(path.read_text())
        scenes = [CompiledScene(**s) for s in data["scenes"]]
        global_objects = [SceneObject(**g) for g in data.get("global_objects", [])]
        return CompiledStoryboard(
            schema_version=data["schema_version"],
            duration_frames=data["duration_frames"],
            fps=data["fps"],
            scenes=scenes,
            global_objects=global_objects,
            continuity_groups=data.get("continuity_groups", {}),
        )


def compile_scene_graph(
    shot_list: ShotList,
    knowledge_graph: KnowledgeGraph,
    fps: int = 30,
) -> CompiledStoryboard:
    """Convenience function to compile scene graph"""
    compiler = SceneGraphCompiler(fps)
    return compiler.compile_storyboard(shot_list, knowledge_graph)
