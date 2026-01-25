"""
Test different model names to find what's available
"""
import asyncio
import httpx
import os
from dotenv import load_dotenv

load_dotenv()

DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")


async def test_model_names():
    """Try different model names"""
    print("Testing DeepSeek model names...")
    
    # Common DeepSeek model variations
    model_names = [
        "deepseek-chat",
        "deepseek-v3",
        "deepseek-v3.2",
        "deepseek-v32",
        "deepseekv32",
        "deepseek",
        "default",
    ]
    
    endpoint = f"{DEEPSEEK_BASE_URL}/v1/chat/completions"
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        for model_name in model_names:
            print(f"\nTrying model: {model_name}")
            try:
                response = await client.post(
                    endpoint,
                    headers={
                        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": model_name,
                        "messages": [{"role": "user", "content": "Hi"}],
                        "max_tokens": 5
                    }
                )
                print(f"Status: {response.status_code}")
                if response.status_code == 200:
                    print(f"✅ SUCCESS with model: {model_name}")
                    print(f"Response: {response.json()}")
                    return model_name
                else:
                    print(f"Error: {response.text[:150]}")
            except Exception as e:
                print(f"Exception: {e}")
    
    return None


asyncio.run(test_model_names())
