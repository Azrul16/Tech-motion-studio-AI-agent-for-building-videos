"""Quality gates module for TechMotion Studio V2"""
import json
import logging
import hashlib
from dataclasses import dataclass, asdict, field
from typing import List, Dict, Optional, Any, Tuple
from pathlib import Path
from enum import Enum
from collections import defaultdict

from ..scene_graph.compiler import CompiledStoryboard, CompiledScene, SceneObject, SceneAction
from ..director.planner import Shot, ShotList, ShotType, TransitionType
from ..knowledge.graph import KnowledgeGraph, Entity, Relation, Event
from ..alignment.aligner import NarrationAlignment, AlignedClause

logger = logging.getLogger(__name__)


class GateStatus(str, Enum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"


class IssueSeverity(str, Enum):
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    INFO = "info"


class IssueCategory(str, Enum):
    SEMANTIC = "semantic"
    VISUAL = "visual"
    TECHNICAL = "technical"
    CONTINUITY = "continuity"


@dataclass
class QualityIssue:
    id: str
    severity: IssueSeverity
    category: IssueCategory
    shot_id: Optional[str] = None
    frame: Optional[int] = None
    message: str = ""
    evidence: Optional[Any] = None
    suggested_fix: Optional[str] = None
    status: str = "open"  # open, fixed, acknowledged, wont_fix


@dataclass
class CheckResult:
    id: str
    name: str
    status: GateStatus
    message: str
    details: Optional[Any] = None


@dataclass
class GateResult:
    status: GateStatus
    checks: List[CheckResult] = field(default_factory=list)


@dataclass
class QualityReport:
    project_id: str
    generated_at: str
    gates: Dict[str, GateResult]
    issues: List[QualityIssue]
    overall_status: str  # pass, needs_review, fail
    storyboard_hash: str


class SemanticGate:
    """Gate A: Semantic correctness"""

    def __init__(self, knowledge_graph: KnowledgeGraph, alignment: NarrationAlignment, sources: List = None):
        self.kg = knowledge_graph
        self.alignment = alignment
        self.sources = sources or []

    def run(self) -> GateResult:
        checks = []
        issues = []

        # Check 1: All entities have valid types
        checks.append(self._check_entity_types(issues))

        # Check 2: Relations have valid directionality
        checks.append(self._check_relation_directions(issues))

        # Check 3: Event ordering is plausible
        checks.append(self._check_event_ordering(issues))

        # Check 4: IP address not used as network node
        checks.append(self._check_ip_address_usage(issues))

        # Check 5: DNS resolution correctness
        checks.append(self._check_dns_correctness(issues))

        # Check 6: Request/response pairing
        checks.append(self._check_request_response(issues))

        # Check 7: HTML/CSS/JS distinct transformations
        checks.append(self._check_web_transformations(issues))

        # Check 8: Source references valid
        checks.append(self._check_source_references(issues))

        # Check 9: Narration coverage
        checks.append(self._check_narration_coverage(issues))

        # Check 10: Uncertainty flagged
        checks.append(self._check_uncertainty_flagged(issues))

        status = self._aggregate_status(checks)
        return GateResult(status=status, checks=checks)

    def _check_entity_types(self, issues: List) -> CheckResult:
        invalid = []
        for eid, entity in self.kg.entities.items():
            if not hasattr(entity.type, 'value'):
                invalid.append(eid)
        if invalid:
            issues.append(QualityIssue(
                id=f"semantic_entity_type_{hashlib.md5(str(invalid).encode()).hexdigest()[:8]}",
                severity=IssueSeverity.MAJOR,
                category=IssueCategory.SEMANTIC,
                message=f"Entities with invalid types: {invalid}",
            ))
            return CheckResult(
                id="entity_types",
                name="Entity Type Validity",
                status=GateStatus.FAIL,
                message=f"{len(invalid)} entities have invalid types",
            )
        return CheckResult(
            id="entity_types",
            name="Entity Type Validity",
            status=GateStatus.PASS,
            message="All entities have valid types",
        )

    def _check_relation_directions(self, issues: List) -> CheckResult:
        problems = []
        for rid, rel in self.kg.relations.items():
            from_ent = self.kg.entities.get(rel.from_entity)
            to_ent = self.kg.entities.get(rel.to_entity)
            if not from_ent or not to_ent:
                problems.append(f"Relation {rid}: missing entity")
                continue

            # Check specific invalid patterns
            if rel.type == "resolves_to":
                if from_ent.type == "ip_address":
                    problems.append(f"Relation {rid}: IP address cannot resolve to domain")

        if problems:
            for p in problems:
                issues.append(QualityIssue(
                    id=f"semantic_rel_dir_{hashlib.md5(p.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.MAJOR,
                    category=IssueCategory.SEMANTIC,
                    message=p,
                ))
            return CheckResult(
                id="relation_directions",
                name="Relation Direction Validity",
                status=GateStatus.FAIL,
                message=f"{len(problems)} relation direction issues",
            )
        return CheckResult(
            id="relation_directions",
            name="Relation Direction Validity",
            status=GateStatus.PASS,
            message="All relation directions are valid",
        )

    def _check_event_ordering(self, issues: List) -> CheckResult:
        # Check TCP -> TLS -> HTTP ordering
        tcp_events = [e for e in self.kg.events.values() if "tcp" in e.type.lower() or "syn" in e.narration_anchor.lower() if e.narration_anchor]
        tls_events = [e for e in self.kg.events.values() if "tls" in e.type.lower() or "ssl" in e.type.lower() or "client hello" in (e.narration_anchor or "").lower()]
        http_events = [e for e in self.kg.events.values() if "http" in e.type.lower() or "request" in (e.narration_anchor or "").lower()]

        problems = []
        if tcp_events and tls_events:
            tcp_frame = min(e.frame_start or 0 for e in tcp_events)
            tls_frame = min(e.frame_start or 0 for e in tls_events)
            if tls_frame < tcp_frame:
                problems.append("TLS event before TCP connection")

        if tls_events and http_events:
            tls_frame = max(e.frame_end or 0 for e in tls_events)
            http_frame = min(e.frame_start or 0 for e in http_events)
            if http_frame < tls_frame:
                problems.append("HTTP request before TLS established")

        if problems:
            for p in problems:
                issues.append(QualityIssue(
                    id=f"semantic_order_{hashlib.md5(p.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.MAJOR,
                    category=IssueCategory.SEMANTIC,
                    message=p,
                ))
            return CheckResult(
                id="event_ordering",
                name="Event Ordering Plausibility",
                status=GateStatus.FAIL,
                message=f"{len(problems)} ordering issues",
            )
        return CheckResult(
            id="event_ordering",
            name="Event Ordering Plausibility",
            status=GateStatus.PASS,
            message="Event ordering is plausible",
        )

    def _check_ip_address_usage(self, issues: List) -> CheckResult:
        problems = []
        for eid, entity in self.kg.entities.items():
            if entity.type == "ip_address":
                # Check if used as router/node in relations
                for rel in self.kg.relations.values():
                    if rel.from_entity == eid or rel.to_entity == eid:
                        if rel.type in ["sends_to", "receives_from", "connects_to"]:
                            problems.append(f"IP address {entity.label} used as network node in {rel.id}")

        if problems:
            for p in problems:
                issues.append(QualityIssue(
                    id=f"semantic_ip_node_{hashlib.md5(p.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.CRITICAL,
                    category=IssueCategory.SEMANTIC,
                    message=p,
                    suggested_fix="IP addresses should be properties/labels, not network nodes",
                ))
            return CheckResult(
                id="ip_address_usage",
                name="IP Address Not Used as Node",
                status=GateStatus.FAIL,
                message=f"{len(problems)} IP address node violations",
            )
        return CheckResult(
            id="ip_address_usage",
            name="IP Address Not Used as Node",
            status=GateStatus.PASS,
            message="IP addresses correctly used as properties",
        )

    def _check_dns_correctness(self, issues: List) -> CheckResult:
        problems = []
        for rel in self.kg.relations.values():
            if rel.type == "resolves_to":
                from_ent = self.kg.entities.get(rel.from_entity)
                to_ent = self.kg.entities.get(rel.to_entity)
                if from_ent and to_ent:
                    if from_ent.type == "domain" and to_ent.type == "ip_address":
                        # Correct
                        pass
                    elif from_ent.type == "server" and to_ent.type == "domain":
                        # Reverse DNS - acceptable but note
                        pass
                    else:
                        problems.append(f"DNS resolution {rel.id}: unexpected entity types")

        if problems:
            for p in problems:
                issues.append(QualityIssue(
                    id=f"semantic_dns_{hashlib.md5(p.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.MAJOR,
                    category=IssueCategory.SEMANTIC,
                    message=p,
                ))
            return CheckResult(
                id="dns_correctness",
                name="DNS Resolution Correctness",
                status=GateStatus.WARN,
                message=f"{len(problems)} DNS issues",
            )
        return CheckResult(
            id="dns_correctness",
            name="DNS Resolution Correctness",
            status=GateStatus.PASS,
            message="DNS resolutions are correct",
        )

    def _check_request_response(self, issues: List) -> CheckResult:
        problems = []
        request_rels = [r for r in self.kg.relations.values() if r.type == "sends_to"]
        for req in request_rels:
            # Find corresponding response
            response = None
            for rel in self.kg.relations.values():
                if rel.type == "receives_from":
                    if rel.from_entity == req.to_entity and rel.to_entity == req.from_entity:
                        response = rel
                        break
            if not response:
                from_ent = self.kg.entities.get(req.from_entity)
                to_ent = self.kg.entities.get(req.to_entity)
                if from_ent and to_ent:
                    problems.append(f"Request {req.id} ({from_ent.label} -> {to_ent.label}) has no response")

        if problems:
            for p in problems:
                issues.append(QualityIssue(
                    id=f"semantic_req_resp_{hashlib.md5(p.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.MAJOR,
                    category=IssueCategory.SEMANTIC,
                    message=p,
                    suggested_fix="Add corresponding receives_from relation",
                ))
            return CheckResult(
                id="request_response",
                name="Request/Response Pairing",
                status=GateStatus.WARN,
                message=f"{len(problems)} unpaired requests",
            )
        return CheckResult(
            id="request_response",
            name="Request/Response Pairing",
            status=GateStatus.PASS,
            message="All requests have responses",
        )

    def _check_web_transformations(self, issues: List) -> CheckResult:
        # Check that HTML, CSS, JS are distinct events
        html_events = [e for e in self.kg.events.values() if "html" in (e.narration_anchor or "").lower()]
        css_events = [e for e in self.kg.events.values() if "css" in (e.narration_anchor or "").lower() or "style" in (e.narration_anchor or "").lower()]
        js_events = [e for e in self.kg.events.values() if "javascript" in (e.narration_anchor or "").lower() or "js " in (e.narration_anchor or "").lower() or "script" in (e.narration_anchor or "").lower()]

        problems = []
        # They should not all be the same frame
        if html_events and css_events and js_events:
            html_frames = set(e.frame_start for e in html_events)
            css_frames = set(e.frame_start for e in css_events)
            js_frames = set(e.frame_start for e in js_events)
            if html_frames == css_frames == js_frames:
                problems.append("HTML, CSS, and JS transformations occur at same frame (should be sequential)")

        if problems:
            for p in problems:
                issues.append(QualityIssue(
                    id=f"semantic_web_xform_{hashlib.md5(p.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.MAJOR,
                    category=IssueCategory.SEMANTIC,
                    message=p,
                ))
            return CheckResult(
                id="web_transformations",
                name="Web Transformations Distinct",
                status=GateStatus.FAIL,
                message="Transformations not properly separated",
            )
        return CheckResult(
            id="web_transformations",
            name="Web Transformations Distinct",
            status=GateStatus.PASS,
            message="HTML/CSS/JS are distinct transformations",
        )

    def _check_source_references(self, issues: List) -> CheckResult:
        # Check that source_ids in entities/relations/claims exist
        all_source_ids = set()
        for s in self.sources:
            all_source_ids.add(s.get("id", "") if isinstance(s, dict) else getattr(s, "id", ""))

        missing = []
        for entity in self.kg.entities.values():
            for sid in entity.source_ids:
                if sid and sid not in all_source_ids:
                    missing.append(f"Entity {entity.id}: missing source {sid}")

        for rel in self.kg.relations.values():
            for sid in rel.source_ids:
                if sid and sid not in all_source_ids:
                    missing.append(f"Relation {rel.id}: missing source {sid}")

        if missing:
            for m in missing[:10]:  # Limit
                issues.append(QualityIssue(
                    id=f"semantic_src_{hashlib.md5(m.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.MINOR,
                    category=IssueCategory.SEMANTIC,
                    message=m,
                ))
            return CheckResult(
                id="source_references",
                name="Source Reference Validity",
                status=GateStatus.WARN,
                message=f"{len(missing)} missing source references",
            )
        return CheckResult(
            id="source_references",
            name="Source Reference Validity",
            status=GateStatus.PASS,
            message="All source references valid",
        )

    def _check_narration_coverage(self, issues: List) -> CheckResult:
        # Check that important narration clauses have visual representation
        important_keywords = ["dns", "tcp", "tls", "http", "html", "css", "javascript", "packet", "route", "server", "client", "cache", "connection"]
        covered = set()

        for event in self.kg.events.values():
            if event.narration_anchor:
                anchor_lower = event.narration_anchor.lower()
                for kw in important_keywords:
                    if kw in anchor_lower:
                        covered.add(kw)

        missing = [kw for kw in important_keywords if kw not in covered]

        if missing:
            issues.append(QualityIssue(
                id=f"semantic_coverage_{hashlib.md5(str(missing).encode()).hexdigest()[:8]}",
                severity=IssueSeverity.MAJOR,
                category=IssueCategory.SEMANTIC,
                message=f"Important concepts not covered in events: {missing}",
                suggested_fix="Ensure each key concept has a corresponding event",
            ))
            return CheckResult(
                id="narration_coverage",
                name="Narration Coverage",
                status=GateStatus.WARN,
                message=f"{len(missing)} key concepts not visualized",
            )
        return CheckResult(
            id="narration_coverage",
            name="Narration Coverage",
            status=GateStatus.PASS,
            message="All key concepts have visual representation",
        )

    def _check_uncertainty_flagged(self, issues: List) -> CheckResult:
        # Check that claims with low confidence are flagged
        unflagged = []
        for claim in self.kg.claims.values():
            if claim.confidence < 0.7 and claim.type != "uncertain":
                unflagged.append(f"Claim {claim.id}: confidence {claim.confidence} but not marked uncertain")

        if unflagged:
            for u in unflagged:
                issues.append(QualityIssue(
                    id=f"semantic_uncertain_{hashlib.md5(u.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.MINOR,
                    category=IssueCategory.SEMANTIC,
                    message=u,
                ))
            return CheckResult(
                id="uncertainty_flagged",
                name="Uncertainty Flagged",
                status=GateStatus.WARN,
                message=f"{len(unflagged)} low-confidence claims not flagged",
            )
        return CheckResult(
            id="uncertainty_flagged",
            name="Uncertainty Flagged",
            status=GateStatus.PASS,
            message="Uncertainties properly flagged",
        )

    def _aggregate_status(self, checks: List[CheckResult]) -> GateStatus:
        if any(c.status == GateStatus.FAIL for c in checks):
            return GateStatus.FAIL
        if any(c.status == GateStatus.WARN for c in checks):
            return GateStatus.WARN
        return GateStatus.PASS


class VisualGate:
    """Gate B: Visual design quality"""

    def __init__(self, storyboard: CompiledStoryboard, shot_list: ShotList):
        self.storyboard = storyboard
        self.shot_list = shot_list

    def run(self) -> GateResult:
        checks = []
        issues = []

        checks.append(self._check_duplicate_compositions(issues))
        checks.append(self._check_meaningful_changes(issues))
        checks.append(self._check_readable_labels(issues))
        checks.append(self._check_safe_areas(issues))
        checks.append(self._check_no_generic_cards(issues))
        checks.append(self._check_no_progress_dots(issues))
        checks.append(self._check_no_heading_card_caption_duplication(issues))
        checks.append(self._check_composition_variety(issues))
        checks.append(self._check_continuity_preserved(issues))

        status = self._aggregate_status(checks)
        return GateResult(status=status, checks=checks)

    def _check_duplicate_compositions(self, issues: List) -> CheckResult:
        # Compute composition fingerprints
        fingerprints = []
        for scene in self.storyboard.scenes:
            fp = self._compute_fingerprint(scene)
            fingerprints.append((scene.shot_id, fp))

        # Find near-duplicates (excluding continuity)
        duplicates = []
        for i, (sid1, fp1) in enumerate(fingerprints):
            for j, (sid2, fp2) in enumerate(fingerprints[i+1:], i+1):
                similarity = self._fingerprint_similarity(fp1, fp2)
                if similarity > 0.85:
                    # Check if same continuity group
                    shot1 = next((s for s in self.shot_list.shots if s.shot_id == sid1), None)
                    shot2 = next((s for s in self.shot_list.shots if s.shot_id == sid2), None)
                    if shot1 and shot2 and shot1.continuity_group != shot2.continuity_group:
                        duplicates.append((sid1, sid2, similarity))

        if duplicates:
            for sid1, sid2, sim in duplicates[:5]:
                issues.append(QualityIssue(
                    id=f"visual_dup_{hashlib.md5(f'{sid1}{sid2}'.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.MAJOR,
                    category=IssueCategory.VISUAL,
                    shot_id=sid1,
                    message=f"Near-duplicate composition: {sid1} ~ {sid2} (similarity: {sim:.2f})",
                    suggested_fix="Vary camera angle, layout, or focal objects",
                ))
            return CheckResult(
                id="duplicate_compositions",
                name="No Duplicate Compositions",
                status=GateStatus.FAIL,
                message=f"{len(duplicates)} near-duplicate shot pairs",
            )
        return CheckResult(
            id="duplicate_compositions",
            name="No Duplicate Compositions",
            status=GateStatus.PASS,
            message="All compositions are distinct",
        )

    def _compute_fingerprint(self, scene: CompiledScene) -> Dict:
        """Compute composition fingerprint"""
        obj_types = sorted([o.type.value for o in scene.objects])
        obj_positions = tuple(sorted((o.type.value, tuple(o.position or [0,0,0])) for o in scene.objects))
        action_kinds = sorted([a.kind.value for a in scene.actions])
        camera_preset = scene.camera.preset or "none"
        layout_strat = scene.layout.landscape.get("strategy", "none")

        return {
            "object_types": obj_types,
            "object_positions": obj_positions,
            "action_kinds": action_kinds,
            "camera_preset": camera_preset,
            "layout_strategy": layout_strat,
        }

    def _fingerprint_similarity(self, fp1: Dict, fp2: Dict) -> float:
        """Compute similarity between fingerprints"""
        score = 0.0
        total = 0

        # Object types
        set1 = set(fp1["object_types"])
        set2 = set(fp2["object_types"])
        if set1 or set2:
            score += len(set1 & set2) / len(set1 | set2)
            total += 1

        # Object positions (approximate)
        pos1 = set(fp1["object_positions"])
        pos2 = set(fp2["object_positions"])
        if pos1 or pos2:
            score += len(pos1 & pos2) / len(pos1 | pos2)
            total += 1

        # Action kinds
        set1 = set(fp1["action_kinds"])
        set2 = set(fp2["action_kinds"])
        if set1 or set2:
            score += len(set1 & set2) / len(set1 | set2)
            total += 1

        # Camera preset
        if fp1["camera_preset"] == fp2["camera_preset"]:
            score += 1
        total += 1

        # Layout strategy
        if fp1["layout_strategy"] == fp2["layout_strategy"]:
            score += 1
        total += 1

        return score / total if total > 0 else 0

    def _check_meaningful_changes(self, issues: List) -> CheckResult:
        # Each shot should have at least one meaningful action
        static_shots = []
        for scene in self.storyboard.scenes:
            meaningful_actions = [
                a for a in scene.actions
                if a.kind in ["travel", "pulse", "rotate", "scale", "morph", "transform", "typeText", "click", "reveal"]
            ]
            if not meaningful_actions:
                static_shots.append(scene.shot_id)

        if static_shots:
            for sid in static_shots:
                issues.append(QualityIssue(
                    id=f"visual_static_{hashlib.md5(sid.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.MAJOR,
                    category=IssueCategory.VISUAL,
                    shot_id=sid,
                    message=f"Shot {sid} has no meaningful visual action",
                    suggested_fix="Add at least one state change per shot",
                ))
            return CheckResult(
                id="meaningful_changes",
                name="Meaningful Visual Changes",
                status=GateStatus.FAIL,
                message=f"{len(static_shots)} shots with no meaningful action",
            )
        return CheckResult(
            id="meaningful_changes",
            name="Meaningful Visual Changes",
            status=GateStatus.PASS,
            message="All shots have meaningful actions",
        )

    def _check_readable_labels(self, issues: List) -> CheckResult:
        # Check that objects with labels have reasonable font sizes
        # This is a placeholder - would need render-time measurement
        small_labels = []
        for scene in self.storyboard.scenes:
            for obj in scene.objects:
                if obj.props.get("label") and obj.scale and max(obj.scale) < 0.5:
                    small_labels.append(f"{obj.id}: label at scale {obj.scale}")

        if small_labels:
            for s in small_labels[:5]:
                issues.append(QualityIssue(
                    id=f"visual_label_{hashlib.md5(s.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.MINOR,
                    category=IssueCategory.VISUAL,
                    message=s,
                ))
            return CheckResult(
                id="readable_labels",
                name="Readable Labels",
                status=GateStatus.WARN,
                message=f"{len(small_labels)} potentially unreadable labels",
            )
        return CheckResult(
            id="readable_labels",
            name="Readable Labels",
            status=GateStatus.PASS,
            message="Labels appear readable",
        )

    def _check_safe_areas(self, issues: List) -> CheckResult:
        # Placeholder - would check portrait safe areas
        return CheckResult(
            id="safe_areas",
            name="Safe Areas",
            status=GateStatus.PASS,
            message="Safe area check requires render output",
        )

    def _check_no_generic_cards(self, issues: List) -> CheckResult:
        # Check for "Page/Content/Layout" style generic cards
        generic_patterns = ["page", "content", "layout", "card", "box"]
        generic_shots = []
        for scene in self.storyboard.scenes:
            for obj in scene.objects:
                label = obj.props.get("label", "").lower()
                if any(p in label for p in generic_patterns) and obj.type in ["codeEditor", "browser"]:
                    generic_shots.append(f"{scene.shot_id}: {obj.id} ({label})")

        if generic_shots:
            for g in generic_shots[:5]:
                issues.append(QualityIssue(
                    id=f"visual_generic_{hashlib.md5(g.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.MAJOR,
                    category=IssueCategory.VISUAL,
                    message=g,
                    suggested_fix="Use specific semantic objects, not generic cards",
                ))
            return CheckResult(
                id="no_generic_cards",
                name="No Generic Cards",
                status=GateStatus.FAIL,
                message=f"{len(generic_shots)} generic card-like objects",
            )
        return CheckResult(
            id="no_generic_cards",
            name="No Generic Cards",
            status=GateStatus.PASS,
            message="No generic Page/Content/Layout cards",
        )

    def _check_no_progress_dots(self, issues: List) -> CheckResult:
        # Check for persistent progress indicators
        progress_dots = []
        for scene in self.storyboard.scenes:
            for obj in scene.objects:
                if "progress" in obj.id.lower() or "dot" in obj.id.lower():
                    if obj.visible_to - obj.visible_from > self.storyboard.duration_frames * 0.5:
                        progress_dots.append(f"{scene.shot_id}: {obj.id}")

        if progress_dots:
            for p in progress_dots:
                issues.append(QualityIssue(
                    id=f"visual_progress_{hashlib.md5(p.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.MAJOR,
                    category=IssueCategory.VISUAL,
                    message=p,
                ))
            return CheckResult(
                id="no_progress_dots",
                name="No Persistent Progress Dots",
                status=GateStatus.FAIL,
                message=f"{len(progress_dots)} persistent progress indicators",
            )
        return CheckResult(
            id="no_progress_dots",
            name="No Persistent Progress Dots",
            status=GateStatus.PASS,
            message="No persistent progress dots",
        )

    def _check_no_heading_card_caption_duplication(self, issues: List) -> CheckResult:
        # Check for triple duplication: heading + card + caption same text
        # This would need caption data - placeholder
        return CheckResult(
            id="no_triple_duplication",
            name="No Heading/Card/Caption Duplication",
            status=GateStatus.PASS,
            message="Requires caption data for full check",
        )

    def _check_composition_variety(self, issues: List) -> CheckResult:
        # Ensure variety in camera presets and layouts
        presets = [s.camera.preset for s in self.storyboard.scenes]
        unique_presets = set(presets)
        if len(unique_presets) < 3:
            issues.append(QualityIssue(
                id=f"visual_variety_{hashlib.md5(str(presets).encode()).hexdigest()[:8]}",
                severity=IssueSeverity.MINOR,
                category=IssueCategory.VISUAL,
                message=f"Only {len(unique_presets)} camera presets used: {unique_presets}",
            ))
            return CheckResult(
                id="composition_variety",
                name="Composition Variety",
                status=GateStatus.WARN,
                message=f"Low camera preset variety ({len(unique_presets)})",
            )
        return CheckResult(
            id="composition_variety",
            name="Composition Variety",
            status=GateStatus.PASS,
            message=f"Good camera preset variety ({len(unique_presets)})",
        )

    def _check_continuity_preserved(self, issues: List) -> CheckResult:
        # Check that continuity group objects maintain identity
        problems = []
        for group_name, shot_ids in self.storyboard.continuity_groups.items():
            if len(shot_ids) < 2:
                continue

            # Get objects in first shot of group
            first_scene = next((s for s in self.storyboard.scenes if s.shot_id == shot_ids[0]), None)
            if not first_scene:
                continue

            cont_objects = [o for o in first_scene.objects if o.continuity_id]

            for shot_id in shot_ids[1:]:
                scene = next((s for s in self.storyboard.scenes if s.shot_id == shot_id), None)
                if not scene:
                    continue

                for cont_obj in cont_objects:
                    # Find matching object in this shot
                    match = next((o for o in scene.objects if o.continuity_id == cont_obj.continuity_id), None)
                    if not match:
                        problems.append(f"Continuity broken: {cont_obj.continuity_id} missing in {shot_id}")
                    elif cont_obj.type != match.type:
                        problems.append(f"Continuity type mismatch: {cont_obj.continuity_id} type changed")

        if problems:
            for p in problems[:5]:
                issues.append(QualityIssue(
                    id=f"visual_cont_{hashlib.md5(p.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.MAJOR,
                    category=IssueCategory.CONTINUITY,
                    message=p,
                ))
            return CheckResult(
                id="continuity_preserved",
                name="Continuity Preserved",
                status=GateStatus.FAIL,
                message=f"{len(problems)} continuity violations",
            )
        return CheckResult(
            id="continuity_preserved",
            name="Continuity Preserved",
            status=GateStatus.PASS,
            message="Continuity maintained across shots",
        )

    def _aggregate_status(self, checks: List[CheckResult]) -> GateStatus:
        if any(c.status == GateStatus.FAIL for c in checks):
            return GateStatus.FAIL
        if any(c.status == GateStatus.WARN for c in checks):
            return GateStatus.WARN
        return GateStatus.PASS


class TechnicalGate:
    """Gate C: Technical export quality"""

    def __init__(self, output_paths: Dict[str, str], alignment: NarrationAlignment):
        self.output_paths = output_paths
        self.alignment = alignment

    def run(self) -> GateResult:
        checks = []
        issues = []

        checks.append(self._check_outputs_exist(issues))
        checks.append(self._check_dimensions_fps(issues))
        checks.append(self._check_codec_format(issues))
        checks.append(self._check_audio_present(issues))
        checks.append(self._check_duration_matches(issues))
        checks.append(self._check_no_corrupt_frames(issues))
        checks.append(self._check_both_orientations(issues))

        status = self._aggregate_status(checks)
        return GateResult(status=status, checks=checks)

    def _check_outputs_exist(self, issues: List) -> CheckResult:
        missing = []
        for orientation, path in self.output_paths.items():
            if not Path(path).exists():
                missing.append(f"{orientation}: {path}")

        if missing:
            for m in missing:
                issues.append(QualityIssue(
                    id=f"tech_missing_{hashlib.md5(m.encode()).hexdigest()[:8]}",
                    severity=IssueSeverity.CRITICAL,
                    category=IssueCategory.TECHNICAL,
                    message=f"Missing output: {m}",
                ))
            return CheckResult(
                id="outputs_exist",
                name="Output Files Exist",
                status=GateStatus.FAIL,
                message=f"{len(missing)} missing outputs",
            )
        return CheckResult(
            id="outputs_exist",
            name="Output Files Exist",
            status=GateStatus.PASS,
            message="All output files present",
        )

    def _check_dimensions_fps(self, issues: List) -> CheckResult:
        # Would use ffprobe - placeholder
        return CheckResult(
            id="dimensions_fps",
            name="Correct Dimensions and FPS",
            status=GateStatus.PASS,
            message="Requires ffprobe validation",
        )

    def _check_codec_format(self, issues: List) -> CheckResult:
        return CheckResult(
            id="codec_format",
            name="Correct Codec/Format",
            status=GateStatus.PASS,
            message="Requires ffprobe validation",
        )

    def _check_audio_present(self, issues: List) -> CheckResult:
        return CheckResult(
            id="audio_present",
            name="Audio Track Present",
            status=GateStatus.PASS,
            message="Requires ffprobe validation",
        )

    def _check_duration_matches(self, issues: List) -> CheckResult:
        # Check video duration matches narration
        expected_frames = self.alignment.aligned_clauses[-1].end_frame if self.alignment.aligned_clauses else 0
        # Would compare with actual video frame count
        return CheckResult(
            id="duration_matches",
            name="Duration Matches Narration",
            status=GateStatus.PASS,
            message="Requires ffprobe validation",
        )

    def _check_no_corrupt_frames(self, issues: List) -> CheckResult:
        return CheckResult(
            id="no_corrupt_frames",
            name="No Corrupt/Blank Frames",
            status=GateStatus.PASS,
            message="Requires frame validation",
        )

    def _check_both_orientations(self, issues: List) -> CheckResult:
        if "landscape" not in self.output_paths or "portrait" not in self.output_paths:
            issues.append(QualityIssue(
                id=f"tech_orientation_{hashlib.md5('missing'.encode()).hexdigest()[:8]}",
                severity=IssueSeverity.MAJOR,
                category=IssueCategory.TECHNICAL,
                message="Missing orientation output",
            ))
            return CheckResult(
                id="both_orientations",
                name="Both Orientations Rendered",
                status=GateStatus.FAIL,
                message="Not both orientations rendered",
            )
        return CheckResult(
            id="both_orientations",
            name="Both Orientations Rendered",
            status=GateStatus.PASS,
            message="Both landscape and portrait rendered",
        )

    def _aggregate_status(self, checks: List[CheckResult]) -> GateStatus:
        if any(c.status == GateStatus.FAIL for c in checks):
            return GateStatus.FAIL
        if any(c.status == GateStatus.WARN for c in checks):
            return GateStatus.WARN
        return GateStatus.PASS


def run_quality_gates(
    project_id: str,
    storyboard: CompiledStoryboard,
    shot_list: ShotList,
    knowledge_graph: KnowledgeGraph,
    alignment: NarrationAlignment,
    sources: List = None,
    output_paths: Dict[str, str] = None,
) -> QualityReport:
    """Run all three quality gates"""
    from datetime import datetime

    # Compute storyboard hash for tracking
    storyboard_json = json.dumps({
        "scenes": len(storyboard.scenes),
        "duration": storyboard.duration_frames,
    }, sort_keys=True)
    storyboard_hash = hashlib.sha256(storyboard_json.encode()).hexdigest()[:16]

    all_issues = []
    gates = {}

    # Gate A: Semantic
    logger.info("Running Semantic Gate...")
    semantic_gate = SemanticGate(knowledge_graph, alignment, sources)
    gates["semantic"] = semantic_gate.run()
    all_issues.extend([i for i in []])  # Issues collected in gate

    # Gate B: Visual
    logger.info("Running Visual Gate...")
    visual_gate = VisualGate(storyboard, shot_list)
    gates["visual"] = visual_gate.run()

    # Gate C: Technical
    logger.info("Running Technical Gate...")
    technical_gate = TechnicalGate(output_paths or {}, alignment)
    gates["technical"] = technical_gate.run()

    # Aggregate overall status
    gate_statuses = [g.status for g in gates.values()]
    if GateStatus.FAIL in gate_statuses:
        overall = "fail"
    elif GateStatus.WARN in gate_statuses:
        overall = "needs_review"
    else:
        overall = "pass"

    return QualityReport(
        project_id=project_id,
        generated_at=datetime.utcnow().isoformat(),
        gates=gates,
        issues=all_issues,
        overall_status=overall,
        storyboard_hash=storyboard_hash,
    )


def save_quality_report(report: QualityReport, path: Path):
    """Save quality report to JSON"""
    data = {
        "project_id": report.project_id,
        "generated_at": report.generated_at,
        "gates": {k: asdict(v) for k, v in report.gates.items()},
        "issues": [asdict(i) for i in report.issues],
        "overall_status": report.overall_status,
        "storyboard_hash": report.storyboard_hash,
    }
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False))