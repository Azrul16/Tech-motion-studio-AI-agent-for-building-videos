"""Integration tests for pipeline stages"""
import pytest
import json
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock

from backend.audio.processing import process_audio_pipeline, get_audio_info
from backend.transcription.whisper import WhisperTranscriber, TranscriptionResult, ASRSegment, ASRWord
from backend.alignment.aligner import align_script_to_asr, NarrationAlignment
from backend.research.providers import ResearchManager, WikipediaProvider, ResearchSource
from backend.knowledge.graph import build_knowledge_graph, KnowledgeGraph, Entity, Relation, Event
from backend.director.planner import Director, ShotList, Shot
from backend.scene_graph.compiler import SceneGraphCompiler, CompiledStoryboard
from backend.quality.gates import run_quality_gates, QualityReport


class MockAudioFile:
    """Mock audio file for testing"""
    def __init__(self, path: Path):
        self.path = path


def test_audio_processing_pipeline(tmp_path):
    """Test audio processing creates expected outputs"""
    # Create a dummy audio file (silence)
    import subprocess
    audio_path = tmp_path / "test_audio.wav"
    result = subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "2",
        "-c:a", "pcm_s16le", str(audio_path)
    ], capture_output=True)

    if result.returncode != 0:
        pytest.skip("ffmpeg not available for audio test")

    project_dir = tmp_path / "project"
    project_dir.mkdir()

    processed = process_audio_pipeline(
        input_path=audio_path,
        project_dir=project_dir,
        clean=True,
        normalize=True,
    )

    assert processed.original_path.exists()
    assert processed.cleaned_path.exists()
    assert processed.asr_path.exists()
    assert processed.mix_path.exists()
    assert processed.info.duration > 0
    assert processed.info.sample_rate == 48000
    assert processed.info.channels == 2


def test_transcription_result_serialization():
    """Test transcription result can be serialized/deserialized"""
    from backend.transcription.whisper import save_transcription, load_transcription, format_srt, format_vtt

    result = TranscriptionResult(
        language="en",
        language_probability=0.99,
        segments=[
            ASRSegment(
                start=0.0,
                end=2.0,
                text="Hello world",
                confidence=-0.2,
                words=[
                    ASRWord(word="Hello", start=0.0, end=1.0, confidence=0.99),
                    ASRWord(word="world", start=1.0, end=2.0, confidence=0.98),
                ],
            ),
        ],
        duration=5.0,
        model="base",
        compute_type="int8",
    )

    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        tmp_path = Path(f.name)

    try:
        save_transcription(result, tmp_path)
        loaded = load_transcription(tmp_path)

        assert loaded.language == result.language
        assert len(loaded.segments) == len(result.segments)
        assert loaded.segments[0].text == "Hello world"
        assert len(loaded.segments[0].words) == 2

        # Test SRT/VTT
        srt = format_srt(result.segments)
        assert "00:00:00,000 --> 00:00:02,000" in srt
        assert "Hello world" in srt

        vtt = format_vtt(result.segments)
        assert "00:00:00.000 --> 00:00:02.000" in vtt
        assert "Hello world" in vtt
    finally:
        tmp_path.unlink(missing_ok=True)


def test_alignment_pipeline():
    """Test full alignment pipeline"""
    script = "When you type a URL in your browser and press Enter, a journey begins."

    transcription = TranscriptionResult(
        language="en",
        language_probability=0.99,
        segments=[
            ASRSegment(
                start=0.5,
                end=4.0,
                text="When you type a URL in your browser and press Enter",
                confidence=-0.2,
                words=[
                    ASRWord(word="When", start=0.5, end=0.7, confidence=0.99),
                    ASRWord(word="you", start=0.7, end=0.8, confidence=0.98),
                    ASRWord(word="type", start=0.8, end=1.0, confidence=0.97),
                    ASRWord(word="a", start=1.0, end=1.1, confidence=0.99),
                    ASRWord(word="URL", start=1.1, end=1.4, confidence=0.95),
                    ASRWord(word="in", start=1.4, end=1.5, confidence=0.99),
                    ASRWord(word="your", start=1.5, end=1.6, confidence=0.98),
                    ASRWord(word="browser", start=1.6, end=1.9, confidence=0.96),
                    ASRWord(word="and", start=1.9, end=2.0, confidence=0.99),
                    ASRWord(word="press", start=2.0, end=2.2, confidence=0.97),
                    ASRWord(word="Enter", start=2.2, end=4.0, confidence=0.95),
                ],
            ),
            ASRSegment(
                start=4.5,
                end=6.0,
                text="a journey begins",
                confidence=-0.3,
                words=[
                    ASRWord(word="a", start=4.5, end=4.6, confidence=0.99),
                    ASRWord(word="journey", start=4.6, end=5.2, confidence=0.95),
                    ASRWord(word="begins", start=5.2, end=6.0, confidence=0.96),
                ],
            ),
        ],
        duration=10.0,
        model="base",
        compute_type="int8",
    )

    alignment = align_script_to_asr(script, transcription, fps=30)

    assert isinstance(alignment, NarrationAlignment)
    assert len(alignment.aligned_clauses) >= 1
    assert alignment.fps == 30

    # Check frames are reasonable
    for clause in alignment.aligned_clauses:
        assert clause.start_frame >= 0
        assert clause.end_frame > clause.start_frame
        assert clause.confidence >= 0


def test_knowledge_graph_building():
    """Test knowledge graph from script"""
    script = """
    The browser sends a DNS query to the resolver.
    The resolver returns an IP address.
    The browser connects to the server via TCP.
    Then TLS handshake happens.
    HTTP request is sent and response received.
    """

    kg = build_knowledge_graph(script=script)

    assert len(kg.entities) > 0
    assert len(kg.relations) > 0
    assert len(kg.events) > 0

    # Check for expected entities
    labels = [e.label.lower() for e in kg.entities.values()]
    assert any("browser" in l for l in labels)
    assert any("dns" in l or "resolver" in l for l in labels)
    assert any("ip" in l for l in labels)
    assert any("server" in l for l in labels)
    assert any("tcp" in l for l in labels)


def test_director_shot_planning():
    """Test director creates shot list from alignment"""
    from backend.alignment.aligner import AlignedClause

    # Create mock alignment
    clauses = [
        AlignedClause(
            script_text="When you type a URL in your browser and press Enter",
            asr_text="When you type a URL in your browser and press Enter",
            start_frame=15,
            end_frame=120,
            confidence=0.9,
            matched_words=["When", "you", "type", "URL", "browser", "Enter"],
            unmatched_script=[],
            unmatched_asr=[],
            source="word",
        ),
        AlignedClause(
            script_text="The browser sends a DNS query to the resolver",
            asr_text="The browser sends a DNS query to the resolver",
            start_frame=120,
            end_frame=240,
            confidence=0.85,
            matched_words=["browser", "sends", "DNS", "query", "resolver"],
            unmatched_script=[],
            unmatched_asr=[],
            source="word",
        ),
        AlignedClause(
            script_text="The resolver returns an IP address",
            asr_text="The resolver returns an IP address",
            start_frame=240,
            end_frame=360,
            confidence=0.88,
            matched_words=["resolver", "returns", "IP", "address"],
            unmatched_script=[],
            unmatched_asr=[],
            source="word",
        ),
    ]

    alignment = NarrationAlignment(
        script="Test script",
        asr_segments=[],
        aligned_clauses=clauses,
        mismatches=[],
        fps=30,
    )

    # Mock knowledge graph
    kg = KnowledgeGraph()
    browser = Entity(id="browser", type="device", label="Browser", source_ids=["script"])
    resolver = Entity(id="resolver", type="server", label="Resolver", source_ids=["script"])
    kg.add_entity(browser)
    kg.add_entity(resolver)

    director = Director(fps=30)
    shot_list = director.create_shot_list(alignment, kg, [])

    assert isinstance(shot_list, ShotList)
    assert len(shot_list.shots) == 3
    assert shot_list.total_frames > 0
    assert shot_list.fps == 30

    # Check shot types
    shot_types = [s.shot_type for s in shot_list.shots]
    assert any(st.value == "process_action" for st in shot_types)

    # Check continuity groups
    assert len(shot_list.continuity_groups) >= 0


def test_scene_graph_compilation():
    """Test scene graph compiler produces valid storyboard"""
    # Create simple shot list
    shot = Shot(
        shot_id="test_shot",
        shot_type="process_action",
        scale="medium",
        camera_motion="focus_shift",
        start_frame=0,
        end_frame=90,
        narration_text="Test shot",
        visual_intent=Mock(
            primary_action="Show process",
            key_entities=["browser", "server"],
            relationship="browser sends to server",
            focal_point="browser",
        ),
        objects=["browser", "server"],
        layout_landscape={"strategy": "flow_left_to_right"},
        layout_portrait={"strategy": "flow_top_to_bottom"},
        background={"type": "studio", "lighting": "rim_blue"},
        transition_in="cut",
        transition_out="cut",
    )

    shot_list = ShotList(
        shots=[shot],
        total_frames=90,
        fps=30,
    )

    kg = KnowledgeGraph()
    browser = Entity(id="browser", type="device", label="Browser", source_ids=["script"])
    server = Entity(id="server", type="server", label="Server", source_ids=["script"])
    kg.add_entity(browser)
    kg.add_entity(server)

    compiler = SceneGraphCompiler(fps=30)
    storyboard = compiler.compile_storyboard(shot_list, kg)

    assert isinstance(storyboard, CompiledStoryboard)
    assert len(storyboard.scenes) == 1
    assert storyboard.duration_frames == 90
    assert storyboard.fps == 30

    scene = storyboard.scenes[0]
    assert scene.shot_id == "test_shot"
    assert len(scene.objects) > 0
    assert len(scene.actions) > 0
    assert scene.camera is not None
    assert scene.layout is not None
    assert scene.background is not None


def test_quality_gates():
    """Test quality gates run without errors"""
    # Create minimal test data
    shot = Shot(
        shot_id="test_shot",
        shot_type="process_action",
        scale="medium",
        camera_motion="focus_shift",
        start_frame=0,
        end_frame=90,
        narration_text="Test shot",
        visual_intent=Mock(
            primary_action="Show process",
            key_entities=["browser", "server"],
            relationship="browser sends to server",
            focal_point="browser",
        ),
        objects=["browser", "server"],
        layout_landscape={"strategy": "flow_left_to_right"},
        layout_portrait={"strategy": "flow_top_to_bottom"},
        background={"type": "studio", "lighting": "rim_blue"},
        transition_in="cut",
        transition_out="cut",
    )

    shot_list = ShotList(
        shots=[shot],
        total_frames=90,
        fps=30,
    )

    kg = KnowledgeGraph()
    browser = Entity(id="browser", type="device", label="Browser", source_ids=["script"])
    server = Entity(id="server", type="server", label="Server", source_ids=["script"])
    kg.add_entity(browser)
    kg.add_entity(server)

    compiler = SceneGraphCompiler(fps=30)
    storyboard = compiler.compile_storyboard(shot_list, kg)

    alignment = NarrationAlignment(
        script="Test script",
        asr_segments=[],
        aligned_clauses=[],
        mismatches=[],
        fps=30,
    )

    # Run quality gates (should not crash)
    report = run_quality_gates(
        project_id="test",
        storyboard=storyboard,
        shot_list=shot_list,
        knowledge_graph=kg,
        alignment=alignment,
        sources=[],
        output_paths={},
    )

    assert isinstance(report, QualityReport)
    assert report.project_id == "test"
    assert report.overall_status in ["pass", "warn", "fail"]
    assert "semantic" in report.gates
    assert "visual" in report.gates
    assert "technical" in report.gates


def test_research_provider_wikipedia(monkeypatch):
    """Test Wikipedia provider search"""
    import asyncio
    import httpx
    from backend.research import providers
    client_type = httpx.AsyncClient
    def wikipedia_response(request):
        assert request.url.params['srsearch'] == 'DNS'
        return httpx.Response(200, json={'query': {'search': [
            {'pageid': 1, 'title': 'Domain Name System', 'snippet': 'DNS protocol'}
        ]}})
    transport = httpx.MockTransport(wikipedia_response)
    monkeypatch.setattr(providers.httpx, 'AsyncClient', lambda **kwargs: client_type(transport=transport, **kwargs))

    async def test():
        provider = WikipediaProvider()
        sources = await provider.search("DNS", max_results=3)
        assert len(sources) <= 3
        for s in sources:
            assert isinstance(s, ResearchSource)
            assert s.id.startswith("wikipedia:")
            assert s.title
            assert s.url.startswith("https://en.wikipedia.org/")

    asyncio.run(test())


def test_full_pipeline_mock():
    """Test full pipeline with mocked components"""
    from backend.pipeline.orchestrator import PipelineOrchestrator, PipelineContext
    from backend.audio.processing import ProcessedAudio, AudioInfo
    from backend.transcription.whisper import TranscriptionResult, ASRSegment, ASRWord
    from backend.alignment.aligner import NarrationAlignment, AlignedClause

    with tempfile.TemporaryDirectory() as tmpdir:
        project_dir = Path(tmpdir)
        (project_dir / "audio").mkdir()
        (project_dir / "plans").mkdir()
        (project_dir / "research").mkdir()
        (project_dir / "output").mkdir()

        # Mock processed audio
        mock_audio = ProcessedAudio(
            original_path=project_dir / "audio" / "original.wav",
            cleaned_path=project_dir / "audio" / "cleaned.wav",
            asr_path=project_dir / "audio" / "asr.wav",
            mix_path=project_dir / "audio" / "mix.wav",
            info=AudioInfo(
                duration=5.0,
                sample_rate=48000,
                channels=2,
                format="wav",
                bitrate=None,
                codec="pcm_s16le",
            ),
        )

        # Mock transcription
        mock_transcription = TranscriptionResult(
            language="en",
            language_probability=0.99,
            segments=[
                ASRSegment(
                    start=0.0,
                    end=5.0,
                    text="Test narration",
                    confidence=-0.2,
                    words=[
                        ASRWord(word="Test", start=0.0, end=1.0, confidence=0.99),
                        ASRWord(word="narration", start=1.0, end=5.0, confidence=0.98),
                    ],
                ),
            ],
            duration=5.0,
            model="base",
            compute_type="int8",
        )

        # Mock alignment
        mock_alignment = NarrationAlignment(
            script="Test narration",
            asr_segments=mock_transcription.segments,
            aligned_clauses=[
                AlignedClause(
                    script_text="Test narration",
                    asr_text="Test narration",
                    start_frame=0,
                    end_frame=150,
                    confidence=0.9,
                    matched_words=["Test", "narration"],
                    unmatched_script=[],
                    unmatched_asr=[],
                    source="word",
                ),
            ],
            mismatches=[],
            fps=30,
        )

        context = PipelineContext(
            project_id="test",
            job_id="test_job",
            project_dir=project_dir,
            script="Test narration",
            original_audio=project_dir / "audio" / "original.wav",
            settings={
                "whisper_model": "base",
                "whisper_device": "cpu",
                "whisper_compute_type": "int8",
                "fps": 30,
                "orientations": ["landscape"],
                "quality": "draft",
                "enable_research": False,
            },
            processed_audio=mock_audio,
            transcription=mock_transcription,
            alignment=mock_alignment,
        )

        # Test that orchestrator can be created and stages can be called
        orchestrator = PipelineOrchestrator()
        orchestrator.context = context

        # These should not raise (they have fallbacks for missing implementations)
        orchestrator._stage_research()
        assert context.research_sources == []
        assert context.research_evidence == []

        orchestrator._stage_knowledge_graph()
        assert context.knowledge_graph is not None
        assert isinstance(context.knowledge_graph, KnowledgeGraph)

        orchestrator._stage_shot_planning()
        assert context.shot_list is not None
        assert isinstance(context.shot_list, ShotList)

        orchestrator._stage_scene_graph()
        assert context.scene_graph is not None
        assert isinstance(context.scene_graph, CompiledStoryboard)

        orchestrator._stage_preview_render()
        assert context.preview_paths is not None

        # Metadata-only scaffolding cannot pass post-render media validation.
        with pytest.raises(RuntimeError, match='No rendered outputs'):
            orchestrator._stage_quality_check()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
