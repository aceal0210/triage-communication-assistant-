"""
Test base URLs directly to discover API structure
"""
import asyncio
import httpx
import os
from dotenv import load_dotenv

load_dotenv()

DEEPSEEK_BASE_URL = "https://deepseekv32-3ca9s.paas.ai.telus.com"
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
GEMMA_BASE_URL = "https://gemma-3-27b-3ca9s.paas.ai.telus.com"
GEMMA_API_KEY = os.getenv("GEMMA_API_KEY")


async def discover_endpoints():
    """Try to discover the correct API structure"""
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        print("="*60)
        print("Testing DeepSeek")
        print("="*60)
        
        # Try GET on base URL
        print(f"\nGET {DEEPSEEK_BASE_URL}/")
        try:
            response = await client.get(
                f"{DEEPSEEK_BASE_URL}/",
                headers={"Authorization": f"Bearer {DEEPSEEK_API_KEY}"}
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.text[:500]}")
        except Exception as e:
            print(f"Error: {e}")
        
        # Try POST with minimal payload
        print(f"\nPOST {DEEPSEEK_BASE_URL}/ (minimal payload)")
        try:
            response = await client.post(
                f"{DEEPSEEK_BASE_URL}/",
                headers={
                    "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "prompt": "Hello",
                    "max_tokens": 5
                }
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.text[:500]}")
        except Exception as e:
            print(f"Error: {e}")
        
        # Try with messages format
        print(f"\nPOST {DEEPSEEK_BASE_URL}/ (messages format)")
        try:
            response = await client.post(
                f"{DEEPSEEK_BASE_URL}/",
                headers={
                    "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "messages": [{"role": "user", "content": "Hello"}],
                    "max_tokens": 5
                }
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.text[:500]}")
        except Exception as e:
            print(f"Error: {e}")
        
        print("\n" + "="*60)
        print("Testing Gemma")
        print("="*60)
        
        # Try GET on base URL
        print(f"\nGET {GEMMA_BASE_URL}/")
        try:
            response = await client.get(
                f"{GEMMA_BASE_URL}/",
                headers={"Authorization": f"Bearer {GEMMA_API_KEY}"}
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.text[:500]}")
        except Exception as e:
            print(f"Error: {e}")
        
        # Try POST with minimal payload
        print(f"\nPOST {GEMMA_BASE_URL}/ (minimal payload)")
        try:
            response = await client.post(
                f"{GEMMA_BASE_URL}/",
                headers={
                    "Authorization": f"Bearer {GEMMA_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "prompt": "Hello",
                    "max_tokens": 5
                }
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.text[:500]}")
        except Exception as e:
            print(f"Error: {e}")
        
        # Try with messages format
        print(f"\nPOST {GEMMA_BASE_URL}/ (messages format)")
        try:
            response = await client.post(
                f"{GEMMA_BASE_URL}/",
                headers={
                    "Authorization": f"Bearer {GEMMA_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "messages": [{"role": "user", "content": "Hello"}],
                    "max_tokens": 5
                }
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.text[:500]}")
        except Exception as e:
            print(f"Error: {e}")


asyncio.run(discover_endpoints())
