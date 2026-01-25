"""
DeepSeek Client - Triage Reasoning LLM
Person A: Structured triage decision-making via DeepSeek
"""
import logging
import json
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
    
    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def get_triage_decision(self, conversation_history: list) -> TriageResult:
        """Analyze conversation and return triage decision"""
        try:
            logger.info(f"DeepSeek client base_url: {self.client.base_url}, model: {self.model}")
            messages: list[ChatCompletionMessageParam] = [
                {
                    "role": "system",
                    "content": """You are a medical triage assistant. Analyze the conversation and provide a triage decision. Respond with JSON in this exact format: {"disposition":
                    "SAFE|PCP|URGENT|EMERGENCY|HUMAN_REVIEW", "confidence": 0.0-1.0, "stop_intake": true|false, "next_question":
                    "question text or null", "red_flags": ["flag1", "flag2"], "rationale": ["reason1", "reason2"]}. Disposition guidelines: EMERGENCY: Life-threatening (chest pain, severe bleeding, difficulty breathing), URGENT: Needs care within hours (high fever, severe pain), PCP: Schedule with primary care (mild symptoms, chronic issues), SAFE: Self-care advice (minor symptoms), HUMAN_REVIEW: Unclear or complex case. Set stop_intake=true if confident in disposition (confidence > 0.8) or if emergency."""
                }
            ]
            
            for msg in conversation_history:
                messages.append(cast(ChatCompletionMessageParam, msg))
            
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=500,
                temperature=0.3
            )
            
            content = response.choices[0].message.content
            if content is None:
                raise ValueError("DeepSeek returned empty response")
            content = content.strip()
            
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            data = json.loads(content)
            
            return TriageResult(
                triage_disposition=DispositionType[data["disposition"]],
                confidence=float(data["confidence"]),
                stop_intake=bool(data.get("stop_intake", False)),
                next_question=data.get("next_question"),
                red_flags=data.get("red_flags", []),
                rationale_bullets=data.get("rationale", [])
            )
            
        except Exception as e:
            logger.error(f"DeepSeek error: {e}", exc_info=True)
            import traceback
            traceback.print_exc()
            return TriageResult(
                triage_disposition=DispositionType.HUMAN_REVIEW,
                confidence=0.0,
                stop_intake=True,
                next_question=None,
                red_flags=["LLM_ERROR"],
                rationale_bullets=[f"System error: {str(e)}"]
            )


_client = None

def get_deepseek_client() -> DeepSeekClient:
    global _client
    if _client is None:
        _client = DeepSeekClient()
    return _client
