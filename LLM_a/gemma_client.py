"""
Gemma Client - Communication LLM
Person A: Patient-friendly and clinician summaries via Gemma
"""
import logging
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from LLM_a.config import GEMMA_BASE_URL, GEMMA_API_KEY, GEMMA_MODEL, LLM_TIMEOUT

logger = logging.getLogger(__name__)


class GemmaClient:
    def __init__(self):
        self.client = AsyncOpenAI(
            base_url=GEMMA_BASE_URL,
            api_key=GEMMA_API_KEY,
            timeout=LLM_TIMEOUT
        )
        self.model = GEMMA_MODEL
    
    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def generate_next_question(self, conversation_history: list) -> str:
        """Generate the next patient-facing question (one short sentence)."""
        try:
            # Flatten conversation to single line
            conv_text = " | ".join(
                [f"{m['role'].upper()}: {m['content'].replace(chr(10), ' ').replace(chr(13), ' ').strip()}" for m in conversation_history[-10:]]
            )

            prompt = (
                "You are a friendly, concise triage nurse. Ask the single best next question to gather needed info. "
                "Ask only ONE short question. Do not repeat questions already asked.\n"
                f"Conversation: {conv_text}\n"
                "Next question:" 
            )

            response = await self.client.completions.create(
                model=self.model,
                prompt=prompt,
                max_tokens=40,
                temperature=0.5,
                stop=["\n", "|", "ASSISTANT:", "USER:", "PATIENT:"]
            )

            content = response.choices[0].text
            return content.strip() if content else "Can you tell me more about your symptoms?"

        except Exception as e:
            logger.error(f"Gemma next-question error: {e}", exc_info=True)
            return "Can you tell me more about your symptoms?"

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def phrase_question(self, slot: str, intake_state_summary: dict) -> str:
        """Phrase a single nurse-like question for the requested slot."""
        try:
            prompt = (
                "You are a warm, concise triage nurse. Ask exactly ONE short question. "
                "Do NOT repeat demographics already collected. Keep it plain language.\n"
                f"Slot to ask: {slot}\n"
                f"Already collected: {intake_state_summary}\n"
                "Question:" 
            )

            response = await self.client.completions.create(
                model=self.model,
                prompt=prompt,
                max_tokens=40,
                temperature=0.4,
                stop=["\n", "|", "ASSISTANT:", "USER:", "PATIENT:"]
            )

            content = response.choices[0].text
            return content.strip() if content else "Can you tell me more about your symptoms?"
        except Exception as e:
            logger.error(f"Gemma phrase_question error: {e}", exc_info=True)
            return "Can you tell me more about your symptoms?"

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def generate_patient_summary(self, disposition: str, confidence: float, 
                                      red_flags: list, rationale: list, 
                                      conversation_snippet: str) -> str:
        """Generate patient-friendly summary"""
        try:
            # Single-line prompt
            prompt = f"Create a brief, compassionate message for a patient based on their triage: Disposition: {disposition}, Confidence: {confidence:.0%}, Red Flags: {', '.join(red_flags) if red_flags else 'None'}, Reasoning: {', '.join(rationale)}. Recent conversation: {conversation_snippet.replace(chr(10), ' ').replace(chr(13), ' ')}. Write a clear, kind 2-3 sentence message explaining what they should do next. Be warm and reassuring."

            logger.info(f"Gemma patient summary request: model={self.model}, prompt_length={len(prompt)}")
            
            response = await self.client.completions.create(
                model=self.model,
                prompt=prompt,
                max_tokens=300,
                temperature=0.7
            )
            
            content = response.choices[0].text
            logger.info(f"Gemma patient summary response: {content[:100] if content else 'None'}...")
            return content.strip() if content else f"Based on your symptoms, we recommend: {disposition.replace('_', ' ').title()}. Please follow up as advised."
            
        except Exception as e:
            error_details = str(e)
            if hasattr(e, 'response'):
                try:
                    status = getattr(e.response, 'status_code', 'unknown')
                    body = getattr(e.response, 'text', str(e.response))
                    error_details = f"Status {status}: {body}"
                except:
                    pass
            logger.error(f"Gemma patient summary error: {error_details}", exc_info=True)
            print(f"\n=== GEMMA PATIENT ERROR: {error_details} ===")
            return f"Based on your symptoms, we recommend: {disposition.replace('_', ' ').title()}. Please follow up as advised."
    
    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def generate_clinician_summary(self, disposition: str, confidence: float,
                                        red_flags: list, rationale: list,
                                        conversation_history: list) -> str:
        """Generate clinician handoff summary (SBAR style)"""
        try:
            # Flatten conversation to single line
            conv_text = " ".join([f"{msg['role']}: {msg['content'].replace(chr(10), ' ').replace(chr(13), ' ')}" for msg in conversation_history[-10:]])
            
            prompt = f"Create a concise SBAR-style clinical handoff: **Triage Decision:** {disposition} (Confidence: {confidence:.0%}), **Red Flags:** {', '.join(red_flags) if red_flags else 'None identified'}, **Rationale:** {'; '.join(rationale)}. **Conversation:** {conv_text}. Write a brief SBAR summary (Situation, Background, Assessment, Recommendation) for the receiving clinician."

            logger.info(f"Gemma clinician summary request: model={self.model}, prompt_length={len(prompt)}")
            
            response = await self.client.completions.create(
                model=self.model,
                prompt=prompt,
                max_tokens=300,
                temperature=0.5
            )
            
            content = response.choices[0].text
            logger.info(f"Gemma clinician summary response: {content[:100] if content else 'None'}...")
            return content.strip() if content else f"TRIAGE: {disposition} | CONFIDENCE: {confidence:.0%} | RED FLAGS: {', '.join(red_flags)} | {'; '.join(rationale)}"
            
        except Exception as e:
            error_details = str(e)
            if hasattr(e, 'response'):
                try:
                    status = getattr(e.response, 'status_code', 'unknown')
                    body = getattr(e.response, 'text', str(e.response))
                    error_details = f"Status {status}: {body}"
                except:
                    pass
            logger.error(f"Gemma clinician summary error: {error_details}", exc_info=True)
            print(f"\n=== GEMMA CLINICIAN ERROR: {error_details} ===")
            return f"TRIAGE: {disposition} | CONFIDENCE: {confidence:.0%} | RED FLAGS: {', '.join(red_flags)} | {'; '.join(rationale)}"


_client = None

def get_gemma_client() -> GemmaClient:
    global _client
    if _client is None:
        _client = GemmaClient()
    return _client
