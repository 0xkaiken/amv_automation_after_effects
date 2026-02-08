"""
AMV Studio - Flow Engine
Sequence-aware clip matching with motion continuity and shot type alternation.
This is the core innovation of AMV Studio v2.
"""

from typing import Dict, List, Set, Optional, Tuple
from dataclasses import dataclass
from .analyzer import ClipAnalysis
from .marker_reader import Marker
from .instruction_writer import ClipInstruction


# Motion continuity rules: maps exit motion to preferred entry motions
MOTION_CONTINUITY = {
    "zoom_in": ["zoom_in", "static", "fast_zoom_in"],
    "zoom_out": ["zoom_out", "static", "slow_zoom_out", "wide_establishing"],
    "pan_left": ["pan_left", "character_enters_right", "static"],
    "pan_right": ["pan_right", "character_enters_left", "static"],
    "tilt_up": ["tilt_up", "static"],
    "tilt_down": ["tilt_down", "static"],
    "static": [],  # Static is a reset point - any motion is fine
    "character_exits_left": ["character_enters_left", "pan_left", "static"],
    "character_exits_right": ["character_enters_right", "pan_right", "static"],
    "fade_out": ["fade_in", "static"],
}

# Bad transitions to avoid
MOTION_CONFLICTS = {
    "zoom_in": ["zoom_out", "slow_zoom_out"],
    "zoom_out": ["zoom_in", "fast_zoom_in"],
    "pan_left": ["pan_right", "character_enters_left"],
    "pan_right": ["pan_left", "character_enters_right"],
}

# Shot type preferences for alternation
SHOT_TYPE_ORDER = ["wide_establishing", "medium_shot", "close_up", "extreme_close_up"]


@dataclass
class ScoredClip:
    """A clip with its matching score for a marker."""

    clip: ClipAnalysis
    energy_score_diff: float
    continuity_score: float
    shot_type_score: float
    total_score: float


class FlowEngine:
    """
    Sequence-aware clip matching engine.
    Considers motion continuity, shot type alternation, and energy matching.
    """

    def __init__(
        self,
        clips: Dict[str, ClipAnalysis],
        energy_weight: float = 1.0,
        continuity_weight: float = 0.8,
        shot_type_weight: float = 0.5,
        default_clip_duration: float = 2.5,
    ):
        """
        Initialize flow engine.

        Args:
            clips: Dict mapping filename to ClipAnalysis
            energy_weight: Weight for energy matching (default 1.0)
            continuity_weight: Weight for motion continuity (default 0.8)
            shot_type_weight: Weight for shot type alternation (default 0.5)
            default_clip_duration: Default clip duration for timing calculations
        """
        self.clips = clips
        self.energy_weight = energy_weight
        self.continuity_weight = continuity_weight
        self.shot_type_weight = shot_type_weight
        self.default_clip_duration = default_clip_duration

        self.used_clips: Set[str] = set()
        self.sequence: List[ClipInstruction] = []
        self.previous_clip: Optional[ClipAnalysis] = None
        self.recent_shot_types: List[str] = []

    def reset(self):
        """Reset engine state for a new sequence."""
        self.used_clips = set()
        self.sequence = []
        self.previous_clip = None
        self.recent_shot_types = []

    def get_available_clips(self) -> Dict[str, ClipAnalysis]:
        """Get clips that haven't been used yet."""
        return {name: clip for name, clip in self.clips.items() if name not in self.used_clips}

    def score_energy_match(self, clip: ClipAnalysis, target_intensity: int) -> float:
        """
        Score how well clip energy matches target intensity.
        Lower score = better match.

        Args:
            clip: The clip to score
            target_intensity: Target energy level (1-10)

        Returns:
            Score (0 = perfect match, higher = worse)
        """
        return abs(clip.energy_score - target_intensity)

    def score_motion_continuity(self, clip: ClipAnalysis) -> float:
        """
        Score motion continuity with previous clip.
        Higher score = better continuity.

        Args:
            clip: The clip to score

        Returns:
            Score (0-1, higher = better)
        """
        if self.previous_clip is None:
            return 0.5  # Neutral for first clip

        prev_exit = self.previous_clip.exit_motion.lower()
        curr_entry = clip.entry_motion.lower()

        # Check for preferred transitions
        preferred = MOTION_CONTINUITY.get(prev_exit, [])
        if curr_entry in preferred or any(p in curr_entry for p in preferred):
            return 1.0

        # Check for conflicting transitions
        conflicts = MOTION_CONFLICTS.get(prev_exit, [])
        if curr_entry in conflicts or any(c in curr_entry for c in conflicts):
            return 0.0

        # Static is always acceptable
        if curr_entry == "static" or prev_exit == "static":
            return 0.7

        # Neutral case
        return 0.4

    def score_shot_type(self, clip: ClipAnalysis) -> float:
        """
        Score shot type alternation.
        Prefers variety over repetition.

        Args:
            clip: The clip to score

        Returns:
            Score (0-1, higher = better)
        """
        shot_type = clip.shot_type.lower()

        # Check recent shot types (last 3)
        recent = self.recent_shot_types[-3:] if self.recent_shot_types else []

        if not recent:
            return 0.5  # Neutral for first clip

        # Penalize exact repetition
        if recent and shot_type == recent[-1]:
            return 0.2

        # Penalize 3+ consecutive same type
        if len(recent) >= 2 and all(s == shot_type for s in recent[-2:]):
            return 0.0

        # Reward alternation between wide and close
        if recent[-1] in ["wide_establishing", "medium_shot"] and shot_type in [
            "close_up",
            "extreme_close_up",
        ]:
            return 1.0
        if recent[-1] in ["close_up", "extreme_close_up"] and shot_type in [
            "wide_establishing",
            "medium_shot",
        ]:
            return 1.0

        return 0.6  # Neutral variety

    def score_clip(self, clip: ClipAnalysis, target_intensity: int) -> ScoredClip:
        """
        Calculate total score for a clip.

        Args:
            clip: The clip to score
            target_intensity: Target energy level for the marker

        Returns:
            ScoredClip with all scores
        """
        energy_diff = self.score_energy_match(clip, target_intensity)
        continuity = self.score_motion_continuity(clip)
        shot_type = self.score_shot_type(clip)

        # Total score (lower is better for energy, higher is better for others)
        # Normalize energy diff to 0-1 scale (10 max diff -> 0, 0 diff -> 1)
        normalized_energy = 1 - (energy_diff / 10)

        total = (
            normalized_energy * self.energy_weight
            + continuity * self.continuity_weight
            + shot_type * self.shot_type_weight
        ) / (self.energy_weight + self.continuity_weight + self.shot_type_weight)

        return ScoredClip(
            clip=clip,
            energy_score_diff=energy_diff,
            continuity_score=continuity,
            shot_type_score=shot_type,
            total_score=total,
        )

    def select_best_clip(
        self, target_intensity: int, top_n: int = 10
    ) -> Optional[ScoredClip]:
        """
        Select the best available clip for a marker.

        Args:
            target_intensity: Target energy level (1-10)
            top_n: Number of top candidates to consider

        Returns:
            Best ScoredClip or None if no clips available
        """
        available = self.get_available_clips()
        if not available:
            return None

        # Score all available clips
        scored = [
            self.score_clip(clip, target_intensity) for clip in available.values()
        ]

        # Sort by total score (higher is better)
        scored.sort(key=lambda x: x.total_score, reverse=True)

        return scored[0] if scored else None

    def calculate_timeline_start(
        self, marker_time: float, impact_percent: int
    ) -> float:
        """
        Calculate when to start clip on timeline so impact aligns with marker.

        Args:
            marker_time: Time of the beat marker
            impact_percent: Percentage into clip where impact occurs

        Returns:
            Timeline start time for the clip
        """
        offset = self.default_clip_duration * (impact_percent / 100)
        return marker_time - offset

    def generate_flow(
        self, markers: List[Marker], progress_callback=None
    ) -> List[ClipInstruction]:
        """
        Generate a complete clip sequence for all markers.

        Args:
            markers: List of Marker objects
            progress_callback: Optional callback (marker_num, clip_name, score)

        Returns:
            List of ClipInstruction objects
        """
        self.reset()

        for idx, marker in enumerate(markers):
            # Select best clip
            scored = self.select_best_clip(marker.intensity)

            if scored is None:
                if progress_callback:
                    progress_callback(marker.number, None, 0)
                continue

            clip = scored.clip

            # Calculate timing
            timeline_start = self.calculate_timeline_start(
                marker.time, clip.impact_frame_percent
            )

            # Create instruction
            instruction = ClipInstruction(
                marker_number=marker.number,
                marker_time=marker.time,
                clip_name=clip.filename,
                timeline_start_time=timeline_start,
                impact_frame_percent=clip.impact_frame_percent,
                energy_score=clip.energy_score,
                motion_direction=clip.motion_direction,
                vibe=clip.vibe,
                shot_type=clip.shot_type,
                entry_motion=clip.entry_motion,
                exit_motion=clip.exit_motion,
            )

            # Update state
            self.sequence.append(instruction)
            self.used_clips.add(clip.filename)
            self.previous_clip = clip
            self.recent_shot_types.append(clip.shot_type)

            if progress_callback:
                progress_callback(marker.number, clip.filename, scored.total_score)

        return self.sequence

    def get_continuity_report(self) -> List[dict]:
        """
        Generate a report on motion continuity throughout the sequence.

        Returns:
            List of dicts with transition info
        """
        report = []
        for i in range(1, len(self.sequence)):
            prev = self.sequence[i - 1]
            curr = self.sequence[i]

            prev_clip = self.clips.get(prev.clip_name)
            curr_clip = self.clips.get(curr.clip_name)

            if prev_clip and curr_clip:
                is_smooth = self._is_smooth_transition(
                    prev_clip.exit_motion, curr_clip.entry_motion
                )
                report.append(
                    {
                        "from_marker": prev.marker_number,
                        "to_marker": curr.marker_number,
                        "from_clip": prev.clip_name,
                        "to_clip": curr.clip_name,
                        "exit_motion": prev_clip.exit_motion,
                        "entry_motion": curr_clip.entry_motion,
                        "smooth": is_smooth,
                    }
                )

        return report

    def _is_smooth_transition(self, exit_motion: str, entry_motion: str) -> bool:
        """Check if transition is smooth."""
        exit_lower = exit_motion.lower()
        entry_lower = entry_motion.lower()

        # Check for conflicts
        conflicts = MOTION_CONFLICTS.get(exit_lower, [])
        if entry_lower in conflicts:
            return False

        # Check for preferred
        preferred = MOTION_CONTINUITY.get(exit_lower, [])
        if entry_lower in preferred or entry_lower == "static":
            return True

        return True  # Default to smooth if not explicitly conflicting
