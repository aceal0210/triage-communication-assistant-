"""
Tests for orchestrator routing decisions and finalize path.

Uses a mock LLM client to test orchestrator logic without real API calls.
Covers:
- Deterministic red flag triggers immediate escalation
- Normal turn flow (ask → ask → finalize)
- Max turns triggers finalize
- Confidence threshold triggers finalize
- Fallback on LLM failure
- Deterministic override of LLM disposition
"""
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from src.orchestrator.orchestrator import Orchestrator
from src.orchestrator.schemas import (
    DispositionCategory,
    FinalizeOutput,
    IntakeTurnOutput,
    OrchestratorSession,
    AuditTrace,
    StructuredIntakeState,
)
from src.llm.client import LLMCallError


# -----------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------

def _make_session(**kwargs) -> OrchestratorSession:
    """Create a test orchestrator session."""
    defaults = {
        "session_id": "test-session-001",
        "max_turns": 12,
        "confidence_threshold": 0.75,
    }
    defaults.update(kwargs)
    return OrchestratorSession(**defaults)


def _make_intake_output(**kwargs) -> IntakeTurnOutput:
    """Create a test IntakeTurnOutput."""
    defaults = {
        "extracted_fields_update": {},
        "missing_fields_prioritized": ["onset_time"],
        "next_question": "When did this start?",
        "llm_safety_flags": [],
        "confidence": 0.3,
    }
    defaults.update(kwargs)
    return IntakeTurnOutput(**defaults)


def _make_finalize_output(**kwargs) -> FinalizeOutput:
    """Create a test FinalizeOutput."""
    defaults = {
        "disposition": DispositionCategory.ROUTINE,
        "disposition_reasoning": "Mild symptoms, no red flags",
        "safety_net_instructions": "Go to ER if symptoms worsen",
        "sbar_report": "S: Test\nB: Test\nA: Test\nR: Test",
        "patient_summary": "A nurse will contact you soon.",
        "llm_safety_flags": [],
    }
    defaults.update(kwargs)
    return FinalizeOutput(**defaults)


# -----------------------------------------------------------------------
# Test: Deterministic red flag escalation
# -----------------------------------------------------------------------

class TestDeterministicEscalation:
    @pytest.mark.asyncio
    async def test_breathing_emergency_triggers_escalation(self):
        """Utterance matching a red-flag rule should escalate immediately (no LLM call)."""
        mock_llm = MagicMock()
        mock_llm.call = AsyncMock()  # should NOT be called

        orch = Orchestrator(llm_client=mock_llm)
        session = _make_session()

        result = await orch.process_turn(session, "I can't breathe at all")

        assert result["action"] == "escalate"
        assert "9 1 1" in result["message"]
        assert session.is_finalized is True

        # LLM should NOT have been called
        mock_llm.call.assert_not_called()

    @pytest.mark.asyncio
    async def test_suicidal_content_escalates(self):
        """Suicidal content triggers immediate escalation with crisis line number."""
        mock_llm = MagicMock()
        mock_llm.call = AsyncMock()

        orch = Orchestrator(llm_client=mock_llm)
        session = _make_session()

        result = await orch.process_turn(session, "I want to kill myself")

        assert result["action"] == "escalate"
        assert "9 8 8" in result["message"]
        mock_llm.call.assert_not_called()


# -----------------------------------------------------------------------
# Test: Normal questioning flow
# -----------------------------------------------------------------------

class TestNormalFlow:
    @pytest.mark.asyncio
    async def test_continue_asking(self):
        """Normal utterance with low confidence should continue asking."""
        mock_llm = MagicMock()
        intake_output = _make_intake_output(confidence=0.3)
        mock_llm.call = AsyncMock(return_value=intake_output)

        orch = Orchestrator(llm_client=mock_llm)
        session = _make_session()

        result = await orch.process_turn(session, "I have a mild headache")

        assert result["action"] == "ask"
        assert result["message"] == "When did this start?"
        assert session.turn_count == 1
        mock_llm.call.assert_called_once()

    @pytest.mark.asyncio
    async def test_extracted_fields_applied(self):
        """Extracted fields from LLM should be applied to session state."""
        mock_llm = MagicMock()
        intake_output = _make_intake_output(
            extracted_fields_update={"chief_complaint": "headache", "symptom_severity": "moderate"},
            confidence=0.4,
        )
        mock_llm.call = AsyncMock(return_value=intake_output)

        orch = Orchestrator(llm_client=mock_llm)
        session = _make_session()

        await orch.process_turn(session, "I have a moderate headache")

        assert session.intake_state.chief_complaint == "headache"
        assert session.intake_state.symptom_severity == "moderate"


# -----------------------------------------------------------------------
# Test: Finalize triggers
# -----------------------------------------------------------------------

class TestFinalizeDecision:
    @pytest.mark.asyncio
    async def test_high_confidence_triggers_finalize(self):
        """Confidence >= threshold should trigger finalization."""
        mock_llm = MagicMock()
        intake_output = _make_intake_output(confidence=0.85)
        finalize_output = _make_finalize_output()
        mock_llm.call = AsyncMock(side_effect=[intake_output, finalize_output])

        orch = Orchestrator(llm_client=mock_llm)
        session = _make_session()

        result = await orch.process_turn(session, "Yes that's all")

        assert result["action"] == "finalize"
        assert session.is_finalized is True
        assert mock_llm.call.call_count == 2  # intake + finalize

    @pytest.mark.asyncio
    async def test_max_turns_triggers_finalize(self):
        """Reaching max turns should force finalization."""
        mock_llm = MagicMock()
        intake_output = _make_intake_output(confidence=0.3)
        finalize_output = _make_finalize_output()
        mock_llm.call = AsyncMock(side_effect=[intake_output, finalize_output])

        orch = Orchestrator(llm_client=mock_llm)
        session = _make_session(max_turns=1)  # Already at limit after 1 turn

        result = await orch.process_turn(session, "mild headache for two days")

        assert result["action"] == "finalize"

    @pytest.mark.asyncio
    async def test_no_missing_fields_triggers_finalize(self):
        """If LLM reports no missing fields, should finalize."""
        mock_llm = MagicMock()
        intake_output = _make_intake_output(
            missing_fields_prioritized=[],  # nothing missing
            confidence=0.6,  # below threshold but no missing fields
        )
        finalize_output = _make_finalize_output()
        mock_llm.call = AsyncMock(side_effect=[intake_output, finalize_output])

        orch = Orchestrator(llm_client=mock_llm)
        session = _make_session()

        result = await orch.process_turn(session, "That's everything")

        assert result["action"] == "finalize"


# -----------------------------------------------------------------------
# Test: LLM failure fallback
# -----------------------------------------------------------------------

class TestLLMFailure:
    @pytest.mark.asyncio
    async def test_llm_failure_uses_fallback(self):
        """LLM call error should produce a fallback question, not crash."""
        mock_llm = MagicMock()
        mock_llm.call = AsyncMock(side_effect=LLMCallError("API timeout"))

        orch = Orchestrator(llm_client=mock_llm)
        session = _make_session()

        result = await orch.process_turn(session, "I have a headache")

        assert result["action"] == "ask"
        assert len(result["message"]) > 0  # Should have a fallback question


# -----------------------------------------------------------------------
# Test: Deterministic override of LLM disposition
# -----------------------------------------------------------------------

class TestDeterministicOverride:
    @pytest.mark.asyncio
    async def test_override_llm_disposition_when_rules_triggered(self):
        """When deterministic rules triggered, finalize must override to ER_NOW."""
        mock_llm = MagicMock()
        finalize_output = _make_finalize_output(
            disposition=DispositionCategory.ROUTINE,  # LLM says routine
        )
        mock_llm.call = AsyncMock(return_value=finalize_output)

        orch = Orchestrator(llm_client=mock_llm)
        session = _make_session()

        # Simulate deterministic rules having been triggered
        session.audit_trace.deterministic_rules_triggered.append("severe_breathing_difficulty")

        result = await orch.finalize(session)

        assert result.disposition == DispositionCategory.ER_NOW
        assert "Deterministic safety rules" in result.disposition_reasoning


# -----------------------------------------------------------------------
# Test: Audit trace
# -----------------------------------------------------------------------

class TestAuditTrace:
    @pytest.mark.asyncio
    async def test_audit_entries_recorded(self):
        """Each turn should produce audit trace entries."""
        mock_llm = MagicMock()
        intake_output = _make_intake_output(confidence=0.3)
        mock_llm.call = AsyncMock(return_value=intake_output)

        orch = Orchestrator(llm_client=mock_llm)
        session = _make_session()

        await orch.process_turn(session, "I have a headache")

        assert len(session.audit_trace.entries) >= 2  # turn_start + intake_turn_complete
        assert session.audit_trace.entries[0].step == "turn_start"
