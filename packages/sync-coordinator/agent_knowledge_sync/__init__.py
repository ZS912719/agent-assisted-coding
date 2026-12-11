"""Decoupled synchronization coordinator bridging local receipts to GitHub collaboration."""

from .coordinator import HUMAN_SYNC_DECISIONS, SyncCoordinator
from .store import BACKOFF_SCHEDULE_SECONDS, DEFAULT_MAX_ATTEMPTS, SyncQueueStore, atomic_write_json

__version__ = "1.0.0"

__all__ = [
    "BACKOFF_SCHEDULE_SECONDS",
    "DEFAULT_MAX_ATTEMPTS",
    "HUMAN_SYNC_DECISIONS",
    "SyncCoordinator",
    "SyncQueueStore",
    "atomic_write_json",
]
