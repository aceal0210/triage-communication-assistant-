"""
LLM Configuration
Person A: Environment-based configuration for DeepSeek and Gemma
"""
import os
from dotenv import load_dotenv

load_dotenv()

# DeepSeek Configuration (Reasoning LLM)
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://deepseekv32-3ca9s.paas.ai.telus.com/v1/")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "a12a7d3705b12aeb46eb4cc8d77f5446")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-ai/DeepSeek-V3.2-Exp")

# Gemma Configuration (Communication LLM)
GEMMA_BASE_URL = os.getenv("GEMMA_BASE_URL", "https://gemma-3-27b-3ca9s.paas.ai.telus.com/v1/")
GEMMA_API_KEY = os.getenv("GEMMA_API_KEY", "dc8704d41888afb2b889a8ebac81d12f")
GEMMA_MODEL = os.getenv("GEMMA_MODEL", "google/gemma-3-27b-it")

# Mock mode for testing
USE_MOCK_LLM = os.getenv("USE_MOCK_LLM", "false").lower() == "true"

# Timeout settings
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "30"))
