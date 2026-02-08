"""
AMV Studio - Sidebar Component
Settings panel with API key, folder selection, and preferences.
"""

import streamlit as st
from pathlib import Path


def render_sidebar():
    """Render the sidebar with settings and configuration."""

    with st.sidebar:
        st.title("Settings")
        st.divider()

        # API Key Section
        st.subheader("API Configuration")
        api_key = st.text_input(
            "Gemini API Key",
            type="password",
            key="api_key",
            help="Your Gemini API key for clip analysis",
        )

        if api_key:
            st.success("API key configured")
        else:
            st.warning("Enter API key to enable analysis")

        st.divider()

        # Folder Selection
        st.subheader("Folders")

        _project_root = str(Path(__file__).resolve().parent.parent.parent)
        default_clips = str(Path(_project_root) / "CLEAN_CLIPS")
        default_output = _project_root

        clips_folder = st.text_input(
            "Clips Folder",
            value=default_clips,
            key="clips_folder",
            help="Folder containing video clips to analyze",
        )

        output_folder = st.text_input(
            "Output Folder",
            value=default_output,
            key="output_folder",
            help="Folder for output JSON files",
        )

        # Validate folders
        if clips_folder:
            if Path(clips_folder).exists():
                video_extensions = ["mp4", "mov", "avi", "mkv", "wmv", "webm", "m4v", "flv", "mpeg", "mpg"]
                clip_count = 0
                folder = Path(clips_folder)
                for ext in video_extensions:
                    # Windows filesystem is case-insensitive, so only use lowercase
                    clip_count += len(list(folder.glob(f"*.{ext}")))
                st.caption(f"Found {clip_count} video files")
            else:
                st.error("Clips folder not found")

        st.divider()

        # Flow Engine Settings
        st.subheader("Flow Engine")

        energy_weight = st.slider(
            "Energy Weight",
            min_value=0.0,
            max_value=2.0,
            value=1.0,
            step=0.1,
            key="energy_weight",
            help="How strongly to match clip energy to marker intensity",
        )

        continuity_weight = st.slider(
            "Continuity Weight",
            min_value=0.0,
            max_value=2.0,
            value=0.8,
            step=0.1,
            key="continuity_weight",
            help="How strongly to prefer smooth motion transitions",
        )

        shot_type_weight = st.slider(
            "Shot Type Weight",
            min_value=0.0,
            max_value=2.0,
            value=0.5,
            step=0.1,
            key="shot_type_weight",
            help="How strongly to prefer shot type alternation",
        )

        st.divider()

        # Project Name
        st.subheader("Project")

        # Get project name from session state (auto-populated from markers)
        default_project = st.session_state.get("project_name", "")

        project_name = st.text_input(
            "Project Name",
            value=default_project,
            key="project_name_input",
            help="Used for output filenames (auto-detected from markers)",
        )

        if project_name:
            st.caption(f"Outputs: {project_name}_clips.json, {project_name}_instructions.json")

        st.divider()

        # About
        st.caption("AMV Studio v2.0")
        st.caption("Flow Engine with Motion Continuity")

    return {
        "api_key": api_key,
        "clips_folder": clips_folder,
        "output_folder": output_folder,
        "energy_weight": energy_weight,
        "continuity_weight": continuity_weight,
        "shot_type_weight": shot_type_weight,
        "project_name": project_name,
    }
