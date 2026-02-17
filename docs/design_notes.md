# Design Notes — Multi-Agent Orchestration Architecture

## Overview

This document captures the key design decisions, tradeoffs, and latency tactics
for the multi-agent triage orchestration system.

## Architecture Decisions

### 1. "Agents" are Logical Stages, Not Separate Services

Each "agent" (Intake, Safety, Clinical Reasoning, SBAR Generator) is a Python
function that constructs a specific system prompt and processes the response.
There are no separate processes, no message queues, no agent frameworks. This
keeps latency low and the system debuggable.

**Tradeoff:** Less flexibility for independent scaling of agents. Acceptable for
MVP because all agents share the same LLM and the bottleneck is the API call,
not local compute.

### 2. One LLM Call Per Turn During Questioning (Mode 1)

During live questioning, a single combined prompt handles:
- Extracting structured clinical data from the caller's latest utterance
- Identifying missing fields and prioritizing them
- Generating the next question
- Lightweight safety scanning

This satisfies the latency constraint: only one round-trip to DeepSeek per user
turn. The prompt is carefully designed to produce all outputs in a single JSON
response.

**Tradeoff:** The LLM does safety checks with less focus than a dedicated safety
agent. Mitigated by the deterministic red-flag engine that always runs first.

### 3. Deterministic Safety Rules Always Win

A pattern-matching engine (`src/safety/red_flags.py`) runs BEFORE any LLM call.
It checks both the raw caller utterance and the accumulated structured state.

If triggered:
- Immediate escalation script is delivered to the caller
- No LLM call is made for that turn
- Session is marked as finalized
- Background SBAR generation runs for the audit trail

This is the most important safety guarantee. The LLM safety agent is additive
(can raise additional flags) but can never override a deterministic escalation.

**Tradeoff:** Regex-based rules have limited coverage. The rule set is
intentionally small and conservative — it catches the highest-acuity patterns
(breathing difficulty, chest pain, stroke, bleeding, unconsciousness, suicidal
ideation). Subtler clinical presentations are handled by the LLM.

### 4. Finalization is 1 LLM Call (Not 2)

The spec allowed 1–2 calls during finalization. We chose 1 call with a combined
prompt that produces disposition + reasoning + SBAR + patient summary in one
JSON response. Two concurrent calls were considered but:

- The second call would need the first call's disposition to generate an accurate SBAR
- The combined prompt produces SBAR quality that is good enough for handoff
- One call keeps finalization fast (~2-3s vs ~4-5s)

**Tradeoff:** Slightly less specialized SBAR quality vs. a dedicated SBAR agent.
Acceptable because the SBAR is a handoff note, not a diagnostic report.

### 5. Structured Outputs via Pydantic Validation

Every LLM response is validated against a Pydantic v2 schema. The flow is:

1. Raw text → extract JSON → parse → validate
2. If invalid → single repair call with schema definition
3. If still invalid → safe default (conservative fallback)

The repair prompt includes the full JSON schema so the LLM can self-correct.
This catches ~90% of malformed outputs.

### 6. Storage Abstraction

`StorageInterface` defines the contract for session storage. The MVP uses
`InMemoryOrchestratorStorage` — a dict-backed store with TTL cleanup.

Switching to Redis requires implementing the same 5 methods. No other code
changes needed.

### 7. Extending, Not Rewriting

The new orchestrator lives in `src/orchestrator/` and `src/safety/`. The existing
`src/twilio/routes.py` was modified only in the DYNAMIC stage handler. The
scripted intake flow (NAME → AGE → SEX → CHIEF_COMPLAINT) is untouched.

The existing `src/llm/deepseek_client.py` is preserved for backward compatibility
with the REST API path. The new `src/llm/client.py` is used only by the
orchestrator.

## Latency Tactics

| Tactic | Impact |
|--------|--------|
| One LLM call per turn | ~2s per turn instead of ~4-6s |
| Deterministic rules skip LLM | 0ms for emergency escalation |
| Background SBAR generation | TwiML response returned before report generation |
| Low `max_tokens` (500 for turns, 800 for finalize) | Faster LLM responses |
| `temperature=0.3` | More deterministic, faster sampling |
| Repair uses `temperature=0.1` | Maximizes chance of valid JSON on retry |

## Security & Privacy

- Session data is in-memory only — lost on server restart (intentional for PHI)
- Audit trace fields are redacted/truncated before logging
- No PII in log messages (correlation IDs only)
- API keys are environment-sourced, not hardcoded

## Known Limitations / TODOs

1. **No persistent storage** — in-memory only. Add Redis adapter for production.
2. **Rule coverage** — deterministic rules cover ~7 high-acuity patterns. Production
   needs more rules + clinical review.
3. **No Twilio signature validation** — webhook endpoints accept any POST. Add
   `X-Twilio-Signature` verification for production.
4. **Single-language** — English only. Add language detection + i18n for production.
5. **No rate limiting** — add per-IP and per-session rate limits.
6. **Concurrent finalize** — currently 1 call. Could add parallel SBAR generation
   if quality needs improvement.
7. **Mock LLM** — the mock in `simulate_calls.py` is simplistic. Consider a more
   realistic mock that varies responses by scenario content.
