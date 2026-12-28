"""Shared stop flag set by the SIGTERM/SIGINT handlers."""

import threading


class StopRequested(RuntimeError):
    """Raised when work stops because the stop flag is set."""


stop_requested = threading.Event()
