"""Debug script to check server environment"""
import asyncio
import sys
sys.path.insert(0, 'C:/Users/QTene/Hackathon Project')

from LLM_a.deepseek_client import get_deepseek_client
from LLM_a.config import DEEPSEEK_BASE_URL, DEEPSEEK_MODEL, DEEPSEEK_API_KEY

async def test():
    print("=" * 60)
    print(" DEBUGGING SERVER ENVIRONMENT")
    print("=" * 60)
    print(f"\nConfig from LLM_a/config.py:")
    print(f"  BASE_URL: {DEEPSEEK_BASE_URL}")
    print(f"  MODEL: {DEEPSEEK_MODEL}")
    print(f"  API_KEY: {DEEPSEEK_API_KEY[:20]}...")
    
    client = get_deepseek_client()
    print(f"\nClient object:")
    print(f"  client.base_url: {client.client.base_url}")
    print(f"  client.model: {client.model}")
    
    print(f"\nTesting LLM call...")
    conv = [
        {"role": "user", "content": "I have chest pain"},
        {"role": "assistant", "content": "Can you describe it?"},
        {"role": "user", "content": "Crushing pain, 10/10, left arm numb"}
    ]
    
    result = await client.get_triage_decision(conv)
    print(f"\nResult:")
    print(f"  Disposition: {result.triage_disposition}")
    print(f"  Confidence: {result.confidence}")
    print(f"  Red Flags: {result.red_flags}")

if __name__ == "__main__":
    asyncio.run(test())
