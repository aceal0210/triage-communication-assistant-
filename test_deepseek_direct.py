import asyncio
import logging
from LLM_a.deepseek_client import DeepSeekClient

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

async def test():
    client = DeepSeekClient()
    conversation = [
        {"role": "user", "content": "I have chest pain and shortness of breath"},
        {"role": "assistant", "content": "Can you describe what brought you to contact us today?"},
        {"role": "user", "content": "Started 30 minutes ago, crushing pain in center of chest, 9/10 severity, sweating"}
    ]
    result = await client.get_triage_decision(conversation)
    print(f"Disposition: {result.triage_disposition}")
    print(f"Confidence: {result.confidence}")
    print(f"Red flags: {result.red_flags}")
    print(f"Rationale: {result.rationale_bullets}")
    print(f"Next question: {result.next_question}")

if __name__ == "__main__":
    asyncio.run(test())
