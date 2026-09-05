"""
DocGuard Python Forensic Microservice
FastAPI entry point
"""
import os
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

from app.routes import analyze, qr, ocr, forensics, url_verify

logging.basicConfig(
    level=getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)

app = FastAPI(
    title="DocGuard Python Service",
    description="Forensic analysis microservice for DocGuard",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — only accessible from Node backend in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5000", os.getenv("NODE_BACKEND_URL", "http://localhost:5000")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(analyze.router, tags=["Analysis"])
app.include_router(qr.router, prefix="/qr", tags=["QR"])
app.include_router(ocr.router, prefix="/ocr", tags=["OCR"])
app.include_router(forensics.router, prefix="/forensics", tags=["Forensics"])
app.include_router(url_verify.router, prefix="/url", tags=["URL Verification"])


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "docguard-python", "version": "1.0.0"}
