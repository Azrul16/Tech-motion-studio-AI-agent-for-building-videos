"""Remotion renderer client for TechMotion Studio V2"""
import json
import logging
import subprocess
import tempfile
import shutil
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Any, Callable
from enum import Enum

from ..config import settings

logger = logging.getLogger(__name__)


class RenderStatus(str, Enum):
    QUEUED = "queued"
    PREPARING = "preparing"
    BUNDLING = "bundling"
    RENDERING = "rendering"
    ENCODING = "encoding"
    MUXING = "muxing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class RenderJob:
    id: str
    composition_id: str
    orientation: str  # landscape, portrait
    quality: str  # draft, final
    width: int
    height: int
    fps: int
    duration_frames: int
    scene_graph_path: Path
    audio_path: Path
    output_path: Path
    status: RenderStatus = RenderStatus.QUEUED
    progress: float = 0.0
    current_frame: int = 0
    error: Optional[str] = None


class RemotionRenderer:
    """Client for rendering with Remotion"""

    def __init__(
        self,
        renderer_path: Path = None,
        node_exe: str = None,
        chromium_path: str = None,
        concurrency: int = 1,
    ):
        self.renderer_path = renderer_path or settings.RENDERER_PATH
        self.node_exe = node_exe or self._find_node()
        self.chromium_path = chromium_path or settings.CHROMIUM_PATH
        self.concurrency = concurrency
        self.ffmpeg_path = settings.FFMPEG_PATH
        self.ffprobe_path = settings.FFPROBE_PATH

    def _find_node(self) -> str:
        """Find Node.js executable"""
        # Check local runtime
        local_node = self.renderer_path.parent / ".runtime" / "node" / "node.exe"
        if local_node.exists():
            return str(local_node)
        raise RuntimeError('Project-local Node.js is missing; run setup.bat')

    def check_environment(self) -> Dict[str, Any]:
        """Check if rendering environment is ready"""
        checks = {
            "node": False,
            "npm": False,
            "remotion": False,
            "chromium": False,
            "ffmpeg": False,
            "ffprobe": False,
            "dependencies": False,
        }

        # Check Node
        try:
            result = subprocess.run([self.node_exe, "--version"], capture_output=True, text=True, timeout=5)
            checks["node"] = result.returncode == 0
            checks["node_version"] = result.stdout.strip()
        except Exception:
            pass

        # Check npm
        npm_exe = str(Path(self.node_exe).parent / "npm.cmd")
        try:
            result = subprocess.run([npm_exe, "--version"], capture_output=True, text=True, timeout=5)
            checks["npm"] = result.returncode == 0
        except Exception:
            pass

        # Check Remotion
        remotion_bin = self.renderer_path / "node_modules" / ".bin" / "remotion"
        if not remotion_bin.exists():
            remotion_bin = self.renderer_path / "node_modules" / ".bin" / "remotion.cmd"
        checks["remotion"] = remotion_bin.exists()
        checks["remotion_path"] = str(remotion_bin) if checks["remotion"] else None

        # Check Chromium
        if self.chromium_path:
            checks["chromium"] = Path(self.chromium_path).exists()
        else:
            checks['chromium'] = False

        # Check FFmpeg
        try:
            result = subprocess.run([self.ffmpeg_path, "-version"], capture_output=True, text=True, timeout=5)
            checks["ffmpeg"] = result.returncode == 0
        except Exception:
            pass

        # Check FFprobe
        try:
            result = subprocess.run([self.ffprobe_path, "-version"], capture_output=True, text=True, timeout=5)
            checks["ffprobe"] = result.returncode == 0
        except Exception:
            pass

        # Check dependencies
        checks["dependencies"] = (self.renderer_path / "node_modules").exists()

        return checks

    def install_dependencies(self, progress_callback: Callable[[float, str], None] = None) -> bool:
        """Install renderer dependencies"""
        if progress_callback:
            progress_callback(0.1, "Installing npm dependencies...")

        npm_exe = str(Path(self.node_exe).parent / "npm.cmd")
        try:
            result = subprocess.run(
                [npm_exe, "ci"],
                cwd=self.renderer_path,
                capture_output=True,
                text=True,
                timeout=300,
            )
            if result.returncode != 0:
                # Try npm install
                result = subprocess.run(
                    [npm_exe, "install"],
                    cwd=self.renderer_path,
                    capture_output=True,
                    text=True,
                    timeout=300,
                )
            if progress_callback:
                progress_callback(1.0, "Dependencies installed" if result.returncode == 0 else "Install failed")
            return result.returncode == 0
        except Exception as e:
            logger.error(f"Dependency install failed: {e}")
            if progress_callback:
                progress_callback(1.0, f"Install failed: {e}")
            return False

    def render_composition(
        self,
        job: RenderJob,
        progress_callback: Callable[[float, str], None] = None,
    ) -> bool:
        """Render a composition using Remotion"""
        remotion_bin = self.renderer_path / "node_modules" / ".bin" / "remotion"
        if not remotion_bin.exists():
            remotion_bin = self.renderer_path / "node_modules" / ".bin" / "remotion.cmd"

        if not remotion_bin.exists():
            job.error = "Remotion not found. Run install_dependencies first."
            job.status = RenderStatus.FAILED
            return False

        # Prepare output directory
        job.output_path.parent.mkdir(parents=True, exist_ok=True)

        # Create temp directory for frames
        with tempfile.TemporaryDirectory(prefix="techmotion_render_",dir=settings.TEMP_DIR) as tmpdir:
            tmpdir_path = Path(tmpdir)
            frames_dir = tmpdir_path / "frames"
            frames_dir.mkdir()

            job.status = RenderStatus.RENDERING

            # Build remotion render command
            # remotion render <composition> <output> --props=<json> --concurrency=N
            props = {
                "sceneGraphPath": str(job.scene_graph_path),
                "orientation": job.orientation,
                "quality": job.quality,
            }

            cmd = [
                str(remotion_bin),
                "render",
                job.composition_id,
                str(job.output_path),
                f"--props={json.dumps(props)}",
                f"--concurrency={self.concurrency}",
                f"--image-format=png",  # Render frames first for better control
                f"--output-dir={frames_dir}",
            ]

            if self.chromium_path:
                cmd.extend([f"--chromium-path={self.chromium_path}"])

            logger.info(f"Rendering: {' '.join(cmd)}")

            if progress_callback:
                progress_callback(0.2, "Starting Remotion render...")

            try:
                # Run render with progress monitoring
                process = subprocess.Popen(
                    cmd,
                    cwd=self.renderer_path,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                )

                frame_count = 0
                for line in process.stdout:
                    logger.debug(f"Remotion: {line.strip()}")
                    # Parse progress from output
                    if "Rendering frame" in line:
                        import re
                        match = re.search(r"Rendering frame (\d+)/(\d+)", line)
                        if match:
                            frame_count = int(match.group(1))
                            total = int(match.group(2))
                            job.current_frame = frame_count
                            job.progress = 0.2 + 0.6 * (frame_count / total)
                            if progress_callback:
                                progress_callback(job.progress, f"Rendering frame {frame_count}/{total}")

                process.wait()

                if process.returncode != 0:
                    job.error = f"Remotion render failed with code {process.returncode}"
                    job.status = RenderStatus.FAILED
                    return False

                job.status = RenderStatus.ENCODING
                job.progress = 0.85

                if progress_callback:
                    progress_callback(0.85, "Encoding video...")

                # Frames are already encoded by Remotion to output_path
                # But we need to mux audio
                if not self._mux_audio(job, progress_callback):
                    return False

                job.status = RenderStatus.COMPLETED
                job.progress = 1.0
                job.current_frame = job.duration_frames

                if progress_callback:
                    progress_callback(1.0, "Render complete")

                return True

            except subprocess.TimeoutExpired:
                job.error = "Render timed out"
                job.status = RenderStatus.FAILED
                return False
            except Exception as e:
                job.error = f"Render error: {e}"
                job.status = RenderStatus.FAILED
                return False

    def _mux_audio(
        self,
        job: RenderJob,
        progress_callback: Callable[[float, str], None] = None,
    ) -> bool:
        """Mux audio track into rendered video"""
        if not job.audio_path.exists():
            job.error = f"Audio file not found: {job.audio_path}"
            return False

        # Create temp output for muxed version
        muxed_path = job.output_path.with_suffix(".muxed.mp4")

        cmd = [
            self.ffmpeg_path,
            "-y",
            "-i", str(job.output_path),
            "-i", str(job.audio_path),
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "128k",
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-shortest",
            "-movflags", "+faststart",
            str(muxed_path),
        ]

        logger.info(f"Muxing audio: {' '.join(cmd)}")

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if result.returncode != 0:
                logger.error(f"Mux failed: {result.stderr}")
                job.error = f"Audio mux failed: {result.stderr}"
                return False

            # Replace original with muxed
            shutil.move(str(muxed_path), str(job.output_path))
            return True

        except Exception as e:
            logger.error(f"Mux error: {e}")
            job.error = f"Mux error: {e}"
            return False

    def validate_output(self, output_path: Path) -> Dict[str, Any]:
        """Validate rendered output with ffprobe"""
        if not output_path.exists():
            return {"valid": False, "error": "File not found"}

        cmd = [
            self.ffprobe_path,
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(output_path),
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if result.returncode != 0:
                return {"valid": False, "error": result.stderr}

            data = json.loads(result.stdout)

            video_stream = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
            audio_stream = next((s for s in data["streams"] if s["codec_type"] == "audio"), None)

            format_info = data.get("format", {})

            return {
                "valid": True,
                "duration": float(format_info.get("duration", 0)),
                "size": int(format_info.get("size", 0)),
                "bitrate": int(format_info.get("bit_rate", 0)) if format_info.get("bit_rate") else None,
                "video": {
                    "codec": video_stream.get("codec_name") if video_stream else None,
                    "width": video_stream.get("width") if video_stream else None,
                    "height": video_stream.get("height") if video_stream else None,
                    "fps": eval(video_stream.get("r_frame_rate", "0/1")) if video_stream else None,
                    "pix_fmt": video_stream.get("pix_fmt") if video_stream else None,
                } if video_stream else None,
                "audio": {
                    "codec": audio_stream.get("codec_name") if audio_stream else None,
                    "sample_rate": audio_stream.get("sample_rate") if audio_stream else None,
                    "channels": audio_stream.get("channels") if audio_stream else None,
                } if audio_stream else None,
            }

        except Exception as e:
            return {"valid": False, "error": str(e)}

    def render_both_orientations(
        self,
        scene_graph_path: Path,
        audio_path: Path,
        output_dir: Path,
        composition_id: str = "golden-demo",
        quality: str = "final",
        progress_callback: Callable[[float, str], None] = None,
    ) -> Dict[str, Any]:
        """Render both landscape and portrait orientations"""
        results = {}

        orientations = [
            ("landscape", 2560, 1440, "youtube_2k.mp4"),
            ("portrait", 1440, 2560, "facebook_2k.mp4"),
        ]

        for i, (orientation, width, height, filename) in enumerate(orientations):
            base_progress = i * 0.5

            def orient_progress(p, msg):
                if progress_callback:
                    progress_callback(base_progress + p * 0.5, f"[{orientation}] {msg}")

            job = RenderJob(
                id=f"{composition_id}_{orientation}",
                composition_id=f"{composition_id}-{orientation}",
                orientation=orientation,
                quality=quality,
                width=width,
                height=height,
                fps=30,
                duration_frames=900,  # Would come from scene graph
                scene_graph_path=scene_graph_path,
                audio_path=audio_path,
                output_path=output_dir / filename,
            )

            success = self.render_composition(job, orient_progress)
            results[orientation] = {
                "success": success,
                "output": str(job.output_path) if success else None,
                "error": job.error,
                "validation": self.validate_output(job.output_path) if success else None,
            }

            if not success and progress_callback:
                progress_callback(1.0, f"[{orientation}] Failed: {job.error}")

        return results


def create_renderer(renderer_path: Path = None) -> RemotionRenderer:
    """Factory function to create renderer"""
    return RemotionRenderer(renderer_path=renderer_path)
