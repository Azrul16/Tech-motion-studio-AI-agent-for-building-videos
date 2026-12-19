"""Knowledge graph module for TechMotion Studio V2"""
import json
import logging
import re
from dataclasses import dataclass, asdict, field
from typing import List, Dict, Optional, Set, Any
from pathlib import Path
from collections import defaultdict
from enum import Enum

from ..research.providers import ResearchSource, EvidenceRecord
from ..config import settings

logger = logging.getLogger(__name__)


class EntityType(str, Enum):
    DEVICE = "device"
    SERVER = "server"
    ROUTER = "router"
    DOMAIN = "domain"
    IP_ADDRESS = "ip_address"
    PROTOCOL = "protocol"
    SOFTWARE = "software"
    FUNCTION = "function"
    VARIABLE = "variable"
    CLASS = "class"
    FILE = "file"
    PROCESS = "process"
    CONTAINER = "container"
    NETWORK = "network"
    CABLE = "cable"
    DATA_CENTER = "data_center"
    ORGANIZATION = "organization"
    PERSON = "person"
    CONCEPT = "concept"
    METRIC = "metric"
    CUSTOM = "custom"


class RelationType(str, Enum):
    SENDS_TO = "sends_to"
    RECEIVES_FROM = "receives_from"
    CONTAINS = "contains"
    RESOLVES_TO = "resolves_to"
    TRANSFORMS_TO = "transforms_to"
    DEPENDS_ON = "depends_on"
    MAPS_TO = "maps_to"
    HOSTS = "hosts"
    RUNS_ON = "runs_on"
    CONNECTS_TO = "connects_to"
    ENCAPSULATES = "encapsulates"
    REFERENCES = "references"
    INHERITS = "inherits"
    IMPLEMENTS = "implements"
    CUSTOM = "custom"


class ClaimType(str, Enum):
    FACTUAL = "factual"
    ILLUSTRATIVE = "illustrative"
    UNCERTAIN = "uncertain"
    SIMPLIFIED = "simplified"


@dataclass
class Entity:
    id: str
    type: EntityType
    label: str
    properties: Dict[str, Any] = field(default_factory=dict)
    source_ids: List[str] = field(default_factory=list)
    confidence: float = 1.0
    aliases: List[str] = field(default_factory=list)

    def __post_init__(self):
        self.type = EntityType(self.type)


@dataclass
class Relation:
    id: str
    type: RelationType
    from_entity: str
    to_entity: str
    properties: Dict[str, Any] = field(default_factory=dict)
    source_ids: List[str] = field(default_factory=list)
    confidence: float = 1.0

    def __post_init__(self):
        self.type = RelationType(self.type)


@dataclass
class Event:
    id: str
    type: str
    actor: str
    input_entities: List[str] = field(default_factory=list)
    output_entities: List[str] = field(default_factory=list)
    prerequisite: List[str] = field(default_factory=list)
    condition: Optional[str] = None
    state_change: Dict[str, Any] = field(default_factory=dict)
    timestamp: Optional[float] = None
    frame_start: Optional[int] = None
    frame_end: Optional[int] = None
    source_ids: List[str] = field(default_factory=list)
    narration_anchor: Optional[str] = None


@dataclass
class Claim:
    id: str
    statement: str
    type: ClaimType
    evidence: List[str] = field(default_factory=list)
    confidence: float = 1.0
    related_entities: List[str] = field(default_factory=list)


@dataclass
class KnowledgeGraph:
    entities: Dict[str, Entity] = field(default_factory=dict)
    relations: Dict[str, Relation] = field(default_factory=dict)
    events: Dict[str, Event] = field(default_factory=dict)
    claims: Dict[str, Claim] = field(default_factory=dict)

    def add_entity(self, entity: Entity) -> Entity:
        if entity.id in self.entities:
            # Merge
            existing = self.entities[entity.id]
            existing.properties.update(entity.properties)
            existing.source_ids = list(set(existing.source_ids + entity.source_ids))
            existing.confidence = max(existing.confidence, entity.confidence)
            existing.aliases = list(set(existing.aliases + entity.aliases))
            return existing
        self.entities[entity.id] = entity
        return entity

    def add_relation(self, relation: Relation) -> Relation:
        if relation.id in self.relations:
            existing = self.relations[relation.id]
            existing.properties.update(relation.properties)
            existing.source_ids = list(set(existing.source_ids + relation.source_ids))
            existing.confidence = max(existing.confidence, relation.confidence)
            return existing
        self.relations[relation.id] = relation
        return relation

    def add_event(self, event: Event) -> Event:
        if event.id in self.events:
            existing = self.events[event.id]
            existing.input_entities = list(set(existing.input_entities + event.input_entities))
            existing.output_entities = list(set(existing.output_entities + event.output_entities))
            existing.prerequisite = list(set(existing.prerequisite + event.prerequisite))
            existing.state_change.update(event.state_change)
            existing.source_ids = list(set(existing.source_ids + event.source_ids))
            return existing
        self.events[event.id] = event
        return event

    def add_claim(self, claim: Claim) -> Claim:
        if claim.id in self.claims:
            existing = self.claims[claim.id]
            existing.evidence = list(set(existing.evidence + claim.evidence))
            existing.confidence = max(existing.confidence, claim.confidence)
            existing.related_entities = list(set(existing.related_entities + claim.related_entities))
            return existing
        self.claims[claim.id] = claim
        return claim

    def get_related(self, entity_id: str, relation_types: List[RelationType] = None) -> List[Relation]:
        """Get relations for an entity"""
        results = []
        for rel in self.relations.values():
            if rel.from_entity == entity_id or rel.to_entity == entity_id:
                if relation_types is None or rel.type in relation_types:
                    results.append(rel)
        return results

    def to_dict(self) -> Dict:
        return {
            "entities": {k: asdict(v) for k, v in self.entities.items()},
            "relations": {k: asdict(v) for k, v in self.relations.items()},
            "events": {k: asdict(v) for k, v in self.events.items()},
            "claims": {k: asdict(v) for k, v in self.claims.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "KnowledgeGraph":
        kg = cls()
        kg.entities = {k: Entity(**v) for k, v in data.get("entities", {}).items()}
        kg.relations = {k: Relation(**v) for k, v in data.get("relations", {}).items()}
        kg.events = {k: Event(**v) for k, v in data.get("events", {}).items()}
        kg.claims = {k: Claim(**v) for k, v in data.get("claims", {}).items()}
        return kg


class KnowledgeGraphBuilder:
    """Builds knowledge graph from script, ASR, and research"""

    # Technical term patterns
    TECH_PATTERNS = {
        EntityType.DEVICE: [r'\b(?:browser|client|laptop|computer|device)\b'],
        EntityType.SERVER: [r'\b(?:server|resolver)\b'],
        EntityType.ROUTER: [r'\brouter\b'],
        EntityType.DOMAIN: [
            r'\b([a-z0-9-]+\.(?:com|org|net|io|dev|app|ai|co|uk))\b',
            r'\b([a-z0-9-]+\.example\.(?:com|org))\b',
        ],
        EntityType.IP_ADDRESS: [
            r'\b(?:\d{1,3}\.){3}\d{1,3}\b',
            r'\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b',
        ],
        EntityType.PROTOCOL: [
            r'\b(?:HTTP|HTTPS|TCP|UDP|IP|DNS|TLS|SSL|SSH|FTP|SMTP|IMAP|POP3|QUIC|HTTP/2|HTTP/3|WebSocket|gRPC|REST|GraphQL)\b',
        ],
        EntityType.SOFTWARE: [
            r'\b(?:Linux|Windows|Docker|Kubernetes|Git|GitHub|GitLab|Nginx|Apache|PostgreSQL|MySQL|Redis|MongoDB|Elasticsearch|Kafka|RabbitMQ|Prometheus|Grafana)\b',
        ],
        EntityType.CONCEPT: [
            r'\b(?:cache|load balancer|reverse proxy|microservice|container|virtual machine|serverless|CI/CD|pipeline|artifact|registry|cluster|node|pod|service|ingress|egress)\b',
        ],
    }

    # Relation patterns (subject, relation, object)
    RELATION_PATTERNS = [
        (r'(\w+)\s+sends?\s+(?:a\s+)?(?:DNS\s+)?(?:query|request)\s+to\s+(?:the\s+)?(\w+)', RelationType.SENDS_TO),
        (r'(\w+)\s+sends?\s+(?:a\s+)?response\s+back\s+to\s+(?:the\s+)?(\w+)', RelationType.RECEIVES_FROM),
        (r'(\w+)\s+(?:sends?|transmits?)\s+(?:to\s+)?(\w+)', RelationType.SENDS_TO),
        (r'(\w+)\s+(?:receives?|gets?)\s+(?:from\s+)?(\w+)', RelationType.RECEIVES_FROM),
        (r'(\w+)\s+(?:contains?|includes?|has)\s+(\w+)', RelationType.CONTAINS),
        (r'(\w+)\s+(?:resolves?|maps?)\s+(?:to\s+)?(\w+)', RelationType.RESOLVES_TO),
        (r'(\w+)\s+(?:transforms?|converts?)\s+(?:to\s+)?(\w+)', RelationType.TRANSFORMS_TO),
        (r'(\w+)\s+(?:depends?\s+on|requires?)\s+(\w+)', RelationType.DEPENDS_ON),
        (r'(\w+)\s+(?:hosts?|runs?\s+on)\s+(\w+)', RelationType.HOSTS),
        (r'(\w+)\s+(?:connects?\s+to)\s+(?:the\s+)?(\w+)', RelationType.CONNECTS_TO),
    ]

    def __init__(self):
        self.graph = KnowledgeGraph()
        self.entity_counter = 0
        self.relation_counter = 0
        self.event_counter = 0
        self.claim_counter = 0

    def _new_entity_id(self, prefix: str = "ent") -> str:
        self.entity_counter += 1
        return f"{prefix}_{self.entity_counter}"

    def _new_relation_id(self) -> str:
        self.relation_counter += 1
        return f"rel_{self.relation_counter}"

    def _new_event_id(self) -> str:
        self.event_counter += 1
        return f"evt_{self.event_counter}"

    def _new_claim_id(self) -> str:
        self.claim_counter += 1
        return f"clm_{self.claim_counter}"

    def extract_entities_from_text(self, text: str, source_id: str = "") -> List[Entity]:
        """Extract entities from text using patterns"""
        entities = []

        for entity_type, patterns in self.TECH_PATTERNS.items():
            for pattern in patterns:
                matches = re.finditer(pattern, text, re.IGNORECASE)
                for match in matches:
                    label = match.group(1) if match.groups() else match.group(0)
                    entity_id = self._make_entity_id(entity_type, label)

                    entity = Entity(
                        id=entity_id,
                        type=entity_type,
                        label=label,
                        source_ids=[source_id] if source_id else [],
                        confidence=0.8,
                    )
                    entities.append(entity)

        return entities

    def _make_entity_id(self, entity_type: EntityType, label: str) -> str:
        """Create deterministic entity ID"""
        import hashlib
        key = f"{entity_type.value}:{label.lower()}"
        return f"{entity_type.value}_{hashlib.md5(key.encode()).hexdigest()[:8]}"

    def extract_relations_from_text(self, text: str, entities: List[Entity], source_id: str = "") -> List[Relation]:
        """Extract relations from text"""
        relations = []
        entity_by_label = {e.label.lower(): e.id for e in entities}

        for pattern, rel_type in self.RELATION_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                if len(match.groups()) >= 2:
                    subj_label = match.group(1).lower()
                    obj_label = match.group(2).lower()

                    subj_id = entity_by_label.get(subj_label)
                    obj_id = entity_by_label.get(obj_label)

                    if subj_id and obj_id:
                        relation = Relation(
                            id=self._new_relation_id(),
                            type=rel_type,
                            from_entity=subj_id,
                            to_entity=obj_id,
                            source_ids=[source_id] if source_id else [],
                            confidence=0.7,
                        )
                        relations.append(relation)

        return relations

    def build_from_script(self, script: str, asr_segments: List = None) -> KnowledgeGraph:
        """Build initial graph from script"""
        # Extract entities
        entities = self.extract_entities_from_text(script, "script")
        for entity in entities:
            self.graph.add_entity(entity)

        # Extract relations
        relations = self.extract_relations_from_text(script, entities, "script")
        for relation in relations:
            self.graph.add_relation(relation)

        # Only infer domain-to-IP direction when the narration explicitly describes DNS resolution.
        if re.search(r'\b(?:DNS|resolver)\b', script, re.IGNORECASE) and re.search(r'\b(?:returns?|resolves?)\b', script, re.IGNORECASE):
            domains = [e for e in entities if e.type == EntityType.DOMAIN]
            addresses = [e for e in entities if e.type == EntityType.IP_ADDRESS]
            if len({e.id for e in domains}) == 1 and len({e.id for e in addresses}) == 1:
                self.graph.add_relation(Relation(self._new_relation_id(), RelationType.RESOLVES_TO,
                                                 domains[0].id, addresses[0].id,
                                                 source_ids=['script'], confidence=.65))

        # Create events from sentences
        sentences = re.split(r'(?<=[.!?।])\s+', script)
        for i, sentence in enumerate(sentences):
            if not sentence.strip():
                continue

            # Find entities mentioned in this sentence
            sent_entities = [e for e in entities if e.label.lower() in sentence.lower()]

            if sent_entities:
                event = Event(
                    id=self._new_event_id(),
                    type="narration",
                    actor=sent_entities[0].id if sent_entities else "narrator",
                    input_entities=[e.id for e in sent_entities[:2]],
                    output_entities=[e.id for e in sent_entities[2:4]],
                    narration_anchor=sentence[:100],
                    source_ids=["script"],
                )
                self.graph.add_event(event)

        return self.graph

    def enrich_from_research(self, sources: List[ResearchSource], evidence: List[EvidenceRecord]) -> KnowledgeGraph:
        """Enrich graph with research sources"""
        for source in sources:
            # Extract entities from source excerpt
            entities = self.extract_entities_from_text(source.excerpt, source.id)
            for entity in entities:
                # Lower confidence for research-derived entities
                entity.confidence = min(entity.confidence, source.relevance_score)
                self.graph.add_entity(entity)

            # Extract relations
            relations = self.extract_relations_from_text(source.excerpt, entities, source.id)
            for relation in relations:
                relation.confidence = min(relation.confidence, source.relevance_score)
                self.graph.add_relation(relation)

        # Add claims from evidence
        for ev in evidence:
            claim = Claim(
                id=self._new_claim_id(),
                statement=ev.excerpt[:200],
                type=ClaimType.FACTUAL,
                evidence=[ev.excerpt],
                confidence=0.8,
                related_entities=ev.source_ids,
            )
            self.graph.add_claim(claim)

        return self.graph

    def apply_domain_rules(self) -> KnowledgeGraph:
        """Apply domain-specific validation rules"""
        rules_checked = []

        # Rule: IP address is not a router/node
        for entity_id, entity in self.graph.entities.items():
            if entity.type == EntityType.IP_ADDRESS:
                # Check if it's used as a router in relations
                for rel in self.graph.get_related(entity_id):
                    if rel.type in [RelationType.SENDS_TO, RelationType.RECEIVES_FROM, RelationType.CONNECTS_TO]:
                        # Flag this - IP should be property, not node
                        entity.properties["validation_warning"] = "IP address used as network node"
                        rules_checked.append(f"IP-as-node: {entity.label}")

        # Rule: DNS answer returns to requester
        for rel in self.graph.relations.values():
            if rel.type == RelationType.RESOLVES_TO:
                from_ent = self.graph.entities.get(rel.from_entity)
                to_ent = self.graph.entities.get(rel.to_entity)
                if from_ent and to_ent:
                    if from_ent.type == EntityType.DOMAIN and to_ent.type == EntityType.IP_ADDRESS:
                        # This is correct: domain resolves to IP
                        pass
                    elif from_ent.type == EntityType.SERVER and to_ent.type == EntityType.DOMAIN:
                        # Server resolving domain - might be reverse DNS
                        pass

        # Rule: Request and response have opposite directions
        request_rels = [r for r in self.graph.relations.values() if r.type == RelationType.SENDS_TO]
        for req in request_rels:
            # Look for corresponding response
            response = None
            for rel in self.graph.relations.values():
                if rel.type == RelationType.RECEIVES_FROM:
                    if rel.from_entity == req.to_entity and rel.to_entity == req.from_entity:
                        response = rel
                        break
            if not response:
                # Could add implicit response
                pass

        return self.graph

    def save(self, path: Path):
        """Save graph to file"""
        path.write_text(json.dumps(self.graph.to_dict(), indent=2, ensure_ascii=False))

    @classmethod
    def load(cls, path: Path) -> "KnowledgeGraphBuilder":
        """Load graph from file"""
        builder = cls()
        data = json.loads(path.read_text())
        builder.graph = KnowledgeGraph.from_dict(data)
        return builder


def build_knowledge_graph(
    script: str,
    asr_segments: List = None,
    sources: List[ResearchSource] = None,
    evidence: List[EvidenceRecord] = None,
) -> KnowledgeGraph:
    """Convenience function to build complete knowledge graph"""
    builder = KnowledgeGraphBuilder()
    builder.build_from_script(script, asr_segments)

    if sources:
        builder.enrich_from_research(sources, evidence or [])

    builder.apply_domain_rules()
    return builder.graph
