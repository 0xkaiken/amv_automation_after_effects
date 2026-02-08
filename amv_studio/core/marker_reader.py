"""
AMV Studio - Marker Reader
Reads and parses After Effects marker JSON files.
"""

import json
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass


@dataclass
class Marker:
    """Represents a single beat marker."""

    number: int
    time: float
    intensity: int
    duration: float = 1.0
    comment: str = ""

    def to_dict(self) -> dict:
        return {
            "marker_number": self.number,
            "time": self.time,
            "intensity": self.intensity,
            "duration": self.duration,
            "comment": self.comment,
        }


def load_markers(filepath: str) -> tuple[List[Marker], dict]:
    """
    Load beat markers from JSON file exported from After Effects.

    Args:
        filepath: Path to ae_markers.json

    Returns:
        Tuple of (list of Marker objects, metadata dict)
    """
    path = Path(filepath)

    if not path.exists():
        raise FileNotFoundError(f"Markers file not found: {filepath}")

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    raw_markers = data.get("markers", [])
    metadata = data.get("metadata", {})

    markers = []
    for idx, m in enumerate(raw_markers, 1):
        # Extract time - support multiple field names
        time = 0.0
        if "start_time" in m:
            time = float(m["start_time"])
        elif "time" in m:
            time = float(m["time"])
        elif "timestamp" in m:
            time = float(m["timestamp"])

        # Extract intensity - derive from duration if not present
        intensity = 5
        if "intensity" in m:
            intensity = int(m["intensity"])
        elif "duration" in m:
            duration = float(m.get("duration", 1.0))
            if duration < 0.5:
                intensity = 10
            elif duration < 0.8:
                intensity = 8
            elif duration < 1.0:
                intensity = 6
            else:
                intensity = 4
        else:
            # Default pattern based on marker position
            if idx % 8 == 0:
                intensity = 10
            elif idx % 4 == 0:
                intensity = 7
            else:
                intensity = 5

        marker = Marker(
            number=idx,
            time=time,
            intensity=intensity,
            duration=float(m.get("duration", 1.0)),
            comment=m.get("comment", ""),
        )
        markers.append(marker)

    return markers, metadata


def filter_markers(
    markers: List[Marker], start_number: int = 1, end_number: Optional[int] = None
) -> List[Marker]:
    """
    Filter markers by number range.

    Args:
        markers: List of all markers
        start_number: First marker number to include (1-indexed)
        end_number: Last marker number to include (optional)

    Returns:
        Filtered list of markers
    """
    if end_number is None:
        end_number = len(markers)

    return [m for m in markers if start_number <= m.number <= end_number]


def get_marker_summary(markers: List[Marker]) -> dict:
    """
    Get summary statistics for markers.

    Returns:
        Dict with count, time range, intensity distribution
    """
    if not markers:
        return {"count": 0}

    intensities = [m.intensity for m in markers]

    return {
        "count": len(markers),
        "time_start": markers[0].time,
        "time_end": markers[-1].time,
        "duration": markers[-1].time - markers[0].time,
        "avg_intensity": sum(intensities) / len(intensities),
        "max_intensity": max(intensities),
        "min_intensity": min(intensities),
        "high_intensity_count": sum(1 for i in intensities if i >= 8),
    }


def get_project_name(metadata: dict) -> str:
    """
    Extract project name from markers metadata.

    Args:
        metadata: Metadata dict from load_markers()

    Returns:
        Project name string, or empty string if not found
    """
    # Try project_name first (set by export_markers.jsx)
    if "project_name" in metadata:
        return metadata["project_name"]
    # Fallback to comp_name
    if "comp_name" in metadata:
        return metadata["comp_name"]
    return ""
