"""Pipeline orchestrator for TechMotion Studio V2"""
import json
import uuid
import logging
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Optional, Callable, Dict, Any, List
from datetime import datetime
from enum import Enum

from ..config import settings
from ..jobs import job_manager, Job, JobStatus, JobType
from ..audio.processing import process_audio_pipeline, ProcessedAudio
from ..transcription.whisper import WhisperTranscriber, TranscriptionResult, save_transcription, format_srt, format_vtt,vocabulary_hint
from ..alignment.aligner import align_script_to_asr, NarrationAlignment, save_alignment
from ..research.providers import ResearchManager, ResearchSource, EvidenceRecord
from ..knowledge.graph import KnowledgeGraph, build_knowledge_graph, Entity, Relation, Event
from ..director.planner import Director, ShotList, Shot
from ..scene_graph.compiler import SceneGraphCompiler, CompiledStoryboard
from ..intelligence.ollama_client import IntelligencePipeline, OllamaClient
from ..quality.gates import run_quality_gates, QualityReport, save_quality_report
from ..renderer_client.native import NativeRenderer

logger = logging.getLogger(__name__)


class PipelineStage(str, Enum):
    AUDIO_PREP = "audio_prep"
    TRANSCRIPTION = "transcription"
    ALIGNMENT = "alignment"
    RESEARCH = "research"
    KNOWLEDGE_GRAPH = "knowledge_graph"
    LLM_ANALYST = "llm_analyst"
    LLM_REVIEWER = "llm_reviewer"
    LLM_DIRECTOR = "llm_director"
    LLM_PLANNER = "llm_planner"
    LLM_CRITIC = "llm_critic"
    SHOT_PLANNING = "shot_planning"
    SCENE_GRAPH = "scene_graph"
    PREVIEW_RENDER = "preview_render"
    QUALITY_CHECK = "quality_check"
    FINAL_RENDER = "final_render"
    ENCODING = "encoding"
    COMPLETE = "complete"


@dataclass
class PipelineContext:
    project_id: str
    job_id: str
    project_dir: Path
    script: str
    original_audio: Path
    settings: Dict[str, Any]

    # Stage outputs
    processed_audio: Optional[ProcessedAudio] = None
    transcription: Optional[TranscriptionResult] = None
    alignment: Optional[NarrationAlignment] = None
    research_sources: Optional[List[ResearchSource]] = None
    research_evidence: Optional[List[EvidenceRecord]] = None
    knowledge_graph: Optional[KnowledgeGraph] = None

    # LLM outputs
    llm_analyst: Optional[Any] = None
    llm_reviewer: Optional[Any] = None
    llm_director: Optional[Any] = None
    llm_planner: Optional[Any] = None
    llm_critic: Optional[Any] = None

    shot_list: Optional[ShotList] = None
    scene_graph: Optional[CompiledStoryboard] = None
    preview_paths: Optional[Dict] = None
    quality_report: Optional[QualityReport] = None
    final_outputs: Optional[Dict] = None


class PipelineOrchestrator:
    def __init__(self, progress_callback: Optional[Callable[[float, str], None]] = None):
        self.progress_callback = progress_callback
        self.context: Optional[PipelineContext] = None
        self.intelligence = IntelligencePipeline()
        self.renderer = NativeRenderer()

    def _update_progress(self, progress: float, stage: str):
        if self.progress_callback:
            self.progress_callback(progress, stage)

    def run_full_pipeline(self, context: PipelineContext) -> Dict[str, Any]:
        """Run the complete generation pipeline"""
        self.context = context

        # Check if LLM is enabled - use 7B model only
        use_llm = self.context.settings.get("enable_llm", False)

        stages = [
            (PipelineStage.AUDIO_PREP, 0.05, self._stage_audio_prep),
            (PipelineStage.TRANSCRIPTION, 0.15, self._stage_transcription),
            (PipelineStage.ALIGNMENT, 0.20, self._stage_alignment),
            (PipelineStage.RESEARCH, 0.30, self._stage_research),
            (PipelineStage.KNOWLEDGE_GRAPH, 0.40, self._stage_knowledge_graph),
        ]

        # Add LLM stages if enabled (7B model only, no fallback)
        if use_llm:
            stages.extend([
                (PipelineStage.LLM_ANALYST, 0.45, self._stage_llm_analyst),
                (PipelineStage.LLM_REVIEWER, 0.50, self._stage_llm_reviewer),
                (PipelineStage.LLM_DIRECTOR, 0.55, self._stage_llm_director),
                (PipelineStage.LLM_PLANNER, 0.60, self._stage_llm_planner),
                (PipelineStage.LLM_CRITIC, 0.65, self._stage_llm_critic),
                (PipelineStage.SHOT_PLANNING, 0.70, self._stage_shot_planning),
                (PipelineStage.SCENE_GRAPH, 0.75, self._stage_scene_graph),
            ])
        else:
            stages.extend([
                (PipelineStage.SHOT_PLANNING, 0.50, self._stage_shot_planning),
                (PipelineStage.SCENE_GRAPH, 0.60, self._stage_scene_graph),
            ])

        stages.extend([
            (PipelineStage.PREVIEW_RENDER, 0.80, self._stage_preview_render),
            (PipelineStage.FINAL_RENDER, 0.95, self._stage_final_render),
            (PipelineStage.QUALITY_CHECK, 0.97, self._stage_quality_check),
            (PipelineStage.ENCODING, 0.98, self._stage_encoding),
            (PipelineStage.COMPLETE, 1.0, self._stage_complete),
        ])

        for stage, progress, stage_fn in stages:
            self._update_progress(progress, stage.value)
            logger.info(f"Running stage: {stage.value}")

            try:
                stage_fn()
            except Exception as e:
                logger.error(f"Stage {stage.value} failed: {e}")
                # For LLM stages, continue with fallback instead of failing
                if stage.value.startswith("llm_"):
                    logger.warning(f"LLM stage {stage.value} failed, using fallback")
                    self._handle_llm_fallback(stage)
                else:
                    raise

        return {
            "status": "needs_review" if self.context.quality_report and self.context.quality_report.overall_status == "needs_review" else "completed",
            "outputs": self.context.final_outputs,
            "quality_report": self.context.quality_report,
        }

    def _handle_llm_fallback(self, stage: PipelineStage):
        """Handle LLM stage failure with fallback"""
        # The fallback logic is built into each stage
        pass

    def _stage_audio_prep(self):
        """Stage 1: Audio preparation"""
        audio_dir = self.context.project_dir / "audio"
        audio_dir.mkdir(exist_ok=True)

        self.context.processed_audio = process_audio_pipeline(
            input_path=self.context.original_audio,
            project_dir=self.context.project_dir,
            clean=self.context.settings.get("clean_audio", True),
            normalize=True,
            target_lufs=-16.0,
            noise_cancellation=self.context.settings.get('noise_cancellation',True),
        )

        # Save audio manifest
        manifest = {
            "original": str(self.context.processed_audio.original_path),
            "cleaned": str(self.context.processed_audio.cleaned_path),
            "asr": str(self.context.processed_audio.asr_path),
            "mix": str(self.context.processed_audio.mix_path),
            "info": {
                "duration": self.context.processed_audio.info.duration,
                "sample_rate": self.context.processed_audio.info.sample_rate,
                "channels": self.context.processed_audio.info.channels,
                "codec": self.context.processed_audio.info.codec,
            },
            "loudness_lufs": self.context.processed_audio.loudness_lufs,
            "true_peak_db": self.context.processed_audio.true_peak_db,
        }
        (audio_dir / "processing.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    def _stage_transcription(self):
        """Stage 2: Speech transcription"""
        transcriber = WhisperTranscriber(
            model_name=self.context.settings.get("whisper_model", "base"),
            device=self.context.settings.get("whisper_device", "cpu"),
            compute_type=self.context.settings.get("whisper_compute_type", "int8"),
        )

        self.context.transcription = transcriber.transcribe(
            self.context.processed_audio.asr_path,
            language='en',
            beam_size=5,
            word_timestamps=True,
            vad_filter=True,
            initial_prompt=vocabulary_hint(self.context.script),
        )

        # Save transcription
        transcription_dir = self.context.project_dir / "transcription"
        transcription_dir.mkdir(exist_ok=True)
        save_transcription(self.context.transcription, transcription_dir / "transcription.json")

        # Generate captions
        srt_content = format_srt(self.context.transcription.segments)
        vtt_content = format_vtt(self.context.transcription.segments)
        (transcription_dir / "captions.srt").write_text(srt_content,encoding='utf-8')
        (transcription_dir / "captions.vtt").write_text(vtt_content,encoding='utf-8')

    def _stage_alignment(self):
        """Stage 3: Script-to-ASR alignment"""
        self.context.alignment = align_script_to_asr(
            script=self.context.script,
            asr_result=self.context.transcription,
            fps=self.context.settings.get("fps", 30),
        )

        # Save alignment
        plans_dir = self.context.project_dir / "plans"
        plans_dir.mkdir(exist_ok=True)
        save_alignment(self.context.alignment, plans_dir / "alignment.json")

    def _stage_research(self):
        """Stage 4: Research and evidence gathering"""
        research_dir = self.context.project_dir / "research"
        research_dir.mkdir(exist_ok=True)

        # Generate research queries from script
        import re
        sentences = re.split(r'(?<=[.!?।])\s+', self.context.script)
        key_terms = []
        for sent in sentences:
            words = sent.split()
            for w in words:
                if len(w) > 4 and w.lower() not in {"the", "and", "for", "with", "this", "that", "from"}:
                    key_terms.append(w)

        # Deduplicate and take top terms
        unique_terms = list(dict.fromkeys(key_terms))[:10]
        queries = [" ".join(unique_terms[i:i+3]) for i in range(0, len(unique_terms), 3)]

        # Run research if enabled
        if self.context.settings.get("enable_research", False):
            try:
                manager = ResearchManager(research_dir)
                # Run async research
                import asyncio
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    result = loop.run_until_complete(
                        manager.research_topic(
                            topic=self.context.script[:200],
                            sub_queries=queries,
                            max_results_per_query=3,
                        )
                    )
                    self.context.research_sources = [
                        ResearchSource(**s) for s in result.get("sources", [])
                    ]
                    self.context.research_evidence = [
                        EvidenceRecord(**e) for e in result.get("evidence", [])
                    ]
                finally:
                    loop.close()
            except Exception as e:
                logger.warning(f"Research failed: {e}")
                self.context.research_sources = []
                self.context.research_evidence = []
        else:
            self.context.research_sources = []
            self.context.research_evidence = []

        # Save sources
        (research_dir / "sources.json").write_text(
            json.dumps([asdict(s) for s in self.context.research_sources], indent=2, ensure_ascii=False)
        )

    def _stage_knowledge_graph(self):
        """Stage 5: Build technical knowledge graph"""
        plans_dir = self.context.project_dir / "plans"
        plans_dir.mkdir(exist_ok=True)

        # Build knowledge graph from script, ASR, and research
        self.context.knowledge_graph = build_knowledge_graph(
            script=self.context.script,
            asr_segments=self.context.transcription.segments if self.context.transcription else [],
            sources=self.context.research_sources,
            evidence=self.context.research_evidence,
        )

        # Save knowledge graph
        (plans_dir / "knowledge_graph.json").write_text(
            json.dumps(self.context.knowledge_graph.to_dict(), indent=2, ensure_ascii=False)
        )

    # LLM Pipeline Stages

    def _stage_llm_analyst(self):
        """Stage 6: LLM Analyst - Extract topic, entities, semantic events, claims"""
        if not self.context.settings.get("enable_llm", True):
            return

        self._update_progress(0.45, "LLM Analyst: Analyzing script...")

        plans_dir = self.context.project_dir / "plans"
        plans_dir.mkdir(exist_ok=True)

        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                # Prepare alignment data for analyst
                alignment_data = None
                if self.context.alignment:
                    alignment_data = {
                        "aligned_clauses": [
                            {
                                "script_text": c.script_text,
                                "asr_text": c.asr_text,
                                "start_frame": c.start_frame,
                                "end_frame": c.end_frame,
                                "confidence": c.confidence,
                                "matched_words": c.matched_words,
                                "source": c.source,
                            }
                            for c in self.context.alignment.aligned_clauses
                        ]
                    }

                # Prepare research sources
                research_sources = [asdict(s) for s in (self.context.research_sources or [])]

                result = loop.run_until_complete(
                    self.intelligence.run_analyst(
                        script=self.context.script,
                        asr_segments=self.context.transcription.segments if self.context.transcription else [],
                        research_sources=research_sources,
                    )
                )

                # Store analyst output
                self.context.llm_analyst = result

                # Save analyst output
                (plans_dir / "llm_analyst.json").write_text(
                    json.dumps(result.model_dump(), indent=2, ensure_ascii=False)
                )
            finally:
                loop.close()

        except Exception as e:
            logger.warning(f"LLM Analyst failed: {e}")
            self.context.llm_analyst = None

    def _stage_llm_reviewer(self):
        """Stage 7: LLM Evidence Reviewer - Validate roles, directions, ordering"""
        if not self.context.settings.get("enable_llm", True) or not self.context.llm_analyst:
            return

        self._update_progress(0.50, "LLM Reviewer: Validating technical accuracy...")

        plans_dir = self.context.project_dir / "plans"
        plans_dir.mkdir(exist_ok=True)

        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                # Prepare knowledge graph for reviewer
                kg_dict = self.context.knowledge_graph.to_dict() if self.context.knowledge_graph else {}

                # Prepare research evidence
                research_evidence = [asdict(e) for e in (self.context.research_evidence or [])]

                result = loop.run_until_complete(
                    self.intelligence.run_evidence_reviewer(
                        analyst_output=self.context.llm_analyst,
                        knowledge_graph=kg_dict,
                        research_evidence=research_evidence,
                    )
                )

                self.context.llm_reviewer = result

                (plans_dir / "llm_reviewer.json").write_text(
                    json.dumps(result.model_dump(), indent=2, ensure_ascii=False)
                )
            finally:
                loop.close()

        except Exception as e:
            logger.warning(f"LLM Reviewer failed: {e}")
            self.context.llm_reviewer = None

    def _stage_llm_director(self):
        """Stage 8: LLM Director - Create cinematic shot plan"""
        if not self.context.settings.get("enable_llm", True) or not self.context.llm_analyst:
            return

        self._update_progress(0.55, "LLM Director: Planning shots...")

        plans_dir = self.context.project_dir / "plans"
        plans_dir.mkdir(exist_ok=True)

        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                # Prepare alignment for director
                alignment_data = None
                if self.context.alignment:
                    alignment_data = {
                        "aligned_clauses": [
                            {
                                "script_text": c.script_text,
                                "asr_text": c.asr_text,
                                "start_frame": c.start_frame,
                                "end_frame": c.end_frame,
                                "confidence": c.confidence,
                                "matched_words": c.matched_words,
                                "source": c.source,
                            }
                            for c in self.context.alignment.aligned_clauses
                        ]
                    }

                result = loop.run_until_complete(
                    self.intelligence.run_director(
                        analyst_output=self.context.llm_analyst,
                        reviewer_output=self.context.llm_reviewer,
                        alignment=alignment_data or {},
                    )
                )

                self.context.llm_director = result

                (plans_dir / "llm_director.json").write_text(
                    json.dumps(result.model_dump(), indent=2, ensure_ascii=False)
                )
            finally:
                loop.close()

        except Exception as e:
            logger.warning(f"LLM Director failed: {e}")
            self.context.llm_director = None

    def _stage_llm_planner(self):
        """Stage 9: LLM Graph Planner - Compile scene graph"""
        if not self.context.settings.get("enable_llm", True) or not self.context.llm_director:
            return

        self._update_progress(0.60, "LLM Planner: Compiling scene graph...")

        plans_dir = self.context.project_dir / "plans"
        plans_dir.mkdir(exist_ok=True)

        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                kg_dict = self.context.knowledge_graph.to_dict() if self.context.knowledge_graph else {}

                result = loop.run_until_complete(
                    self.intelligence.run_graph_planner(
                        director_output=self.context.llm_director,
                        knowledge_graph=kg_dict,
                    )
                )

                self.context.llm_planner = result

                (plans_dir / "llm_planner.json").write_text(
                    json.dumps(result.model_dump(), indent=2, ensure_ascii=False)
                )
            finally:
                loop.close()

        except Exception as e:
            logger.warning(f"LLM Planner failed: {e}")
            self.context.llm_planner = None

    def _stage_llm_critic(self):
        """Stage 10: LLM Critic - Quality review of scene graph"""
        if not self.context.settings.get("enable_llm", True) or not self.context.llm_planner:
            return

        self._update_progress(0.65, "LLM Critic: Reviewing quality...")

        plans_dir = self.context.project_dir / "plans"
        plans_dir.mkdir(exist_ok=True)

        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                alignment_data = None
                if self.context.alignment:
                    alignment_data = {
                        "aligned_clauses": [
                            {
                                "script_text": c.script_text,
                                "asr_text": c.asr_text,
                                "start_frame": c.start_frame,
                                "end_frame": c.end_frame,
                                "confidence": c.confidence,
                                "matched_words": c.matched_words,
                                "source": c.source,
                            }
                            for c in self.context.alignment.aligned_clauses
                        ]
                    }

                result = loop.run_until_complete(
                    self.intelligence.run_critic(
                        graph_planner_output=self.context.llm_planner,
                        analyst_output=self.context.llm_analyst,
                        reviewer_output=self.context.llm_reviewer,
                        alignment=alignment_data or {},
                    )
                )

                self.context.llm_critic = result

                (plans_dir / "llm_critic.json").write_text(
                    json.dumps(result.model_dump(), indent=2, ensure_ascii=False)
                )
            finally:
                loop.close()

        except Exception as e:
            logger.warning(f"LLM Critic failed: {e}")
            self.context.llm_critic = None

    def _stage_shot_planning(self):
        """Stage: Creative shot planning"""
        self._update_progress(0.70, "Planning shots...")

        director = Director(fps=self.context.settings.get("fps", 30))
        plans_dir = self.context.project_dir / "plans"
        plans_dir.mkdir(exist_ok=True)

        # Convert research sources to dict format
        research_sources = [asdict(s) for s in (self.context.research_sources or [])]

        # Use LLM director output if available
        if self.context.llm_director:
            # Convert LLM director output to shot list
            # For now, use the rule-based director as fallback
            # In production, would parse LLM output into ShotList
            pass

        self.context.shot_list = director.create_shot_list(
            alignment=self.context.alignment,
            knowledge_graph=self.context.knowledge_graph,
            research_sources=research_sources,
        )

        # Save shot list
        (plans_dir / "shot_list.json").write_text(
            json.dumps({
                "shots": [asdict(s) for s in self.context.shot_list.shots],
                "total_frames": self.context.shot_list.total_frames,
                "fps": self.context.shot_list.fps,
                "continuity_groups": self.context.shot_list.continuity_groups,
            }, indent=2, ensure_ascii=False)
        )

    def _stage_scene_graph(self):
        """Stage: Compile scene graph"""
        self._update_progress(0.75, "Compiling scene graph...")

        plans_dir = self.context.project_dir / "plans"
        plans_dir.mkdir(exist_ok=True)

        compiler = SceneGraphCompiler(fps=self.context.settings.get("fps", 30))

        # Use LLM planner output if available
        if self.context.llm_planner:
            # In production, would use LLM planner output to guide scene graph
            pass

        self.context.scene_graph = compiler.compile_storyboard(
            shot_list=self.context.shot_list,
            knowledge_graph=self.context.knowledge_graph,
        )

        # Save scene graph
        (plans_dir / "scene_graph.json").write_text(
            json.dumps({
                "schema_version": self.context.scene_graph.schema_version,
                "duration_frames": self.context.scene_graph.duration_frames,
                "fps": self.context.scene_graph.fps,
                "scenes": [compiler._scene_to_dict(s) for s in self.context.scene_graph.scenes],
                "global_objects": [asdict(g) for g in self.context.scene_graph.global_objects],
                "continuity_groups": self.context.scene_graph.continuity_groups,
            }, indent=2, ensure_ascii=False)
        )

    def _stage_preview_render(self):
        """Stage: Preview render (low res) - draft quality"""
        self._update_progress(0.80, "Rendering preview...")

        # For now, skip preview and go straight to final render
        # In production, would render 720p draft first
        self.context.preview_paths = {
            "landscape": None,
            "portrait": None,
            "status": "skipped",
            "note": "Preview render skipped, proceeding to final",
        }

    def _stage_quality_check(self):
        from ..quality.gates import GateResult, GateStatus, CheckResult
        if not self.context.final_outputs:
            raise RuntimeError('No rendered outputs are available for quality validation')
        checks = []
        for orientation, output in self.context.final_outputs.items():
            validation = output['validation']
            checks.append(CheckResult(orientation, f'{orientation} media validation',
                                      GateStatus.PASS if validation['valid'] else GateStatus.FAIL,
                                      'Actual ffprobe streams, dimensions, frame rate, audio and duration checked', validation))
        valid = all(check.status == GateStatus.PASS for check in checks)
        self.context.quality_report = QualityReport(
            project_id=self.context.project_id, generated_at=datetime.utcnow().isoformat(),
            gates={
                'technical': GateResult(GateStatus.PASS if valid else GateStatus.FAIL, checks),
                'semantic': GateResult(GateStatus.WARN, [CheckResult('content_review', 'Content review', GateStatus.WARN,
                    'Original script preserved. Claims require human verification; no automatic fact-check assertion.')]),
                'visual': GateResult(GateStatus.WARN, [CheckResult('visual_review', 'Visual review', GateStatus.WARN,
                    'Review the exported illustrations and caption timing.')]),
            }, issues=[], overall_status='needs_review' if valid else 'fail', storyboard_hash='')
        save_quality_report(self.context.quality_report, self.context.project_dir / 'output/quality_report.json')
        if not valid:
            raise RuntimeError('Rendered media failed validation')

    def _stage_final_render(self):
        self.context.final_outputs = self.renderer.render(
            self.context, lambda p, message: self._update_progress(.8 + .15 * p, message)
        )

    def _stage_encoding(self):
        """Stage 11: Final encoding and muxing (handled by renderer)"""
        # Renderer handles audio muxing
        pass

    def _stage_complete(self):
        """Stage 12: Finalize"""
        # Save final manifest
        manifest = {
            "project_id": self.context.project_id,
            "job_id": self.context.job_id,
            "completed_at": datetime.utcnow().isoformat(),
            "script": self.context.script,
            "original_audio": str(self.context.original_audio),
            "settings": self.context.settings,
            "outputs": self.context.final_outputs,
            "quality_report": asdict(self.context.quality_report) if self.context.quality_report else None,
        }
        (self.context.project_dir / "output" / "manifest.json").write_text(json.dumps(manifest, indent=2))


def create_generation_job(
    project_id: str,
    script: str,
    original_audio: Path,
    settings: Dict[str, Any],
    project_dir: Path,
) -> Job:
    """Create and start a full generation job"""
    job = job_manager.create_job(project_id, JobType.GENERATE)

    def worker(job: Job, progress_callback: Callable[[float, str], None]):
        orchestrator = PipelineOrchestrator(progress_callback)

        context = PipelineContext(
            project_id=project_id,
            job_id=job.id,
            project_dir=project_dir,
            script=script,
            original_audio=original_audio,
            settings=settings,
        )

        return orchestrator.run_full_pipeline(context)

    job_manager.start_job(job.id, worker)
    return job
