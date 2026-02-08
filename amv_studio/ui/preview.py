"""
AMV Studio - Preview Component
Flow sequence preview with continuity visualization.
"""

import streamlit as st
from typing import List, Optional
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.instruction_writer import ClipInstruction


def get_motion_icon(motion: str) -> str:
    """Get emoji icon for motion direction."""
    motion_lower = motion.lower() if motion else ""
    icons = {
        "zoom_in": "🔍→",
        "zoom_out": "←🔍",
        "fast_zoom_in": "⚡🔍→",
        "slow_zoom_out": "🔍←",
        "pan_left": "⬅️",
        "pan_right": "➡️",
        "tilt_up": "⬆️",
        "tilt_down": "⬇️",
        "static": "⏺️",
        "character_enters_left": "🚶⬅️",
        "character_enters_right": "➡️🚶",
        "character_exits_left": "⬅️🚶",
        "character_exits_right": "🚶➡️",
    }
    for key, icon in icons.items():
        if key in motion_lower:
            return icon
    return "○"


def get_shot_type_icon(shot_type: str) -> str:
    """Get emoji icon for shot type."""
    shot_lower = shot_type.lower() if shot_type else ""
    icons = {
        "wide_establishing": "🌅",
        "medium_shot": "👤",
        "close_up": "👁️",
        "extreme_close_up": "🔬",
    }
    for key, icon in icons.items():
        if key in shot_lower:
            return icon
    return "📷"


def get_energy_bar(energy: float) -> str:
    """Create a visual energy bar."""
    filled = int(energy)
    empty = 10 - filled
    return "█" * filled + "░" * empty


def render_flow_preview(
    instructions: List[ClipInstruction],
    continuity_report: List[dict] = None,
    show_details: bool = True,
):
    """
    Render the flow sequence preview.

    Args:
        instructions: List of ClipInstruction objects
        continuity_report: Optional list of transition info
        show_details: Whether to show detailed info
    """
    if not instructions:
        st.info("Generate a flow to see the preview")
        return

    st.subheader(f"Flow Preview ({len(instructions)} clips)")

    # Summary stats
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        avg_energy = sum(i.energy_score for i in instructions) / len(instructions)
        st.metric("Avg Energy", f"{avg_energy:.1f}")
    with col2:
        high_energy = sum(1 for i in instructions if i.energy_score >= 8)
        st.metric("High Energy", high_energy)
    with col3:
        if continuity_report:
            smooth = sum(1 for r in continuity_report if r.get("smooth", False))
            st.metric("Smooth Transitions", f"{smooth}/{len(continuity_report)}")
        else:
            st.metric("Smooth Transitions", "-")
    with col4:
        shot_types = set(i.shot_type for i in instructions)
        st.metric("Shot Variety", len(shot_types))

    st.divider()

    # Build continuity lookup
    continuity_lookup = {}
    if continuity_report:
        for r in continuity_report:
            continuity_lookup[r["to_marker"]] = r

    # Flow display
    flow_container = st.container(height=400)
    with flow_container:
        for idx, inst in enumerate(instructions):
            # Check continuity with previous
            is_smooth = True
            transition_info = ""
            if inst.marker_number in continuity_lookup:
                report = continuity_lookup[inst.marker_number]
                is_smooth = report.get("smooth", True)
                if not is_smooth:
                    transition_info = f"⚠️ {report['exit_motion']} → {report['entry_motion']}"

            # Build display line
            motion_icon = get_motion_icon(inst.motion_direction)
            shot_icon = get_shot_type_icon(inst.shot_type)
            energy_bar = get_energy_bar(inst.energy_score)

            # Continuity indicator
            if idx > 0:
                if is_smooth:
                    cont_indicator = "━┓"
                else:
                    cont_indicator = "╳┓"
            else:
                cont_indicator = "  "

            if show_details:
                line = (
                    f"M#{inst.marker_number:3d} → {inst.clip_name:15s} "
                    f"{motion_icon} {shot_icon} E:{inst.energy_score:.1f} "
                    f"[{energy_bar}] {cont_indicator}"
                )
            else:
                line = f"M#{inst.marker_number:3d} → {inst.clip_name} {motion_icon}"

            if not is_smooth and transition_info:
                st.text(line)
                st.caption(f"     {transition_info}")
            else:
                st.text(line)


def render_clip_table(instructions: List[ClipInstruction]):
    """Render instructions as a data table."""
    if not instructions:
        return

    data = []
    for inst in instructions:
        data.append(
            {
                "Marker": inst.marker_number,
                "Time": f"{inst.marker_time:.2f}s",
                "Clip": inst.clip_name,
                "Start": f"{inst.timeline_start_time:.2f}s",
                "Energy": inst.energy_score,
                "Motion": inst.motion_direction,
                "Shot": inst.shot_type,
                "Vibe": inst.vibe,
            }
        )

    st.dataframe(data, use_container_width=True, hide_index=True)


def render_continuity_warnings(continuity_report: List[dict]):
    """Render warnings for non-smooth transitions."""
    if not continuity_report:
        return

    warnings = [r for r in continuity_report if not r.get("smooth", True)]

    if not warnings:
        st.success("All transitions are smooth!")
        return

    st.warning(f"{len(warnings)} non-smooth transitions detected")

    with st.expander("View transition warnings"):
        for w in warnings:
            st.text(
                f"M#{w['from_marker']} → M#{w['to_marker']}: "
                f"{w['exit_motion']} → {w['entry_motion']}"
            )
