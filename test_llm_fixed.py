"""
Test LLM endpoints with admin's suggested fixes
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


async def test_deepseek_fixed():
    """Test DeepSeek with admin's fixes"""
    print("="*60)
    print("Testing DeepSeek with fixes")
    print("="*60)
    
    endpoints = [
        f"{DEEPSEEK_BASE_URL}",
        f"{DEEPSEEK_BASE_URL}/v1/chat/completions",
        f"{DEEPSEEK_BASE_URL}/chat/completions",
    ]
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        for endpoint in endpoints:
            print(f"\nTrying: {endpoint}")
            
            # Carefully formatted payload with admin's fixes
            payload = {
                "prompt": "Hello, how are you?",
                "max_tokens": 50
            }
            
            try:
                response = await client.post(
                    endpoint,
                    headers={
                        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json=payload
                )
                print(f"Status: {response.status_code}")
                if response.status_code == 200:
                    print("✅ SUCCESS!")
                    print(f"Response: {json.dumps(response.json(), indent=2)}")
                    return endpoint
                else:
                    print(f"Response: {response.text[:300]}")
            except Exception as e:
                print(f"Error: {e}")
            
            # Also try with messages format
            print(f"\nTrying {endpoint} with messages format")
            payload_msgs = {
                "messages": [{"role": "user", "content": "Hello"}],
                "max_tokens": 50
            }
            
            try:
                response = await client.post(
                    endpoint,
                    headers={
                        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json=payload_msgs
                )
                print(f"Status: {response.status_code}")
                if response.status_code == 200:
                    print("✅ SUCCESS!")
                    print(f"Response: {json.dumps(response.json(), indent=2)}")
                    return endpoint
                else:
                    print(f"Response: {response.text[:300]}")
            except Exception as e:
                print(f"Error: {e}")
    
    return None


async def test_gemma_fixed():
    """Test Gemma with admin's fixes"""
    print("\n" + "="*60)
    print("Testing Gemma with fixes")
    print("="*60)
    
    endpoints = [
        f"{GEMMA_BASE_URL}",
        f"{GEMMA_BASE_URL}/v1/chat/completions",
        f"{GEMMA_BASE_URL}/chat/completions",
    ]
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        for endpoint in endpoints:
            print(f"\nTrying: {endpoint}")
            
            # Carefully formatted payload with admin's fixes
            payload = {
                "prompt": "Hello, how are you?",
                "max_tokens": 50
            }
            
            try:
                response = await client.post(
                    endpoint,
                    headers={
                        "Authorization": f"Bearer {GEMMA_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json=payload
                )
                print(f"Status: {response.status_code}")
                if response.status_code == 200:
                    print("✅ SUCCESS!")
                    print(f"Response: {json.dumps(response.json(), indent=2)}")
                    return endpoint
                else:
                    print(f"Response: {response.text[:300]}")
            except Exception as e:
                print(f"Error: {e}")
            
            # Also try with messages format
            print(f"\nTrying {endpoint} with messages format")
            payload_msgs = {
                "messages": [{"role": "user", "content": "Hello"}],
                "max_tokens": 50
            }
            
            try:
                response = await client.post(
                    endpoint,
                    headers={
                        "Authorization": f"Bearer {GEMMA_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json=payload_msgs
                )
                print(f"Status: {response.status_code}")
                if response.status_code == 200:
                    print("✅ SUCCESS!")
                    print(f"Response: {json.dumps(response.json(), indent=2)}")
                    return endpoint
                else:
                    print(f"Response: {response.text[:300]}")
            except Exception as e:
                print(f"Error: {e}")
    
    return None


async def main():
    deepseek_working = await test_deepseek_fixed()
    gemma_working = await test_gemma_fixed()
    
    print("\n" + "="*60)
    print("Summary")
    print("="*60)
    
    if deepseek_working:
        print(f"✅ DeepSeek working: {deepseek_working}")
    else:
        print("❌ DeepSeek still not working")
    
    if gemma_working:
        print(f"✅ Gemma working: {gemma_working}")
    else:
        print("❌ Gemma still not working")


asyncio.run(main())
