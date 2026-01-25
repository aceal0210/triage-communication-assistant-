"""
DeepSeek Client - Triage Reasoning LLM
Person A: Structured triage decision-making via DeepSeek
"""
import logging
import json
import re
from typing import cast
from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam
from tenacity import retry, stop_after_attempt, wait_exponential

from LLM_a.config import DEEPSEEK_BASE_URL, DEEPSEEK_API_KEY, DEEPSEEK_MODEL, LLM_TIMEOUT
from shared.schemas import TriageResult, DispositionType

logger = logging.getLogger(__name__)


class DeepSeekClient:
    def __init__(self):
        self.client = AsyncOpenAI(
            base_url=DEEPSEEK_BASE_URL,
            api_key=DEEPSEEK_API_KEY,
            timeout=LLM_TIMEOUT
        )
        self.model = DEEPSEEK_MODEL
        logger.info(f"DeepSeekClient initialized: base_url={self.client.base_url}, model={self.model}")
    
    def _flatten_conversation(self, messages: list) -> str:
        """Flatten conversation into single-line prompt for completions API"""
        lines = []
        for msg in messages:
            role = msg.get("role", "").upper()
            content = msg.get("content", "").strip().replace("\n", " ")
            lines.append(f"{role}: {content}")
        return " | ".join(lines)

    def _build_guided_prompt(self, messages: list) -> str:
        """Build a guided prompt that teaches desired conversation flow."""
        flow_instructions = (
            "You are a medical triage intake assistant. Follow a short, safe flow to collect info: "
            "1) chief complaint, 2) onset/duration, 3) severity (mild/moderate/severe or 1-10), "
            "4) associated symptoms, 5) red flags, 6) demographics (name, age, sex) only if needed. "
            "Ask ONE concise question at a time. Avoid repeating a question that was already answered. "
            "If the user answers out of order, accept it and move to the next missing item. "
            "For symptom investigation, ask targeted follow-ups (location, quality, severity, triggers, associated symptoms) instead of generic 'anything else' loops. "
            "When you have enough information to provide a triage recommendation, respond ONLY with a single-line JSON object in this schema: "
            "{\"type\":\"final\",\"disposition\":\"SAFE|PCP|URGENT|EMERGENCY\",\"confidence\":0-1," \
            "\"symptoms\":[{\"name\":\"...\",\"severity\":\"mild|moderate|severe|unknown\",\"notes\":\"...\"}]," \
            "\"red_flags\":[],\"reasoning\":[],\"patient_summary\":\"...\",\"clinician_summary\":\"...\"}. "
            "Otherwise respond ONLY with: QUESTION: <your single short question>."
        )

        recent_messages = messages[-12:] if len(messages) > 12 else messages
        conversation_flat = self._flatten_conversation(recent_messages)
        return f"{flow_instructions}\nConversation: {conversation_flat}\nASSISTANT:"

    def _detect_topic(self, text: str) -> str | None:
        """Detect which intake topic a question is asking about."""
        q = text.lower()
        if "name" in q:
            return "name"
        if "old are you" in q or "age" in q:
            return "age"
        if "sex" in q or "gender" in q:
            return "sex"
        if any(key in q for key in ["bring you", "chief complaint", "what's wrong", "what is wrong", "problem", "symptom"]):
            return "complaint"
        if "how long" in q or "duration" in q:
            return "duration"
        if "severity" in q or "scale" in q:
            return "severity"
        return None

    def _topic_question(self, topic: str) -> str:
        """Return a standard question for a given intake topic."""
        return {
            "name": "May I have your name?",
            "age": "How old are you?",
            "sex": "What is your sex?",
            "complaint": "What brings you in today?",
            "duration": "How long have you been experiencing these symptoms?",
            "severity": "How severe is it on a scale from 1 to 10?",
        }[topic]

    def _normalize_question(self, text: str) -> str:
        return re.sub(r"\s+", " ", text.strip().lower())

    def _next_question_from_history(self, messages: list) -> str:
        """Pick the next intake question based on what was already answered."""
        answered: set[str] = set()
        pending_topic: str | None = None

        for msg in messages:
            role = msg.get("role", "").lower()
            content = msg.get("content", "")

            if role == "assistant":
                topic = self._detect_topic(content)
                if topic:
                    pending_topic = topic
            elif role in ("user", "patient"):
                if pending_topic:
                    answered.add(pending_topic)
                    pending_topic = None

        for topic in ["name", "age", "sex", "complaint", "duration", "severity"]:
            if topic not in answered:
                return self._topic_question(topic)

        return "Please describe the main symptom in more detail (location, severity, associated symptoms)."

    def _avoid_repetition(self, messages: list, next_question: str) -> str:
        """Prevent repeating already-answered or identical questions."""
        asked: set[str] = set()
        answered: set[str] = set()
        last_assistant_q = ""
        pending_topic: str | None = None

        for msg in messages:
            role = msg.get("role", "").lower()
            content = msg.get("content", "")

            if role == "assistant":
                last_assistant_q = content
                topic = self._detect_topic(content)
                if topic:
                    asked.add(topic)
                    pending_topic = topic
            elif role in ("user", "patient"):
                if pending_topic:
                    answered.add(pending_topic)
                    pending_topic = None

        normalized_next = self._normalize_question(next_question)
        if last_assistant_q and normalized_next == self._normalize_question(last_assistant_q):
            normalized_next = ""

        next_topic = self._detect_topic(next_question)
        if next_topic and next_topic in answered:
            normalized_next = ""

        if normalized_next:
            return next_question

        for topic in ["name", "age", "sex", "complaint", "duration", "severity"]:
            if topic not in answered:
                return self._topic_question(topic)

        return self._targeted_followup(messages)

    def _targeted_followup(self, messages: list) -> str:
        """Return a targeted follow-up based on the complaint context."""
        convo = " ".join([m.get("content", "") for m in messages if m.get("role") in ("user", "patient")]).lower()

        if "chest" in convo and "pain" in convo:
            return "Where exactly is the chest pain, and does it radiate to your arm, jaw, or back?"
        if "headache" in convo:
            return "How severe is the headache, and do you have vision changes, weakness, or numbness?"
        if "cough" in convo or "fever" in convo:
            return "Do you have shortness of breath, and what is your current temperature if known?"
        if "abdominal" in convo or "stomach" in convo or "belly" in convo:
            return "Where is the abdominal pain, and is it constant or comes and goes?"

        return "Can you describe the main symptom in more detail (location, severity, and what makes it better or worse)?"

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def get_triage_decision(self, conversation_history: list) -> TriageResult:
        """Analyze conversation and return triage decision"""
        try:
            # Build guided prompt (DeepSeek completions works best with natural text continuation)
            recent_messages = conversation_history[-12:] if len(conversation_history) > 12 else conversation_history
            full_prompt = self._build_guided_prompt(recent_messages)
            
            logger.info(f"[LLM] Calling DeepSeek completions API with {len(recent_messages)} messages")
            logger.debug(f"[LLM] Prompt (last 150 chars): ...{full_prompt[-150:]}")
            
            # Call completions API (NOT chat.completions)
            try:
                response = await self.client.completions.create(
                    model=self.model,
                    prompt=full_prompt,
                    max_tokens=150,  # Reduced for single question
                    temperature=0.7,
                    stop=[" | PATIENT:", " | USER:", "\n"]  # Stop at next turn or newline
                )
                
                content = response.choices[0].text
                logger.info(f"[LLM] Response received: {len(content) if content else 0} chars: '{content[:100] if content else ''}'")
                
            except Exception as api_error:
                logger.error(f"[LLM] DeepSeek API call failed: {api_error}")
                logger.error(f"[LLM] Error type: {type(api_error).__name__}")
                if hasattr(api_error, 'response'):
                    logger.error(f"[LLM] Status code: {getattr(api_error.response, 'status_code', 'N/A')}")  # type: ignore
                    logger.error(f"[LLM] Response body: {getattr(api_error.response, 'text', 'N/A')}")  # type: ignore
                raise
            
            if content is None or content.strip() == "":
                logger.warning("DeepSeek returned empty response - using fallback")
                fallback_q = self._next_question_from_history(recent_messages)
                
                return TriageResult(
                    triage_disposition=DispositionType.HUMAN_REVIEW,
                    confidence=0.7,
                    stop_intake=False,
                    next_question=fallback_q,
                    red_flags=[],
                    rationale_bullets=["Empty LLM response - continuing with fallback question"]
                )
            
            content = content.strip()
            logger.info(f"[LLM] Response: {content[:200]}")
            
            # DeepSeek completions API returns natural text continuation or a JSON final output
            raw = content.strip()

            if raw.lstrip().startswith("{"):
                payload = None
                try:
                    payload = json.loads(raw)
                except Exception:
                    try:
                        start = raw.find("{")
                        end = raw.rfind("}")
                        if start != -1 and end != -1 and end > start:
                            payload = json.loads(raw[start : end + 1])
                    except Exception:
                        payload = None

                if isinstance(payload, dict) and payload.get("type") == "final":
                    disp = str(payload.get("disposition", "HUMAN_REVIEW")).upper()
                    disposition = DispositionType[disp] if disp in DispositionType.__members__ else DispositionType.HUMAN_REVIEW
                    confidence = float(payload.get("confidence", 0.7))
                    confidence = max(0.0, min(1.0, confidence))
                    symptoms = payload.get("symptoms") or []
                    red_flags = payload.get("red_flags") or []
                    reasoning = payload.get("reasoning") or []
                    patient_summary = payload.get("patient_summary")
                    clinician_summary = payload.get("clinician_summary")

                    logger.info("[LLM] Parsed final JSON triage output")
                    return TriageResult(
                        triage_disposition=disposition,
                        confidence=confidence,
                        stop_intake=True,
                        next_question=None,
                        red_flags=red_flags,
                        rationale_bullets=reasoning,
                        symptoms=symptoms,
                        patient_summary=patient_summary,
                        clinician_summary=clinician_summary
                    )

                logger.warning("[LLM] Unparseable JSON output - continuing with fallback question")
                fallback_q = self._next_question_from_history(recent_messages)
                return TriageResult(
                    triage_disposition=DispositionType.HUMAN_REVIEW,
                    confidence=0.5,
                    stop_intake=False,
                    next_question=fallback_q,
                    red_flags=[],
                    rationale_bullets=[],
                    symptoms=[],
                    patient_summary=None,
                    clinician_summary=None
                )

            if raw.lower().startswith("question:"):
                next_question = raw.split(":", 1)[1].strip()
                normalized = next_question.lower()
                if "anything else" in normalized or "anything else" in normalized:
                    next_question = self._targeted_followup(conversation_history)
                next_question = self._avoid_repetition(conversation_history, next_question)
                logger.info(f"[LLM] Parsed question: {next_question[:120]}")
                return TriageResult(
                    triage_disposition=DispositionType.HUMAN_REVIEW,
                    confidence=0.75,
                    stop_intake=False,
                    next_question=next_question,
                    red_flags=[],
                    rationale_bullets=["LLM-guided conversation"]
                )

            # Try to parse final JSON output
            json_text = None
            match = re.search(r"\{.*\}", raw)
            if match:
                json_text = match.group(0)

            if json_text:
                try:
                    payload = json.loads(json_text)
                except Exception:
                    payload = None
            else:
                payload = None

            if isinstance(payload, dict) and payload.get("type") == "final":
                disp = str(payload.get("disposition", "HUMAN_REVIEW")).upper()
                disposition = DispositionType[disp] if disp in DispositionType.__members__ else DispositionType.HUMAN_REVIEW
                confidence = float(payload.get("confidence", 0.7))
                confidence = max(0.0, min(1.0, confidence))
                symptoms = payload.get("symptoms") or []
                red_flags = payload.get("red_flags") or []
                reasoning = payload.get("reasoning") or []
                patient_summary = payload.get("patient_summary")
                clinician_summary = payload.get("clinician_summary")

                logger.info("[LLM] Parsed final JSON triage output")
                return TriageResult(
                    triage_disposition=disposition,
                    confidence=confidence,
                    stop_intake=True,
                    next_question=None,
                    red_flags=red_flags,
                    rationale_bullets=reasoning,
                    symptoms=symptoms,
                    patient_summary=patient_summary,
                    clinician_summary=clinician_summary
                )

            # Fallback: treat as question text
            next_question = raw
            normalized = next_question.lower()
            if "anything else" in normalized:
                next_question = self._targeted_followup(conversation_history)
            next_question = self._avoid_repetition(conversation_history, next_question)
            logger.info(f"[LLM] Fallback question: {next_question[:120]}")
            return TriageResult(
                triage_disposition=DispositionType.HUMAN_REVIEW,
                confidence=0.75,
                stop_intake=False,
                next_question=next_question,
                red_flags=[],
                rationale_bullets=["LLM-guided conversation (fallback)"]
            )
            
        except Exception as e:
            error_details = str(e)
            # Try to extract status code and response body from exception
            try:
                if hasattr(e, 'response'):
                    status = getattr(e.response, 'status_code', 'unknown')  # type: ignore
                    body = getattr(e.response, 'text', str(e.response))  # type: ignore
                    error_details = f"Status {status}: {body}"
            except:
                pass
            
            logger.error(f"DeepSeek error: {type(e).__name__}: {error_details}", exc_info=True)
            print(f"\n=== DEEPSEEK ERROR ===")
            print(f"Type: {type(e).__name__}")
            print(f"Details: {error_details}")
            print(f"Model: {self.model}")
            print(f"Base URL: {self.client.base_url}")
            print(f"======================\n")
            # Don't stop intake on errors - keep conversation going with fallback
            return TriageResult(
                triage_disposition=DispositionType.HUMAN_REVIEW,
                confidence=0.6,
                stop_intake=False,
                next_question=self._next_question_from_history(conversation_history),
                red_flags=[],
                rationale_bullets=[f"LLM error recovered - continuing intake"]
            )
    
    async def generate_summary(self, patient_profile) -> TriageResult:
        """Generate final triage summary based on patient profile"""
        try:
            # Build simple prompt from profile data
            profile_text = f"Name: {patient_profile.name}, Age: {patient_profile.age}, Sex: {patient_profile.sex}, Chief Complaint: {patient_profile.chief_complaint}, Duration: {patient_profile.duration}, Severity: {patient_profile.severity}"
            
            prompt = f"""You are a triage AI assistant. Based on this patient profile, determine disposition and provide rationale.
Profile: {profile_text}
Red flags present: {patient_profile.red_flags}

Respond with JSON:
{{
  "disposition": "EMERGENCY|URGENT|PCP|SELF_CARE",
  "confidence": 0.0-1.0,
  "red_flags": ["array of red flags"],
  "rationale": ["clinical reasoning points"]
}}"""
            
            logger.info(f"Generating summary for: {patient_profile.name}")
            
            response = await self.client.completions.create(
                model=self.model,
                prompt=prompt,
                max_tokens=300,
                temperature=0.3
            )
            
            content = response.choices[0].text
            if content:
                content = content.strip()
            else:
                content = ""
            
            # Parse JSON
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            data = json.loads(content)
            
            return TriageResult(
                triage_disposition=DispositionType[data.get("disposition", "HUMAN_REVIEW")],
                confidence=float(data.get("confidence", 0.7)),
                stop_intake=True,
                next_question=None,
                red_flags=data.get("red_flags", []),
                rationale_bullets=data.get("rationale", [])
            )
        except Exception as e:
            logger.error(f"Summary generation error: {e}")
            return TriageResult(
                triage_disposition=DispositionType.HUMAN_REVIEW,
                confidence=0.5,
                stop_intake=True,
                next_question=None,
                red_flags=[],
                rationale_bullets=["Unable to generate summary"]
            )


_client = None

def get_deepseek_client() -> DeepSeekClient:
    global _client
    if _client is None:
        _client = DeepSeekClient()
    return _client
