from LLM_a.deepseek_client import get_deepseek_client

client = get_deepseek_client()
print(f"Base URL: {client.client.base_url}")
print(f"Model: {client.model}")
print(f"API Key: {client.client.api_key[:20]}...")
