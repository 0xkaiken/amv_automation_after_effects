"""
AMV Studio - Progress Display Component
Live logging and progress tracking for the UI.
"""

import streamlit as st
from datetime import datetime
from typing import List, Optional


class ProgressDisplay:
    """Manages progress display in the Streamlit UI."""

    def __init__(self):
        """Initialize progress display."""
        self.logs: List[dict] = []
        self.current_progress: float = 0.0
        self.current_status: str = ""

    def add_log(self, message: str, level: str = "info", emoji: str = ""):
        """Add a log entry."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = {
            "timestamp": timestamp,
            "level": level,
            "message": message,
            "emoji": emoji or self._get_emoji(level),
        }
        self.logs.append(entry)

    def _get_emoji(self, level: str) -> str:
        """Get emoji for log level."""
        emojis = {
            "info": "ℹ️",
            "success": "✅",
            "warning": "⚠️",
            "error": "❌",
            "progress": "🔄",
            "clip": "🎬",
            "marker": "📍",
        }
        return emojis.get(level, "•")

    def clear(self):
        """Clear all logs."""
        self.logs = []
        self.current_progress = 0.0
        self.current_status = ""

    def get_formatted_logs(self, limit: int = 50) -> str:
        """Get formatted log string for display."""
        recent = self.logs[-limit:] if len(self.logs) > limit else self.logs
        lines = []
        for entry in recent:
            lines.append(
                f"[{entry['timestamp']}] {entry['emoji']} {entry['message']}"
            )
        return "\n".join(lines)


def render_progress_section(
    progress_pct: float = 0.0,
    status_text: str = "",
    logs: List[str] = None,
):
    """
    Render the progress section with live log display.

    Args:
        progress_pct: Progress percentage (0.0 to 1.0)
        status_text: Current status message
        logs: List of log lines to display
    """
    st.subheader("Live Log")

    # Progress bar
    if progress_pct > 0:
        st.progress(progress_pct, text=status_text)
    elif status_text:
        st.info(status_text)

    # Log display
    log_container = st.container(height=300)
    with log_container:
        if logs:
            for log in logs[-50:]:  # Show last 50 logs
                st.text(log)
        else:
            st.caption("Logs will appear here...")


def create_log_callback(log_placeholder, progress_bar, logs_list: list):
    """
    Create a callback function for logging during operations.

    Args:
        log_placeholder: Streamlit placeholder for logs
        progress_bar: Streamlit progress bar
        logs_list: List to accumulate log entries

    Returns:
        Callback function
    """

    def callback(stage: str, message: str, progress: float = 0.0):
        timestamp = datetime.now().strftime("%H:%M:%S")

        # Determine emoji
        emojis = {
            "start": "🚀",
            "upload": "📤",
            "process": "⏳",
            "analyze": "🤖",
            "analyzing": "🔄",
            "complete": "✅",
            "skip": "⏭️",
            "error": "❌",
            "marker": "📍",
            "flow": "🌊",
        }
        emoji = emojis.get(stage, "•")

        # Add to log
        log_entry = f"[{timestamp}] {emoji} {message}"
        logs_list.append(log_entry)

        # Update UI
        with log_placeholder:
            st.text("\n".join(logs_list[-30:]))

        if progress > 0:
            progress_bar.progress(progress, text=message)

    return callback
