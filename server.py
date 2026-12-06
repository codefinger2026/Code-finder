"""
API de départ pour Code Finder.
Lancez avec: uvicorn server:app --reload
Cette API stocke les offres en mémoire pour la démonstration.
Pour la production: remplacer par PostgreSQL/Supabase, authentification,
journalisation des sources et validation des conditions des marchands.
"""
from datetime import date
from typing import Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, HttpUrl, Field

app = FastAPI(title="Code Finder API", version="0.1.0")
offers = {}

class Offer(BaseModel):
    brand: str = Field(min_length=1, max_length=100)
    category: str = "Autre"
    discount: str
    code: str = Field(min_length=1, max_length=80)
    source_type: str = "web"
    source_url: Optional[HttpUrl] = None
    creator_handle: Optional[str] = None
    expires_at: Optional[date] = None
    sponsored: bool = False
    affiliate_url: Optional[HttpUrl] = None
    verification_status: str = "unverified"

@app.get("/health")
def health():
    return {"status": "ok", "service": "Code Finder API"}

@app.get("/offers")
def list_offers(q: Optional[str] = None, category: Optional[str] = None):
    rows = list(offers.values())
    if q:
        q = q.lower()
        rows = [o for o in rows if q in (o["brand"] + " " + o["code"] + " " + (o.get("creator_handle") or "")).lower()]
    if category:
        rows = [o for o in rows if o["category"].lower() == category.lower()]
    return rows

@app.post("/offers", status_code=201)
def create_offer(offer: Offer):
    key = f'{offer.brand.lower()}::{offer.code.lower()}'
    if key in offers:
        raise HTTPException(409, "Cette offre existe déjà.")
    row = offer.model_dump(mode="json")
    row["id"] = key
    offers[key] = row
    return row

@app.get("/offers/{brand}/{code}")
def get_offer(brand: str, code: str):
    key = f"{brand.lower()}::{code.lower()}"
    if key not in offers:
        raise HTTPException(404, "Code introuvable")
    return offers[key]
