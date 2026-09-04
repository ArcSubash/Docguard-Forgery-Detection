"""URL verification endpoint."""
from fastapi import APIRouter
from pydantic import BaseModel
from app.services.url_security import validate_url_security, follow_redirects_safely

router = APIRouter()

class VerifyUrlRequest(BaseModel):
    url: str
    trusted_domains: list[str] = []

@router.post("/verify")
async def verify_url(req: VerifyUrlRequest):
    validation = validate_url_security(req.url)
    if not validation["safe"]:
        return {"safe": False, "reason": validation["reason"]}
    return follow_redirects_safely(req.url, req.trusted_domains)
