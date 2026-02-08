"""
AMV Studio - Unified App with Flow Engine
A modern web UI for AMV editing workflow with sequence-aware clip matching.
"""

import streamlit as st
import os
import sys
from pathlib import Path
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.analyzer import ClipAnalyzer, ClipAnalysis
from core.flow_engine import FlowEngine
from core.marker_reader import load_markers, filter_markers, get_marker_summary, get_project_name
from core.instruction_writer import write_instructions, ClipInstruction
from ui.sidebar import render_sidebar
from ui.progress import create_log_callback
from ui.preview import render_flow_preview, render_clip_table, render_continuity_warnings

# Page config
st.set_page_config(
    page_title="AMV Studio",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS
st.markdown(
    """
    <style>
    .stProgress > div > div > div > div {
        background-color: #00ff88;
    }
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        margin-bottom: 1rem;
    }
    .step-button {
        width: 100%;
        padding: 1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def initialize_session_state():
    """Initialize session state variables."""
    defaults = {
        "analyzed_clips": {},
        "markers": [],
        "instructions": [],
        "continuity_report": [],
        "logs": [],
        "step": 1,
        "analysis_complete": False,
        "markers_loaded": False,
        "flow_generated": False,
        "project_name": "",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def add_log(message: str, emoji: str = "ℹ️"):
    """Add a log entry to session state."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    log_entry = f"[{timestamp}] {emoji} {message}"
    st.session_state.logs.append(log_entry)


def run_analysis(settings: dict):
    """Run clip analysis step."""
    if not settings["api_key"]:
        st.error("Please enter your Gemini API key in the sidebar")
        return

    clips_folder = settings["clips_folder"]
    if not Path(clips_folder).exists():
        st.error(f"Clips folder not found: {clips_folder}")
        return

    # Create analyzer
    analyzer = ClipAnalyzer(settings["api_key"])

    # Determine output filename based on project name
    project_name = settings.get("project_name", "")
    if project_name:
        output_filename = f"{project_name}_clips.json"
    else:
        output_filename = "synced_clips_gemini.json"

    # Load existing analysis if available
    output_json = Path(settings["output_folder"]) / output_filename
    if output_json.exists():
        existing = analyzer.load_from_json(str(output_json))
        add_log(f"Loaded {len(existing)} existing analyses", "📂")

    # Setup progress tracking
    progress_bar = st.progress(0, text="Starting analysis...")
    log_placeholder = st.empty()

    def progress_callback(stage: str, message: str, progress: float = 0.0):
        emoji = "🔄" if stage == "analyzing" else "✅" if stage == "complete" else "ℹ️"
        add_log(message, emoji)
        with log_placeholder.container():
            st.text("\n".join(st.session_state.logs[-20:]))
        if progress > 0:
            progress_bar.progress(progress, text=message)

        # Save incrementally after each completed clip
        if stage == "complete":
            analyzer.save_to_json(str(output_json))
            st.session_state.analyzed_clips = {
                name: clip.to_dict() for name, clip in analyzer.analyzed_clips.items()
            }

    # Run analysis
    try:
        add_log("Starting clip analysis...", "🚀")
        clips = analyzer.analyze_folder(
            clips_folder,
            progress_callback=progress_callback,
            skip_existing=True,
        )

        # Final save
        analyzer.save_to_json(str(output_json))
        add_log(f"Saved analysis to {output_json.name}", "💾")

        # Update session state
        st.session_state.analyzed_clips = {
            name: clip.to_dict() for name, clip in clips.items()
        }
        st.session_state.analysis_complete = True

        progress_bar.progress(1.0, text=f"Analysis complete! {len(clips)} clips analyzed.")
        st.success(f"Analyzed {len(clips)} clips successfully!")

    except Exception as e:
        add_log(f"Error: {str(e)}", "❌")
        st.error(f"Analysis failed: {str(e)}")
        # Progress is already saved incrementally, so user can resume with "Load Existing"
        if analyzer.analyzed_clips:
            st.info(f"Progress saved: {len(analyzer.analyzed_clips)} clips. Use 'Load Existing' to resume.")


def load_markers_step(settings: dict):
    """Load markers from JSON file."""
    output_folder = Path(settings["output_folder"])

    # Look for marker files - prefer project-named ones, fallback to ae_markers.json
    marker_files = list(output_folder.glob("*_markers.json"))
    legacy_file = output_folder / "ae_markers.json"

    if marker_files:
        # Use the most recently modified project-named markers file
        markers_file = max(marker_files, key=lambda f: f.stat().st_mtime)
    elif legacy_file.exists():
        markers_file = legacy_file
    else:
        st.error("No markers file found in output folder")
        st.info("Export markers from After Effects first using export_markers.jsx")
        return

    try:
        markers, metadata = load_markers(str(markers_file))
        add_log(f"Loaded {len(markers)} markers from {markers_file.name}", "📂")

        # Auto-detect project name from metadata
        detected_project = get_project_name(metadata)
        if detected_project and not st.session_state.get("project_name"):
            st.session_state.project_name = detected_project
            add_log(f"Auto-detected project: {detected_project}", "📋")

        # Show marker summary
        summary = get_marker_summary(markers)
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Markers", summary["count"])
        with col2:
            st.metric("Duration", f"{summary['duration']:.1f}s")
        with col3:
            st.metric("High Intensity", summary["high_intensity_count"])

        # Marker range selection
        st.subheader("Select Marker Range")
        col1, col2 = st.columns(2)
        with col1:
            start_marker = st.number_input(
                "Start Marker",
                min_value=1,
                max_value=len(markers),
                value=1,
                key="start_marker",
            )
        with col2:
            end_marker = st.number_input(
                "End Marker",
                min_value=1,
                max_value=len(markers),
                value=len(markers),
                key="end_marker",
            )

        if st.button("Confirm Marker Selection", type="primary"):
            selected = filter_markers(markers, start_marker, end_marker)
            st.session_state.markers = selected
            st.session_state.markers_loaded = True
            add_log(f"Selected {len(selected)} markers (#{start_marker} to #{end_marker})", "✅")
            st.success(f"Loaded {len(selected)} markers")
            st.rerun()

    except Exception as e:
        add_log(f"Error loading markers: {str(e)}", "❌")
        st.error(f"Failed to load markers: {str(e)}")


def generate_flow_step(settings: dict):
    """Generate flow with sequence-aware matching."""
    if not st.session_state.analyzed_clips:
        st.error("No analyzed clips available. Run analysis first.")
        return

    if not st.session_state.markers:
        st.error("No markers loaded. Import markers first.")
        return

    # Convert analyzed clips back to ClipAnalysis objects
    clips = {}
    for name, data in st.session_state.analyzed_clips.items():
        clips[name] = ClipAnalysis(
            filename=name,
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

    # Create flow engine
    engine = FlowEngine(
        clips=clips,
        energy_weight=settings["energy_weight"],
        continuity_weight=settings["continuity_weight"],
        shot_type_weight=settings["shot_type_weight"],
    )

    # Progress tracking
    progress_bar = st.progress(0, text="Generating flow...")
    total_markers = len(st.session_state.markers)
    progress_counter = {"current": 0}  # Mutable counter for progress tracking

    def progress_callback(marker_num: int, clip_name: str, score: float):
        progress_counter["current"] += 1
        idx = progress_counter["current"]
        # Clamp progress to valid range [0.0, 1.0]
        progress = min(idx / total_markers, 1.0)
        if clip_name:
            add_log(f"M#{marker_num} → {clip_name} (score: {score:.2f})", "📍")
        else:
            add_log(f"M#{marker_num} - no clip available", "⚠️")
        progress_bar.progress(progress, text=f"Processing marker {idx}/{total_markers}")

    try:
        add_log("Starting flow generation...", "🌊")

        # Generate flow
        instructions = engine.generate_flow(
            st.session_state.markers,
            progress_callback=progress_callback,
        )

        # Get continuity report
        continuity_report = engine.get_continuity_report()

        # Update session state
        st.session_state.instructions = instructions
        st.session_state.continuity_report = continuity_report
        st.session_state.flow_generated = True

        progress_bar.progress(1.0, text=f"Flow complete! {len(instructions)} clips assigned.")
        add_log(f"Flow generation complete: {len(instructions)} clips", "✅")

        # Show continuity summary
        smooth_count = sum(1 for r in continuity_report if r.get("smooth", False))
        if continuity_report:
            st.info(f"Motion continuity: {smooth_count}/{len(continuity_report)} smooth transitions")

        st.success(f"Generated flow with {len(instructions)} clips!")
        st.rerun()

    except Exception as e:
        add_log(f"Error generating flow: {str(e)}", "❌")
        st.error(f"Flow generation failed: {str(e)}")


def export_to_ae(settings: dict):
    """Export instructions to JSON for After Effects."""
    if not st.session_state.instructions:
        st.error("No flow generated. Generate flow first.")
        return

    # Determine output filename based on project name
    project_name = settings.get("project_name", "")
    if project_name:
        output_filename = f"{project_name}_instructions.json"
    else:
        output_filename = "ae_instructions.json"

    output_path = Path(settings["output_folder"]) / output_filename

    try:
        # Convert to ClipInstruction objects
        instructions = []
        for inst in st.session_state.instructions:
            instructions.append(
                ClipInstruction(
                    marker_number=inst.marker_number,
                    marker_time=inst.marker_time,
                    clip_name=inst.clip_name,
                    timeline_start_time=inst.timeline_start_time,
                    impact_frame_percent=inst.impact_frame_percent,
                    energy_score=inst.energy_score,
                    motion_direction=inst.motion_direction,
                    vibe=inst.vibe,
                    shot_type=inst.shot_type,
                    entry_motion=inst.entry_motion,
                    exit_motion=inst.exit_motion,
                )
            )

        # Write to file
        write_instructions(
            instructions,
            str(output_path),
            metadata={
                "flow_engine_version": "2.0",
                "energy_weight": settings["energy_weight"],
                "continuity_weight": settings["continuity_weight"],
                "shot_type_weight": settings["shot_type_weight"],
            },
        )

        add_log(f"Exported to {output_path}", "💾")
        st.success(f"Exported {len(instructions)} instructions to {output_path}")
        st.info("Run apply_automation.jsx in After Effects to apply the flow")

    except Exception as e:
        add_log(f"Export error: {str(e)}", "❌")
        st.error(f"Export failed: {str(e)}")


def main():
    """Main app entry point."""
    initialize_session_state()

    # Header
    st.markdown('<p class="main-header">🎬 AMV STUDIO</p>', unsafe_allow_html=True)

    # Render sidebar and get settings
    settings = render_sidebar()

    # Main content area
    st.divider()

    # Three-step workflow buttons
    col1, col2, col3 = st.columns(3)

    with col1:
        st.subheader("1. Analyze Clips")
        if st.session_state.analysis_complete:
            st.success(f"✓ {len(st.session_state.analyzed_clips)} clips")
        if st.button("Analyze Clips", key="btn_analyze", use_container_width=True):
            st.session_state.step = 1

    with col2:
        st.subheader("2. Import Markers")
        if st.session_state.markers_loaded:
            st.success(f"✓ {len(st.session_state.markers)} markers")
        if st.button("Import Markers", key="btn_markers", use_container_width=True):
            st.session_state.step = 2

    with col3:
        st.subheader("3. Generate Flow")
        if st.session_state.flow_generated:
            st.success(f"✓ {len(st.session_state.instructions)} clips")
        if st.button("Generate Flow", key="btn_flow", use_container_width=True):
            st.session_state.step = 3

    st.divider()

    # Step-specific content
    if st.session_state.step == 1:
        st.header("Step 1: Analyze Clips")
        st.markdown("Analyze video clips using Gemini 2.5 Flash AI to extract motion, energy, and shot type data.")

        # Show existing analysis if available
        if st.session_state.analyzed_clips:
            st.info(f"Found {len(st.session_state.analyzed_clips)} previously analyzed clips")
            with st.expander("View analyzed clips"):
                for name, data in list(st.session_state.analyzed_clips.items())[:10]:
                    st.text(f"{name}: E={data.get('energy_score', 'N/A')} | {data.get('shot_type', 'N/A')}")
                if len(st.session_state.analyzed_clips) > 10:
                    st.caption(f"... and {len(st.session_state.analyzed_clips) - 10} more")

        col1, col2, col3 = st.columns(3)
        with col1:
            start_clicked = st.button(
                "Start Analysis",
                type="primary",
                use_container_width=True,
            )
        with col2:
            load_clicked = st.button("Load Existing", use_container_width=True)
        with col3:
            clear_clicked = st.button("Clear & Reset", use_container_width=True)
            if clear_clicked:
                st.session_state.analyzed_clips = {}
                st.session_state.analysis_complete = False
                st.session_state.markers = []
                st.session_state.markers_loaded = False
                st.session_state.instructions = []
                st.session_state.flow_generated = False
                add_log("Cleared all analysis data", "🗑️")
                st.rerun()

        st.caption("Progress is saved after each clip. Use 'Clear & Reset' when switching folders.")

        if start_clicked:
            run_analysis(settings)

        if load_clicked:
            output_folder = Path(settings["output_folder"])
            project_name = settings.get("project_name", "")

            # Try project-named file first, then fallback to legacy name
            if project_name:
                output_json = output_folder / f"{project_name}_clips.json"
            else:
                output_json = None

            # Fallback: look for any *_clips.json or legacy synced_clips_gemini.json
            if not output_json or not output_json.exists():
                clip_files = list(output_folder.glob("*_clips.json"))
                legacy_file = output_folder / "synced_clips_gemini.json"
                if clip_files:
                    output_json = max(clip_files, key=lambda f: f.stat().st_mtime)
                elif legacy_file.exists():
                    output_json = legacy_file
                else:
                    output_json = None

            if output_json and output_json.exists():
                analyzer = ClipAnalyzer(settings.get("api_key", ""))
                clips = analyzer.load_from_json(str(output_json))
                st.session_state.analyzed_clips = {
                    name: clip.to_dict() for name, clip in clips.items()
                }
                st.session_state.analysis_complete = True
                add_log(f"Loaded {len(clips)} clips from {output_json.name}", "📂")
                st.success(f"Loaded {len(clips)} analyzed clips")
                st.rerun()
            else:
                st.error("No existing analysis found")

    elif st.session_state.step == 2:
        st.header("Step 2: Import Markers")
        st.markdown("Load beat markers exported from After Effects ({project}_markers.json)")
        load_markers_step(settings)

    elif st.session_state.step == 3:
        st.header("Step 3: Generate Flow")
        st.markdown("Create sequence-aware clip assignments with motion continuity")

        # Requirements check
        ready = True
        if not st.session_state.analyzed_clips:
            st.warning("No analyzed clips available")
            ready = False
        else:
            st.success(f"✓ {len(st.session_state.analyzed_clips)} clips ready")

        if not st.session_state.markers:
            st.warning("No markers loaded")
            ready = False
        else:
            st.success(f"✓ {len(st.session_state.markers)} markers ready")

        if ready:
            if st.button("Generate Flow", type="primary", use_container_width=True):
                generate_flow_step(settings)

    st.divider()

    # Live Log Section
    st.subheader("Live Log")
    log_container = st.container(height=200)
    with log_container:
        if st.session_state.logs:
            st.text("\n".join(st.session_state.logs[-30:]))
        else:
            st.caption("Logs will appear here...")

    # Flow Preview Section (if flow generated)
    if st.session_state.flow_generated and st.session_state.instructions:
        st.divider()
        st.header("Flow Preview")

        # Preview tabs
        tab1, tab2, tab3 = st.tabs(["Visual Flow", "Data Table", "Continuity Report"])

        with tab1:
            render_flow_preview(
                st.session_state.instructions,
                st.session_state.continuity_report,
            )

        with tab2:
            render_clip_table(st.session_state.instructions)

        with tab3:
            render_continuity_warnings(st.session_state.continuity_report)

        # Export button
        st.divider()
        if st.button("Export to After Effects", type="primary", use_container_width=True):
            export_to_ae(settings)


if __name__ == "__main__":
    main()
