import asyncio
from openai import AsyncOpenAI

async def test():
    # Test 1: With /v1 in base_url
    client1 = AsyncOpenAI(
        base_url="https://deepseekv32-3ca9s.paas.ai.telus.com/v1",
        api_key="a12a7d3705b12aeb46eb4cc8d77f5446"
    )
    print(f"Client 1 base_url: {client1.base_url}")
    
    # Test 2: Without /v1
    client2 = AsyncOpenAI(
        base_url="https://deepseekv32-3ca9s.paas.ai.telus.com",
        api_key="a12a7d3705b12aeb46eb4cc8d77f5446"
    )
    print(f"Client 2 base_url: {client2.base_url}")
    
    # Try calling with client1
    try:
        response = await client1.chat.completions.create(
            model="deepseek-ai/DeepSeek-V3.2-Exp",
            messages=[{"role": "user", "content": "Hello"}],
            max_tokens=10
        )
        print(f"Client 1 works! Response: {response.choices[0].message.content}")
    except Exception as e:
        print(f"Client 1 error: {e}")

if __name__ == "__main__":
    asyncio.run(test())
