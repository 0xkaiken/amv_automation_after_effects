"""
AMV Studio - Logger Utility
Provides structured logging for the application.
"""

import logging
from datetime import datetime
from typing import Optional, Callable
import streamlit as st


class StreamlitLogger:
    """Logger that outputs to both console and Streamlit."""

    def __init__(self, name: str = "amv_studio"):
        self.name = name
        self.logs: list[dict] = []
        self._callback: Optional[Callable] = None

    def set_callback(self, callback: Callable):
        """Set a callback function to be called on each log entry."""
        self._callback = callback

    def _log(self, level: str, message: str, emoji: str = ""):
        """Internal logging method."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = {
            "timestamp": timestamp,
            "level": level,
            "message": message,
            "emoji": emoji,
        }
        self.logs.append(entry)

        # Console output
        print(f"[{timestamp}] {emoji} {message}")

        # Callback for UI updates
        if self._callback:
            self._callback(entry)

    def info(self, message: str):
        """Log info message."""
        self._log("INFO", message, "ℹ️")

    def success(self, message: str):
        """Log success message."""
        self._log("SUCCESS", message, "✅")

    def warning(self, message: str):
        """Log warning message."""
        self._log("WARNING", message, "⚠️")

    def error(self, message: str):
        """Log error message."""
        self._log("ERROR", message, "❌")

    def progress(self, message: str):
        """Log progress message."""
        self._log("PROGRESS", message, "🔄")

    def clip(self, clip_name: str, energy: float, motion: str):
        """Log clip analysis result."""
        self._log("CLIP", f"{clip_name} | Energy: {energy} | Motion: {motion}", "🎬")

    def marker(self, marker_num: int, clip_name: str, time: float):
        """Log marker assignment."""
        self._log("MARKER", f"M#{marker_num} → {clip_name} @ {time:.2f}s", "📍")

    def clear(self):
        """Clear all logs."""
        self.logs = []

    def get_logs(self) -> list[dict]:
        """Get all log entries."""
        return self.logs

    def format_log_entry(self, entry: dict) -> str:
        """Format a log entry for display."""
        return f"[{entry['timestamp']}] {entry['emoji']} {entry['message']}"


# Global logger instance
logger = StreamlitLogger()
