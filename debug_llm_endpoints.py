"""
LLM Endpoint Debugging Script
Test DeepSeek and Gemma API endpoints directly
"""
import asyncio
import httpx
import json
import os
from dotenv import load_dotenv

load_dotenv()

DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
GEMMA_BASE_URL = os.getenv("GEMMA_BASE_URL")
GEMMA_API_KEY = os.getenv("GEMMA_API_KEY")


async def test_deepseek():
    """Test DeepSeek endpoint"""
    print("\n" + "="*60)
    print("Testing DeepSeek API")
    print("="*60)
    print(f"Base URL: {DEEPSEEK_BASE_URL}")
    print(f"API Key: {DEEPSEEK_API_KEY[:20]}..." if DEEPSEEK_API_KEY else "None")
    
    # Try different endpoint variations
    endpoints_to_try = [
        f"{DEEPSEEK_BASE_URL}/chat/completions",
        f"{DEEPSEEK_BASE_URL}/v1/chat/completions",
        f"{DEEPSEEK_BASE_URL}",
    ]
    
    test_payload = {
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": "Say 'hello'"}],
        "max_tokens": 10
    }
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        for endpoint in endpoints_to_try:
            print(f"\nTrying: {endpoint}")
            try:
                response = await client.post(
                    endpoint,
                    headers={
                        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json=test_payload
                )
                print(f"Status: {response.status_code}")
                if response.status_code == 200:
                    print("✅ SUCCESS!")
                    print(f"Response: {response.json()}")
                    return endpoint
                else:
                    print(f"Response: {response.text[:200]}")
            except Exception as e:
                print(f"Error: {e}")
    
    return None


async def test_gemma():
    """Test Gemma endpoint"""
    print("\n" + "="*60)
    print("Testing Gemma API")
    print("="*60)
    print(f"Base URL: {GEMMA_BASE_URL}")
    print(f"API Key: {GEMMA_API_KEY[:20]}..." if GEMMA_API_KEY else "None")
    
    # Try different endpoint variations
    endpoints_to_try = [
        f"{GEMMA_BASE_URL}/chat/completions",
        f"{GEMMA_BASE_URL}/v1/chat/completions",
        f"{GEMMA_BASE_URL}",
    ]
    
    test_payload = {
        "model": "gemma-3-27b",
        "messages": [{"role": "user", "content": "Say 'hello'"}],
        "max_tokens": 10
    }
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        for endpoint in endpoints_to_try:
            print(f"\nTrying: {endpoint}")
            try:
                response = await client.post(
                    endpoint,
                    headers={
                        "Authorization": f"Bearer {GEMMA_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json=test_payload
                )
                print(f"Status: {response.status_code}")
                if response.status_code == 200:
                    print("✅ SUCCESS!")
                    print(f"Response: {response.json()}")
                    return endpoint
                else:
                    print(f"Response: {response.text[:200]}")
            except Exception as e:
                print(f"Error: {e}")
    
    return None


async def main():
    print("="*60)
    print("LLM Endpoint Debugging")
    print("="*60)
    
    deepseek_working = await test_deepseek()
    gemma_working = await test_gemma()
    
    print("\n" + "="*60)
    print("Results Summary")
    print("="*60)
    
    if deepseek_working:
        print(f"✅ DeepSeek working at: {deepseek_working}")
    else:
        print("❌ DeepSeek endpoint not found")
    
    if gemma_working:
        print(f"✅ Gemma working at: {gemma_working}")
    else:
        print("❌ Gemma endpoint not found")
    
    print("\n" + "="*60)


if __name__ == "__main__":
    asyncio.run(main())
