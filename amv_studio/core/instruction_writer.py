"""
AMV Studio - Instruction Writer
Generates AE instructions JSON for apply_automation.jsx
"""

import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any
from dataclasses import dataclass


@dataclass
class ClipInstruction:
    """Represents a single clip placement instruction."""

    marker_number: int
    marker_time: float
    clip_name: str
    timeline_start_time: float
    impact_frame_percent: int
    energy_score: float
    motion_direction: str
    vibe: str
    shot_type: str = "medium_shot"
    entry_motion: str = "static"
    exit_motion: str = "static"

    def to_dict(self) -> dict:
        return {
            "marker_number": self.marker_number,
            "marker_time": self.marker_time,
            "clip_name": self.clip_name,
            "timeline_start_time": round(self.timeline_start_time, 3),
            "impact_frame_percent": self.impact_frame_percent,
            "clip_energy_score": self.energy_score,
            "motion_direction": self.motion_direction,
            "clip_vibe": self.vibe,
            "shot_type": self.shot_type,
            "entry_motion": self.entry_motion,
            "exit_motion": self.exit_motion,
        }


def write_instructions(
    instructions: List[ClipInstruction],
    output_path: str,
    metadata: Dict[str, Any] = None,
) -> str:
    """
    Write clip placement instructions to JSON file.

    Args:
        instructions: List of ClipInstruction objects
        output_path: Path to write ae_instructions.json
        metadata: Optional metadata to include

    Returns:
        Path to written file
    """
    output_data = {
        "instructions": [inst.to_dict() for inst in instructions],
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "generator": "AMV Studio Flow Engine",
            "total_instructions": len(instructions),
            "version": "2.0",
            **(metadata or {}),
        },
    }

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    return str(path)


def preview_instructions(instructions: List[ClipInstruction], limit: int = 10) -> str:
    """
    Generate a human-readable preview of instructions.

    Args:
        instructions: List of ClipInstruction objects
        limit: Max number of instructions to show

    Returns:
        Formatted string preview
    """
    lines = []
    lines.append(f"📋 Flow Preview ({len(instructions)} clips)")
    lines.append("=" * 50)

    for inst in instructions[:limit]:
        motion_icon = get_motion_icon(inst.motion_direction)
        lines.append(
            f"M#{inst.marker_number:3d} → {inst.clip_name:15s} "
            f"{motion_icon} E:{inst.energy_score:.1f}"
        )

    if len(instructions) > limit:
        lines.append(f"... and {len(instructions) - limit} more")

    return "\n".join(lines)


def get_motion_icon(motion: str) -> str:
    """Get emoji icon for motion direction."""
    icons = {
        "zoom_in": "🔍→",
        "zoom_out": "←🔍",
        "pan_left": "←",
        "pan_right": "→",
        "tilt_up": "↑",
        "tilt_down": "↓",
        "static": "●",
        "fast_zoom_in": "⚡🔍→",
        "slow_zoom_out": "🔍←",
    }
    for key, icon in icons.items():
        if key in motion.lower():
            return icon
    return "○"
