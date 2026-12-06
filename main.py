from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, HttpUrl
from scanner import scan_url, scan_rss, list_candidates, mark_status, RSS_FEEDS

app = FastAPI(title="Code Finder Scanner API", version="0.2.0")

class ScanRequest(BaseModel):
    url: HttpUrl
    source_type: str = "submitted"

class StatusRequest(BaseModel):
    status: str

@app.get("/health")
def health():
    return {"ok": True, "service": "Code Finder Scanner"}

@app.post("/scan")
def scan(request: ScanRequest):
    result = scan_url(str(request.url), request.source_type)
    if result["error"]:
        raise HTTPException(422, result["error"])
    return result

@app.post("/scan/rss")
def scan_all_rss():
    return {"feeds": RSS_FEEDS, "results": [r for feed in RSS_FEEDS for r in scan_rss(feed)]}

@app.get("/candidates")
def candidates(limit: int = 100):
    return list_candidates(max(1, min(limit, 500)))

@app.patch("/candidates/{candidate_id}")
def update_status(candidate_id: str, request: StatusRequest):
    try:
        changed = mark_status(candidate_id, request.status)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if not changed:
        raise HTTPException(404, "Candidat introuvable")
    return {"updated": True, "id": candidate_id, "status": request.status}
