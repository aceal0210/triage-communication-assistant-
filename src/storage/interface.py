"""
Storage Interface

Abstract base class for session storage.
Allows swapping between in-memory (MVP) and Redis (future) implementations.
"""
from __future__ import annotations

import abc
from typing import Optional

from src.orchestrator.schemas import OrchestratorSession


class StorageInterface(abc.ABC):
    """Abstract interface for orchestrator session persistence."""

    @abc.abstractmethod
    def save_session(self, session: OrchestratorSession) -> None:
        """Persist an orchestrator session."""
        ...

    @abc.abstractmethod
    def load_session(self, session_id: str) -> Optional[OrchestratorSession]:
        """Load an orchestrator session by ID. Returns None if not found / expired."""
        ...

    @abc.abstractmethod
    def load_session_by_call(self, call_sid: str) -> Optional[OrchestratorSession]:
        """Load an orchestrator session by Twilio CallSid."""
        ...

    @abc.abstractmethod
    def delete_session(self, session_id: str) -> None:
        """Remove a session."""
        ...

    @abc.abstractmethod
    def create_session(self, call_sid: str | None = None) -> OrchestratorSession:
        """Create a new orchestrator session and persist it."""
        ...
