"""Main FastAPI Application"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router as intake_router
from src.twilio.routes import router as twilio_router
from src.storage.session import get_storage
from src.storage.memory import get_orchestrator_storage

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting...")
    get_storage()
    orch_storage = get_orchestrator_storage()
    orch_storage.start_cleanup()
    yield
    logger.info("Shutting down...")

app = FastAPI(title="Triage API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(intake_router, prefix="/api/v1/intake", tags=["Intake"])
app.include_router(twilio_router, prefix="/api/v1/voice", tags=["Twilio Voice"])

@app.get("/")
async def root():
    return {"service": "Triage API", "status": "operational"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "sessions": len(get_storage()._sessions)}