"""
Session Storage
Person A: In-memory session management with TTL cleanup
"""
import uuid
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Optional

from src.shared.schemas import SessionState, Message, MessageRole, TriageResult
from src.shared.intake_state import IntakeState

logger = logging.getLogger(__name__)

SESSION_TTL_MINUTES = 60
CLEANUP_INTERVAL_MINUTES = 5


class SessionStorage:
    def __init__(self):
        self._sessions: Dict[str, SessionState] = {}
        self._call_index: Dict[str, str] = {}  # Maps CallSid -> session_id
        self._cleanup_task = None
    
    def start_cleanup(self):
        """Start background cleanup task"""
        if self._cleanup_task is None:
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())
    
    async def _cleanup_loop(self):
        """Periodically remove expired sessions"""
        while True:
            try:
                await asyncio.sleep(CLEANUP_INTERVAL_MINUTES * 60)
                now = datetime.now()
                expired = [sid for sid, sess in self._sessions.items() if sess.expires_at < now]
                for sid in expired:
                    del self._sessions[sid]
                if expired:
                    logger.info(f"Cleaned up {len(expired)} expired sessions")
            except Exception as e:
                logger.error(f"Cleanup error: {e}")
    
    def create_session(self, initial_message: Optional[str] = None) -> SessionState:
        """Create new session"""
        session_id = str(uuid.uuid4())
        now = datetime.now()
        
        session = SessionState(
            session_id=session_id,
            created_at=now,
            updated_at=now,
            expires_at=now + timedelta(minutes=SESSION_TTL_MINUTES),
            intake_state=IntakeState()
        )
        
        if initial_message:
            session.messages.append(Message(
                role=MessageRole.PATIENT,
                content=initial_message,
                timestamp=now
            ))
        
        self._sessions[session_id] = session
        logger.info(f"Created session {session_id}")
        return session
    
    def get_session(self, session_id: str) -> Optional[SessionState]:
        """Retrieve session by ID"""
        session = self._sessions.get(session_id)
        if session and session.expires_at < datetime.now():
            del self._sessions[session_id]
            return None
        return session
    
    def add_message(self, session_id: str, role: MessageRole, content: str):
        """Add message to session"""
        session = self.get_session(session_id)
        if session:
            session.messages.append(Message(
                role=role,
                content=content,
                timestamp=datetime.now()
            ))
            session.updated_at = datetime.now()
    
    def set_triage_result(self, session_id: str, result: TriageResult):
        """Store triage result"""
        session = self.get_session(session_id)
        if session:
            session.triage_result = result
            session.updated_at = datetime.now()
    
    def finalize_session(self, session_id: str):
        """Mark session as finalized"""
        session = self.get_session(session_id)
        if session:
            session.is_finalized = True
            session.updated_at = datetime.now()
    
    def get_or_create_session_for_call(self, call_sid: str) -> SessionState:
        """Get existing session for a call, or create new one"""
        # Check if we already have a session for this call
        if call_sid in self._call_index:
            session_id = self._call_index[call_sid]
            session = self.get_session(session_id)
            if session:
                return session
            # Session expired, remove from index
            del self._call_index[call_sid]
        
        # Create new session
        session = self.create_session()
        session.metadata["call_sid"] = call_sid
        session.metadata["stage"] = "GREET"
        self._call_index[call_sid] = session.session_id
        logger.info(f"Created session {session.session_id} for call {call_sid}")
        return session


# Singleton instance
_storage = None

def get_storage() -> SessionStorage:
    global _storage
    if _storage is None:
        _storage = SessionStorage()
        _storage.start_cleanup()
    return _storage
