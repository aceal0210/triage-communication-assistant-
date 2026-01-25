"""Main FastAPI Application"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api_a.routes import router as intake_router
from storage_a.session import get_storage

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting...")
    get_storage()
    yield
    logger.info("Shutting down...")

app = FastAPI(title="Triage API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(intake_router, prefix="/api/v1/intake", tags=["Intake"])

@app.get("/")
async def root():
    return {"service": "Triage API", "status": "operational"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "sessions": len(get_storage()._sessions)}

@app.get("/debug/config")
async def debug_config():
    from LLM_a.config import DEEPSEEK_BASE_URL, DEEPSEEK_MODEL, DEEPSEEK_API_KEY
    from LLM_a.deepseek_client import get_deepseek_client
    client = get_deepseek_client()
    return {
        "config_base_url": DEEPSEEK_BASE_URL,
        "config_model": DEEPSEEK_MODEL,
        "config_api_key": DEEPSEEK_API_KEY[:20] + "...",
        "client_base_url": str(client.client.base_url),
        "client_model": client.model
    }