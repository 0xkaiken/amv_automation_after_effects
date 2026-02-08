"""
AMV Studio - Clip Analyzer
Analyzes video clips using Gemini 2.5 Flash API.
Enhanced with shot type, entry/exit motion for flow engine.
"""

import google.generativeai as genai
import json
import os
import re
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass


@dataclass
class ClipAnalysis:
    """Analyzed clip data structure."""

    filename: str
    motion_direction: str
    motion_speed: str
    action_type: str
    energy_score: float
    impact_frame_percent: int
    vibe: str
    visual_weight: str
    shot_type: str = "medium_shot"
    entry_motion: str = "static"
    exit_motion: str = "static"

    def to_dict(self) -> dict:
        return {
            "motion_direction": self.motion_direction,
            "motion_speed": self.motion_speed,
            "action_type": self.action_type,
            "energy_score": self.energy_score,
            "impact_frame_percent": self.impact_frame_percent,
            "vibe": self.vibe,
            "visual_weight": self.visual_weight,
            "shot_type": self.shot_type,
            "entry_motion": self.entry_motion,
            "exit_motion": self.exit_motion,
        }


# Configuration
MODEL_NAME = "gemini-2.5-flash"
POLL_INTERVAL = 2
DEFAULT_CLIP_DURATION = 2.5

# Enhanced analysis prompt with shot type and entry/exit motion
ANALYSIS_PROMPT = """You are an Elite AMV Director & Professional Editor specialized in high-energy rhythmic synchronization.

Analyze this anime clip with frame-by-frame precision for AMV synchronization. Your analysis will be used to map clips to specific beat markers.

CRITICAL ANALYSIS REQUIREMENTS:

1. IMPACT_FRAME_PERCENT (0-100): This is CRUCIAL for sync calculations.
   - Locate the EXACT frame where the visual peak/impact occurs
   - This is the frame where the action hits hardest (sword impact, explosion, punch landing)
   - DO NOT default to 0 or 100 unless the entire clip is truly uniform
   - Example: A 2-second clip at 30fps = 60 frames. If impact is at frame 24, impact_frame_percent = 40

2. ENERGY_SCORE (1-10, use decimals like 8.5):
   - 9.0-10.0: Maximum intensity drops (explosions, heavy impacts, climactic moments)
   - 8.0-8.9: High energy action (fast combat, dramatic reveals)
   - 6.0-7.9: Medium energy (character movement, dialogue with emotion)
   - 4.0-5.9: Low-medium (walking, environmental shots)
   - 1.0-3.9: Stillness, build-ups, atmospheric shots

3. MOTION_DIRECTION: Be specific for continuity planning
   - camera_movement: fast_zoom_in, slow_zoom_out, pan_left, pan_right, tilt_up, tilt_down
   - subject_motion: character_enters_left, character_exits_right, chaotic_rotation, shaky_static
   - transition_types: whip_pan, match_cut_ready, speed_ramp_in, speed_ramp_out

4. MOTION_SPEED: Describe the energy curve
   - accelerating, decelerating, constant_fast, constant_slow, abrupt_stop, slow_build

5. ACTION_TYPE: Precise categorization
   - Combat: sword_slash, sword_clash, punch_impact, kick_landing, block_parry, dodge_roll
   - Energy: energy_blast, aura_burst, transformation_sequence, power_up
   - Character: eye_close_up, reaction_shot, scream_shout, determined_expression
   - Impact: heavy_impact, ground_shatter, explosion, debris_scatter
   - Movement: falling, jumping, landing, running, sliding

6. VIBE: Specific emotional categories for thematic grouping
   - High Intensity: high_octane_aggression, bloodlust, fierce_anticipation, determined_rage
   - Medium: tension_building, dramatic_reveal, heroic_resolve
   - Low: stillness, mysterious, melancholic, ethereal, contemplative

7. VISUAL_WEIGHT: light/medium/heavy - How much screen space the action occupies

8. SHOT_TYPE: Frame composition classification
   - wide_establishing: Full scene view, multiple characters or environment focus
   - medium_shot: Character from waist up, balanced framing
   - close_up: Face or important detail fills most of frame
   - extreme_close_up: Eyes, weapon tip, very tight framing

9. ENTRY_MOTION: How the clip STARTS (first few frames)
   - zoom_in, zoom_out, pan_left, pan_right, tilt_up, tilt_down, static
   - character_enters_left, character_enters_right, fade_in

10. EXIT_MOTION: How the clip ENDS (last few frames)
    - zoom_in, zoom_out, pan_left, pan_right, tilt_up, tilt_down, static
    - character_exits_left, character_exits_right, fade_out

Return ONLY JSON:
{
  "motion_direction": "specific_camera_or_subject_motion",
  "motion_speed": "energy_curve_description",
  "action_type": "precise_action_category",
  "energy_score": 8.5,
  "impact_frame_percent": 45,
  "vibe": "specific_emotional_category",
  "visual_weight": "light/medium/heavy",
  "shot_type": "wide_establishing/medium_shot/close_up/extreme_close_up",
  "entry_motion": "how_clip_starts",
  "exit_motion": "how_clip_ends"
}"""


class ClipAnalyzer:
    """Handles video clip analysis using Gemini API."""

    def __init__(self, api_key: str):
        """Initialize analyzer with API key."""
        self.api_key = api_key
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(MODEL_NAME)
        self.analyzed_clips: Dict[str, ClipAnalysis] = {}

    def wait_for_file_active(self, file_obj, timeout: int = 300):
        """Poll file state until it becomes 'ACTIVE'."""
        start_time = time.time()

        while file_obj.state.name != "ACTIVE":
            if time.time() - start_time > timeout:
                raise TimeoutError(f"File processing timeout after {timeout}s")
            time.sleep(POLL_INTERVAL)
            file_obj = genai.get_file(file_obj.name)

        return file_obj

    def extract_json_from_response(self, response_text: str) -> dict:
        """Extract JSON from Gemini response."""
        text = response_text.strip()

        # Remove markdown code block markers
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            if end > start:
                text = text[start:end].strip()
        elif "```" in text:
            start = text.find("```") + 3
            end = text.find("```", start)
            if end > start:
                text = text[start:end].strip()

        result = json.loads(text)
        if isinstance(result, list):
            result = result[0] if result else {}
        return result

    def analyze_clip(
        self, video_path: str, progress_callback: Optional[Callable] = None
    ) -> Optional[ClipAnalysis]:
        """
        Analyze a single video clip.

        Args:
            video_path: Path to video file
            progress_callback: Optional callback for progress updates

        Returns:
            ClipAnalysis object or None if failed
        """
        filename = Path(video_path).name

        try:
            # Upload file
            if progress_callback:
                progress_callback("upload", f"Uploading {filename}...")

            video_file = genai.upload_file(path=video_path)

            # Wait for processing
            if progress_callback:
                progress_callback("process", f"Processing {filename}...")

            video_file = self.wait_for_file_active(video_file)

            # Analyze
            if progress_callback:
                progress_callback("analyze", f"Analyzing {filename}...")

            response = self.model.generate_content([ANALYSIS_PROMPT, video_file])
            data = self.extract_json_from_response(response.text)

            # Clean up uploaded file
            try:
                genai.delete_file(video_file.name)
            except Exception:
                pass

            # Create ClipAnalysis object
            analysis = ClipAnalysis(
                filename=filename,
                motion_direction=data.get("motion_direction", "static"),
                motion_speed=data.get("motion_speed", "constant"),
                action_type=data.get("action_type", "unknown"),
                energy_score=float(data.get("energy_score", 5.0)),
                impact_frame_percent=int(data.get("impact_frame_percent", 50)),
                vibe=data.get("vibe", "neutral"),
                visual_weight=data.get("visual_weight", "medium"),
                shot_type=data.get("shot_type", "medium_shot"),
                entry_motion=data.get("entry_motion", "static"),
                exit_motion=data.get("exit_motion", "static"),
            )

            self.analyzed_clips[filename] = analysis
            return analysis

        except Exception as e:
            if progress_callback:
                progress_callback("error", f"Error analyzing {filename}: {str(e)}")
            return None

    def analyze_folder(
        self,
        folder_path: str,
        progress_callback: Optional[Callable] = None,
        skip_existing: bool = True,
    ) -> Dict[str, ClipAnalysis]:
        """
        Analyze all video clips in a folder.

        Args:
            folder_path: Path to folder containing clips
            progress_callback: Optional callback (stage, message, progress_pct)
            skip_existing: Skip already analyzed clips

        Returns:
            Dict mapping filename to ClipAnalysis
        """
        folder = Path(folder_path)
        if not folder.exists():
            raise FileNotFoundError(f"Folder not found: {folder_path}")

        # Get video files - support common video formats
        video_files = []
        video_extensions = [
            "*.mp4", "*.mov", "*.avi", "*.mkv", "*.wmv",
            "*.webm", "*.m4v", "*.flv", "*.mpeg", "*.mpg",
            "*.MP4", "*.MOV", "*.AVI", "*.MKV", "*.WMV",
            "*.WEBM", "*.M4V", "*.FLV", "*.MPEG", "*.MPG",
        ]
        for ext in video_extensions:
            video_files.extend(folder.glob(ext))

        video_files.sort(key=lambda x: x.name)
        total = len(video_files)

        if progress_callback:
            progress_callback("start", f"Found {total} clips to analyze", 0)

        for idx, video_path in enumerate(video_files, 1):
            filename = video_path.name

            # Skip if already analyzed
            if skip_existing and filename in self.analyzed_clips:
                if progress_callback:
                    progress_callback(
                        "skip", f"Skipping {filename} (already analyzed)", idx / total
                    )
                continue

            # Analyze
            if progress_callback:
                progress_callback(
                    "analyzing", f"[{idx}/{total}] {filename}", (idx - 1) / total
                )

            analysis = self.analyze_clip(str(video_path), progress_callback)

            if analysis and progress_callback:
                progress_callback(
                    "complete",
                    f"✓ {filename} | E:{analysis.energy_score} | {analysis.shot_type}",
                    idx / total,
                )

        return self.analyzed_clips

    def save_to_json(self, output_path: str) -> str:
        """Save analyzed clips to JSON file."""
        data = {
            "clips": {name: clip.to_dict() for name, clip in self.analyzed_clips.items()},
            "metadata": {
                "model": MODEL_NAME,
                "total_clips": len(self.analyzed_clips),
                "analyzed_at": datetime.now().isoformat(),
                "version": "2.0",
            },
        }

        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        return str(path)

    def load_from_json(self, input_path: str) -> Dict[str, ClipAnalysis]:
        """Load previously analyzed clips from JSON."""
        path = Path(input_path)
        if not path.exists():
            return {}

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        clips_data = data.get("clips", {})
        for name, clip_dict in clips_data.items():
            self.analyzed_clips[name] = ClipAnalysis(
                filename=name,
                motion_direction=clip_dict.get("motion_direction", "static"),
                motion_speed=clip_dict.get("motion_speed", "constant"),
                action_type=clip_dict.get("action_type", "unknown"),
                energy_score=float(clip_dict.get("energy_score", 5.0)),
                impact_frame_percent=int(clip_dict.get("impact_frame_percent", 50)),
                vibe=clip_dict.get("vibe", "neutral"),
                visual_weight=clip_dict.get("visual_weight", "medium"),
                shot_type=clip_dict.get("shot_type", "medium_shot"),
                entry_motion=clip_dict.get("entry_motion", "static"),
                exit_motion=clip_dict.get("exit_motion", "static"),
            )

        return self.analyzed_clips
