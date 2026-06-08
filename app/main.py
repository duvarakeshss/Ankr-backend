"""
backend application entrypoint.

Provides the shared FastAPI setup, CORS, and session lifecycle wiring.
Route and parser implementations are intentionally left out.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import API_HOST, API_PORT, CORS_ORIGINS, get_logger
from app.dependencies import close_all_sessions

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
	logger.info("Ankr backend starting up …")
	yield
	logger.info("Shutting down — closing all sessions …")
	close_all_sessions()


app = FastAPI(
	title="Ankr Backend",
	description="FastAPI backend.",
	version="1.0.0",
	lifespan=lifespan,
)

app.add_middleware(
	CORSMiddleware,
	allow_origins=CORS_ORIGINS,
	allow_credentials=True,
	allow_methods=["*"],
	allow_headers=["*"],
)


@app.get("/")
def root():
	return {
		"service": "Ankr Backend",
		"version": "1.0.0",
		"docs": "/docs",
		"status": "scaffold-ready",
	}


if __name__ == "__main__":
	import uvicorn

	logger.info("Starting Ankr backend on %s:%d", API_HOST, API_PORT)
	uvicorn.run("app.main:app", host=API_HOST, port=API_PORT, reload=True)
