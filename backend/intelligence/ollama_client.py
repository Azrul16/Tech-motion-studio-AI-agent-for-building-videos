"""Ollama LLM client with structured JSON output for TechMotion Studio V2 - Optimized for 4GB VRAM."""
import json
import logging
import time
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional, Any, Type, TypeVar
from pathlib import Path
from enum import Enum

import httpx
from pydantic import BaseModel, ValidationError

from ..config import settings

logger = logging.getLogger(__name__)

T = TypeVar('T', bound=BaseModel)


class ModelRole(str, Enum):
    ANALYST = "analyst"
    EVIDENCE_REVIEWER = "evidence_reviewer"
    DIRECTOR = "director"
    GRAPH_PLANNER = "graph_planner"
    CRITIC = "critic"


@dataclass
class LLMResponse:
    content: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: float
    raw_response: Dict


class OllamaClient:
    """Client for Ollama local LLM inference - Optimized for RTX 3050 4GB VRAM"""

    def __init__(
        self,
        host: str = None,
        port: int = None,
        model: str = None,
        temperature: float = None,
        seed: int = 42,
        num_ctx: int = None,
        num_predict: int = None,
    ):
        self.host = host or settings.OLLAMA_HOST
        self.port = port or settings.OLLAMA_PORT
        self.model = model or settings.OLLAMA_MODEL
        # No fallback model - only use 7B model
        self.temperature = temperature if temperature is not None else settings.OLLAMA_TEMPERATURE
        self.seed = seed
        # Use optimized context size for 4GB VRAM
        self.num_ctx = num_ctx or settings.OLLAMA_NUM_CTX
        self.num_predict = num_predict or 2048
        self.base_url = f"http://{self.host}:{self.port}"
        self._client: Optional[httpx.AsyncClient] = None

        # GPU offloading config for 4GB VRAM
        self.num_gpu = settings.OLLAMA_NUM_GPU
        self.num_thread = settings.OLLAMA_NUM_THREAD
        self.num_batch = settings.OLLAMA_NUM_BATCH
        self.flash_attention = settings.OLLAMA_FLASH_ATTENTION
        self.keep_alive = settings.OLLAMA_KEEP_ALIVE

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=120.0)
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    async def check_health(self) -> bool:
        """Check if Ollama is running"""
        try:
            client = await self._get_client()
            resp = await client.get(f"{self.base_url}/api/tags", timeout=5)
            return resp.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> List[Dict]:
        """List available models"""
        client = await self._get_client()
        resp = await client.get(f"{self.base_url}/api/tags")
        resp.raise_for_status()
        return resp.json().get("models", [])

    async def pull_model(self, model_name: str, stream: bool = False) -> bool:
        """Pull a model"""
        client = await self._get_client()
        resp = await client.post(
            f"{self.base_url}/api/pull",
            json={"name": model_name, "stream": stream},
            timeout=600,
        )
        return resp.status_code == 200

    async def generate(
        self,
        prompt: str,
        system: str = None,
        format: str = None,  # "json" for structured output
        options: Dict = None,
        model: str = None,
    ) -> LLMResponse:
        """Generate completion - Optimized for 4GB VRAM"""
        client = await self._get_client()

        payload = {
            "model": model or self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": self.temperature,
                "seed": self.seed,
                "num_ctx": self.num_ctx,
                "num_predict": self.num_predict,
                "num_gpu": self.num_gpu,
                "num_thread": self.num_thread,
                "num_batch": self.num_batch,
                "flash_attention": self.flash_attention,
                "keep_alive": self.keep_alive,
                **(options or {}),
            },
        }

        if system:
            payload["system"] = system
        if format:
            payload["format"] = format

        start = time.time()
        resp = await client.post(f"{self.base_url}/api/generate", json=payload, timeout=180)
        latency = (time.time() - start) * 1000

        resp.raise_for_status()
        data = resp.json()

        return LLMResponse(
            content=data.get("response", ""),
            model=data.get("model", self.model),
            prompt_tokens=data.get("prompt_eval_count", 0),
            completion_tokens=data.get("eval_count", 0),
            total_tokens=data.get("prompt_eval_count", 0) + data.get("eval_count", 0),
            latency_ms=latency,
            raw_response=data,
        )

    async def chat(
        self,
        messages: List[Dict[str, str]],
        format: str = None,
        options: Dict = None,
        model: str = None,
    ) -> LLMResponse:
        """Chat completion - Optimized for 4GB VRAM"""
        client = await self._get_client()

        payload = {
            "model": model or self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": self.temperature,
                "seed": self.seed,
                "num_ctx": self.num_ctx,
                "num_predict": self.num_predict,
                "num_gpu": self.num_gpu,
                "num_thread": self.num_thread,
                "num_batch": self.num_batch,
                "flash_attention": self.flash_attention,
                "keep_alive": self.keep_alive,
                **(options or {}),
            },
        }

        if format:
            payload["format"] = format

        start = time.time()
        resp = await client.post(f"{self.base_url}/api/chat", json=payload, timeout=180)
        latency = (time.time() - start) * 1000

        resp.raise_for_status()
        data = resp.json()

        return LLMResponse(
            content=data.get("message", {}).get("content", ""),
            model=data.get("model", self.model),
            prompt_tokens=data.get("prompt_eval_count", 0),
            completion_tokens=data.get("eval_count", 0),
            total_tokens=data.get("prompt_eval_count", 0) + data.get("eval_count", 0),
            latency_ms=latency,
            raw_response=data,
        )

    async def structured_output(
        self,
        prompt: str,
        schema: Type[T],
        system: str = None,
        max_retries: int = 2,
        model: str = None,
    ) -> T:
        """Generate structured JSON output validated against Pydantic model"""
        # Add schema instruction to prompt
        schema_json = schema.model_json_schema()
        schema_instruction = f"\n\nYou must respond with valid JSON matching this schema:\n{json.dumps(schema_json, indent=2)}"

        full_prompt = prompt + schema_instruction

        for attempt in range(max_retries + 1):
            try:
                response = await self.generate(
                    prompt=full_prompt,
                    system=system,
                    format="json",
                    model=model,
                )

                # Parse and validate
                parsed = json.loads(response.content)
                validated = schema(**parsed)
                return validated

            except (json.JSONDecodeError, ValidationError) as e:
                logger.warning(f"Structured output attempt {attempt + 1} failed: {e}")
                if attempt == max_retries:
                    raise

        raise RuntimeError("Max retries exceeded for structured output")

    async def structured_chat(
        self,
        messages: List[Dict[str, str]],
        schema: Type[T],
        max_retries: int = 2,
        model: str = None,
    ) -> T:
        """Chat with structured output"""
        schema_json = schema.model_json_schema()
        schema_msg = {
            "role": "system",
            "content": f"You must respond with valid JSON matching this schema:\n{json.dumps(schema_json, indent=2)}",
        }

        full_messages = [schema_msg] + messages

        for attempt in range(max_retries + 1):
            try:
                response = await self.chat(
                    messages=full_messages,
                    format="json",
                    model=model,
                )

                parsed = json.loads(response.content)
                validated = schema(**parsed)
                return validated

            except (json.JSONDecodeError, ValidationError) as e:
                logger.warning(f"Structured chat attempt {attempt + 1} failed: {e}")
                if attempt == max_retries:
                    raise

        raise RuntimeError("Max retries exceeded for structured chat")


# Pydantic schemas for each role

class AnalystOutput(BaseModel):
    """Analyst: topic, entities, semantic events, claim types"""
    topic: str
    domain: str  # e.g., "web", "docker", "neural_network"
    entities: List[Dict[str, Any]]
    semantic_events: List[Dict[str, Any]]
    claims: List[Dict[str, Any]]
    terminology: List[str]
    narrative_beats: List[str]


class EvidenceReviewerOutput(BaseModel):
    """Evidence reviewer: roles, direction, order, conditions, uncertainties"""
    entity_roles: Dict[str, str]  # entity_id -> role
    relation_directions: List[Dict[str, Any]]
    event_ordering: List[str]  # event IDs in order
    conditions: List[Dict[str, Any]]
    uncertainties: List[Dict[str, Any]]
    contradictions: List[Dict[str, Any]]


class DirectorOutput(BaseModel):
    """Director: narrative beat, shot type, key objects, visual intent"""
    shots: List[Dict[str, Any]]
    continuity_groups: Dict[str, List[str]]
    visual_style: Dict[str, Any]
    pacing_notes: List[str]


class GraphPlannerOutput(BaseModel):
    """Graph planner: scene graph with objects, actions, layouts"""
    scenes: List[Dict[str, Any]]
    global_objects: List[Dict[str, Any]]
    continuity_map: Dict[str, str]


class CriticOutput(BaseModel):
    """Critic: review findings and suggested fixes"""
    issues: List[Dict[str, Any]]
    suggestions: List[Dict[str, Any]]
    overall_assessment: str
    pass_fail: bool


ROLE_SCHEMAS = {
    ModelRole.ANALYST: AnalystOutput,
    ModelRole.EVIDENCE_REVIEWER: EvidenceReviewerOutput,
    ModelRole.DIRECTOR: DirectorOutput,
    ModelRole.GRAPH_PLANNER: GraphPlannerOutput,
    ModelRole.CRITIC: CriticOutput,
}

ROLE_SYSTEMS = {
    ModelRole.ANALYST: """You are a technical analyst. Extract key entities, semantic events, and claims from the narration.
Focus on software/technology concepts: networking, programming, infrastructure, algorithms, data structures.
Output structured JSON only.""",

    ModelRole.EVIDENCE_REVIEWER: """You are a technical evidence reviewer. Validate entity roles, relation directions, event ordering.
Check for: IP address as property not node, DNS answer returns to requester, request/response directions,
TCP/TLS/HTTP ordering, HTML/CSS/JS as distinct transformations.
Flag uncertainties and contradictions with research evidence.
Output structured JSON only.""",

    ModelRole.DIRECTOR: """You are a cinematic director for technology documentaries. Plan shots that SHOW the action, not label it.
Shot types: establishing, hero_closeup, macro_exploded, process_action, comparison, interface_sim, timeline_sequence, evidence_insert, transition_finale.
Principles: continuity, match cuts, zoom-through, meaningful holds, no generic cards.
Output structured JSON only.""",

    ModelRole.GRAPH_PLANNER: """You are a scene graph compiler. Convert director's shot plan into renderer-ready scene graphs.
Objects: laptop, browser, serverRack, router, packet, cable, globe, codeEditor, dataChart, timeline, neuralNetwork.
Actions: typeText, travel, pulse, rotate, scale, fade, morph, highlight, reveal, click, transform, cameraMove.
Layouts: landscape (sideBySide, flowLeftToRight) and portrait (verticalStack, flowTopToBottom).
Output structured JSON only.""",

    ModelRole.CRITIC: """You are a quality critic. Review the scene graph against evidence and narration.
Check: semantic correctness, visual design (no duplicate compositions, meaningful changes), technical export.
Report issues with severity (critical/major/minor) and suggested fixes.
Output structured JSON only.""",
}


class IntelligencePipeline:
    """Orchestrates the multi-role LLM pipeline"""

    def __init__(self, client: OllamaClient = None):
        self.client = client or OllamaClient()

    async def run_analyst(
        self,
        script: str,
        asr_segments: List = None,
        research_sources: List = None,
    ) -> AnalystOutput:
        """Role 1: Analyst"""
        prompt = f"""Analyze this narration script for a technology documentary.

Script:
{script}

ASR Segments (if available): {len(asr_segments) if asr_segments else 0}
Research Sources: {len(research_sources) if research_sources else 0}

Extract:
1. Main topic and technology domain
2. Key entities (devices, servers, protocols, software, concepts)
3. Semantic events (actions, transformations, data flows)
4. Claims made (factual, illustrative, uncertain)
5. Technical terminology used
6. Narrative beats (major story points)

Be specific and technical. Use standard terminology."""

        return await self.client.structured_output(
            prompt=prompt,
            schema=AnalystOutput,
            system=ROLE_SYSTEMS[ModelRole.ANALYST],
        )

    async def run_evidence_reviewer(
        self,
        analyst_output: AnalystOutput,
        knowledge_graph: Dict,
        research_evidence: List = None,
    ) -> EvidenceReviewerOutput:
        """Role 2: Evidence Reviewer"""
        prompt = f"""Review the analyst's output against technical knowledge and research evidence.

Analyst Output:
{analyst_output.model_dump_json(indent=2)}

Knowledge Graph Entities: {list(knowledge_graph.get('entities', {}).keys())}
Knowledge Graph Relations: {list(knowledge_graph.get('relations', {}).keys())}

Research Evidence Count: {len(research_evidence) if research_evidence else 0}

Validate and correct:
1. Entity roles (client, server, resolver, router, etc.)
2. Relation directions (who sends to whom, what resolves to what)
3. Event ordering (what happens before what)
4. Conditions and prerequisites
5. Uncertainties and contradictions

Apply domain rules:
- IP address is a property, not a network node
- DNS answer returns to requesting client/resolver
- Request and response have opposite directions
- TCP connection -> TLS handshake -> HTTP request -> HTTP response
- HTML structure -> CSS styling -> JS interaction are distinct"""

        return await self.client.structured_output(
            prompt=prompt,
            schema=EvidenceReviewerOutput,
            system=ROLE_SYSTEMS[ModelRole.EVIDENCE_REVIEWER],
        )

    async def run_director(
        self,
        analyst_output: AnalystOutput,
        reviewer_output: EvidenceReviewerOutput,
        alignment: Dict,  # NarrationAlignment
    ) -> DirectorOutput:
        """Role 3: Director"""
        prompt = f"""Create a cinematic shot plan for this technology documentary.

Analyst Output:
{analyst_output.model_dump_json(indent=2)}

Evidence Review:
{reviewer_output.model_dump_json(indent=2)}

Narration Alignment (clauses with timestamps):
{json.dumps(alignment, indent=2)[:3000]}

Plan shots that SHOW the action:
- Hook: real laptop/browser, URL typed, camera pushes through screen
- DNS: resolver, query/answer packets, not boxes
- TCP/TLS: handshake messages, encrypted data flow
- HTTP: GET request out, 200 response back
- Network: multi-hop path, fiber cross-section
- HTML: unstyled structure appears
- CSS: styles transform the SAME page
- JS: visible UI interaction
- Globe: schematic worldwide infrastructure
- Conclusion: return to browser, page loaded

Each shot: type, scale, camera motion, key entities, visual intent, continuity group.
Shots 3-8 seconds, complex 6-12s. No generic cards. Continuity across shots."""

        return await self.client.structured_output(
            prompt=prompt,
            schema=DirectorOutput,
            system=ROLE_SYSTEMS[ModelRole.DIRECTOR],
        )

    async def run_graph_planner(
        self,
        director_output: DirectorOutput,
        knowledge_graph: Dict,
    ) -> GraphPlannerOutput:
        """Role 4: Graph Planner"""
        prompt = f"""Compile the director's shot plan into renderer-ready scene graphs.

Director Output:
{director_output.model_dump_json(indent=2)}

Knowledge Graph:
{json.dumps(knowledge_graph, indent=2)[:3000]}

For each shot, create:
- Objects with: id, type (laptop/browser/serverRack/router/packet/cable/globe/codeEditor/dataChart/timeline/neuralNetwork), position, scale, material, props, visibility frames, continuity_id
- Actions with: target, kind (typeText/travel/pulse/rotate/scale/fade/morph/highlight/reveal/click/transform/cameraMove), start/end frames, params, easing
- Camera: preset (isometric/front/side/top/closeup/wide), motion, fov
- Layout: landscape strategy (sideBySide/verticalDepth/flowLeftToRight/centered), portrait strategy
- Background: type (studio/gradient/grid), lighting (rimBlue/rimWarm/keyFill/dramatic/flat)

Ensure continuity: same object IDs across shots in continuity group.
Reject unknown object/action types."""

        return await self.client.structured_output(
            prompt=prompt,
            schema=GraphPlannerOutput,
            system=ROLE_SYSTEMS[ModelRole.GRAPH_PLANNER],
        )

    async def run_critic(
        self,
        graph_planner_output: GraphPlannerOutput,
        analyst_output: AnalystOutput,
        reviewer_output: EvidenceReviewerOutput,
        alignment: Dict,
    ) -> CriticOutput:
        """Role 5: Critic"""
        prompt = f"""Review the compiled scene graph for quality issues.

Graph Planner Output:
{graph_planner_output.model_dump_json(indent=2)[:3000]}

Original Analysis:
{analyst_output.model_dump_json(indent=2)}

Evidence Review:
{reviewer_output.model_dump_json(indent=2)}

Check for:
1. Semantic correctness: entity roles, relation directions, event ordering match evidence
2. Visual design: no duplicate compositions (>2 consecutive similar), meaningful state changes each shot, readable labels, safe areas
3. Technical: valid object/action types, referential integrity, frame bounds
4. Narration coverage: every important clause has corresponding visual action

Report issues with: id, severity (critical/major/minor), category (semantic/visual/technical/continuity), shot_id, frame, message, suggested_fix.
Overall pass/fail assessment."""

        return await self.client.structured_output(
            prompt=prompt,
            schema=CriticOutput,
            system=ROLE_SYSTEMS[ModelRole.CRITIC],
        )

    async def run_full_pipeline(
        self,
        script: str,
        asr_segments: List = None,
        research_sources: List = None,
        research_evidence: List = None,
        knowledge_graph: Dict = None,
        alignment: Dict = None,
    ) -> Dict[str, Any]:
        """Run all roles sequentially"""
        results = {}

        # Role 1: Analyst
        logger.info("Running Analyst...")
        analyst = await self.run_analyst(script, asr_segments, research_sources)
        results["analyst"] = analyst

        # Role 2: Evidence Reviewer
        logger.info("Running Evidence Reviewer...")
        reviewer = await self.run_evidence_reviewer(analyst, knowledge_graph or {}, research_evidence)
        results["reviewer"] = reviewer

        # Role 3: Director
        logger.info("Running Director...")
        director = await self.run_director(analyst, reviewer, alignment or {})
        results["director"] = director

        # Role 4: Graph Planner
        logger.info("Running Graph Planner...")
        planner = await self.run_graph_planner(director, knowledge_graph or {})
        results["planner"] = planner

        # Role 5: Critic
        logger.info("Running Critic...")
        critic = await self.run_critic(planner, analyst, reviewer, alignment or {})
        results["critic"] = critic

        return results