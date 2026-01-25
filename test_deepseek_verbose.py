import asyncio
import logging
from openai import AsyncOpenAI

logging.basicConfig(level=logging.DEBUG)

async def test():
    client = AsyncOpenAI(
        base_url="https://deepseekv32-3ca9s.paas.ai.telus.com/v1",
        api_key="a12a7d3705b12aeb46eb4cc8d77f5446",
        timeout=30.0
    )
    
    messages = [
        {
            "role": "system",
            "content": "You are a medical triage assistant."
        },
        {"role": "user", "content": "I have chest pain"},
        {"role": "assistant", "content": "Can you describe it?"},
        {"role": "user", "content": "Crushing pain, 9/10 severity"}
    ]
    
    response = await client.chat.completions.create(
        model="deepseek-ai/DeepSeek-V3.2-Exp",
        messages=messages,
        max_tokens=500,
        temperature=0.3
    )
    
    print(f"Response: {response.choices[0].message.content}")

if __name__ == "__main__":
    asyncio.run(test())
