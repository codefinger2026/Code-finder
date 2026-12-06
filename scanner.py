"""
Code Finder Scanner — collecte MVP prudente et extensible.

Sources prises en charge :
- flux RSS configurés (ex. flux de recherche d'actualités)
- URLs publiques soumises manuellement
- pages publiques accessibles sans connexion, uniquement si leur consultation est autorisée

Ce module ne contourne pas les connexions, paywalls, CAPTCHA, protections techniques,
ni les restrictions des plateformes sociales. Il ne garantit pas la découverte exhaustive.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.getenv("CODEFINDER_DB", "codefinder.db")
USER_AGENT = os.getenv("CODEFINDER_USER_AGENT", "CodeFinderBot/0.1 (+contact: admin@example.com)")
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "15"))
MAX_PAGE_CHARS = int(os.getenv("MAX_PAGE_CHARS", "30000"))

# Flux de démonstration/configurables. Ajouter uniquement des flux dont l'usage est autorisé.
RSS_FEEDS = [
    x.strip() for x in os.getenv("RSS_FEEDS", "").splitlines() if x.strip()
]

# Détection volontairement prudente : le statut initial reste toujours "à vérifier".
CODE_PATTERNS = [
    re.compile(r"(?i)\b(?:code(?:\s+promo)?|code\s+réduction)\s*[:\-]?\s*([A-Z0-9][A-Z0-9_-]{3,24})\b"),
    re.compile(r"(?i)\b(?:avec|utilisez|utilise|profitez(?:\s+de)?|mon code)\s+(?:le\s+)?code\s+([A-Z0-9][A-Z0-9_-]{3,24})\b"),
]
DISCOUNT_RE = re.compile(r"(?i)(-\s?\d{1,2}\s?%|\d{1,2}\s?%\s?(?:de réduction|offerts?)|\d{1,2}\s?€\s?(?:offerts?|de réduction)|livraison offerte)")
BRAND_HINT_RE = re.compile(r"(?i)\b(?:chez|sur le site de|sur)\s+([A-ZÀ-ÖØ-Ý][\wÀ-ÿ&'’.-]+(?:\s+[A-ZÀ-ÖØ-Ý][\wÀ-ÿ&'’.-]+){0,3})")

@dataclass
class Candidate:
    brand: str
    code: str
    discount: Optional[str]
    source_url: str
    source_title: str
    source_type: str
    discovered_at: str
    creator_handle: Optional[str] = None
    expiry_text: Optional[str] = None
    verification_status: str = "unverified"
    confidence: float = 0.45

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""
    CREATE TABLE IF NOT EXISTS candidates (
      id TEXT PRIMARY KEY, brand TEXT NOT NULL, code TEXT NOT NULL,
      discount TEXT, source_url TEXT NOT NULL, source_title TEXT,
      source_type TEXT, discovered_at TEXT, creator_handle TEXT,
      expiry_text TEXT, verification_status TEXT, confidence REAL,
      raw_excerpt TEXT
    )""")
    conn.commit()
    return conn

def stable_id(url: str, code: str) -> str:
    return hashlib.sha256(f"{url}|{code}".encode()).hexdigest()[:24]

def fetch_text(url: str) -> tuple[str, str]:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL HTTP(S) invalide")
    response = requests.get(
        url, headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT, allow_redirects=True
    )
    response.raise_for_status()
    content_type = response.headers.get("Content-Type", "")
    if "html" not in content_type and "xml" not in content_type and "text" not in content_type:
        raise ValueError(f"Type de contenu non pris en charge : {content_type}")
    soup = BeautifulSoup(response.text[:MAX_PAGE_CHARS], "html.parser")
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    title = soup.title.get_text(" ", strip=True) if soup.title else url
    text = soup.get_text(" ", strip=True)
    return title, text[:MAX_PAGE_CHARS]

def infer_brand(text: str, title: str) -> str:
    match = BRAND_HINT_RE.search(text)
    if match:
        return match.group(1).strip(" .,:;")
    # Repli simple sur le titre : à confirmer par un humain.
    return title[:80].strip() or "Marque à identifier"

def extract_candidates(url: str, source_type: str = "web") -> list[Candidate]:
    title, text = fetch_text(url)
    found = []
    for pattern in CODE_PATTERNS:
        for match in pattern.finditer(text):
            code = match.group(1).upper()
            start, end = max(0, match.start()-220), min(len(text), match.end()+220)
            excerpt = text[start:end]
            discount_match = DISCOUNT_RE.search(excerpt)
            brand = infer_brand(excerpt, title)
            found.append((code, discount_match.group(0) if discount_match else None, brand))
    # dédoublonnage par code dans la page
    unique = {}
    for code, discount, brand in found:
        unique[code] = (discount, brand)
    now = datetime.now(timezone.utc).isoformat()
    return [
        Candidate(
            brand=brand, code=code, discount=discount,
            source_url=url, source_title=title, source_type=source_type,
            discovered_at=now, confidence=0.45
        ) for code, (discount, brand) in unique.items()
    ]

def save_candidates(items: list[Candidate], raw_excerpt: str = "") -> int:
    conn = db()
    inserted = 0
    for item in items:
        cid = stable_id(item.source_url, item.code)
        cur = conn.execute("""
          INSERT OR IGNORE INTO candidates
          (id,brand,code,discount,source_url,source_title,source_type,discovered_at,
           creator_handle,expiry_text,verification_status,confidence,raw_excerpt)
          VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (cid,item.brand,item.code,item.discount,item.source_url,item.source_title,
              item.source_type,item.discovered_at,item.creator_handle,item.expiry_text,
              item.verification_status,item.confidence,raw_excerpt[:1200]))
        inserted += cur.rowcount
    conn.commit()
    conn.close()
    return inserted

def scan_url(url: str, source_type: str = "web") -> dict:
    try:
        candidates = extract_candidates(url, source_type)
        inserted = save_candidates(candidates)
        return {"url": url, "detected": len(candidates), "new": inserted,
                "codes": [asdict(c) for c in candidates], "error": None}
    except Exception as exc:
        return {"url": url, "detected": 0, "new": 0, "codes": [], "error": str(exc)}

def scan_rss(feed_url: str) -> list[dict]:
    response = requests.get(feed_url, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    root = ET.fromstring(response.content)
    results = []
    for item in root.findall(".//item")[:30]:
        link = item.findtext("link")
        if link:
            results.append(scan_url(link, "rss"))
        time.sleep(0.5)  # charge modérée
    return results

def list_candidates(limit: int = 100) -> list[dict]:
    conn = db()
    rows = conn.execute(
        "SELECT * FROM candidates ORDER BY discovered_at DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]

def mark_status(candidate_id: str, status: str):
    allowed = {"unverified", "verified_by_merchant", "reported_expired", "rejected"}
    if status not in allowed:
        raise ValueError(f"Statut invalide. Valeurs : {sorted(allowed)}")
    conn = db()
    cur = conn.execute("UPDATE candidates SET verification_status=? WHERE id=?", (status, candidate_id))
    conn.commit()
    conn.close()
    return cur.rowcount
