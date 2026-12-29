import logging
from pathlib import Path
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from connectors import drive
from embedding import ollama
from search.store import Store

app = FastAPI(title="Ask Drive")
stores = {name: Store(f"data/{name}.json") for name in ("gdrive", "demo")}


class Question(BaseModel):
    query: str = Field(min_length=1, max_length=1500, pattern=r"\S")
    file_name: Optional[str] = None


@app.post("/sync-drive")
def sync_drive(demo: bool = False):
    """Sync the configured Drive folder, or use the separate sample collection."""
    try:
        if demo:
            items = [dict(id=p.name, name=p.name, version=str(p.stat().st_mtime_ns),
                          mimeType=drive.TXT) for p in Path("sample").glob("*.txt")]
            return stores["demo"].sync(items, lambda i: (Path("sample") / i["id"]).read_bytes(), "demo")
        session, folder = drive.connect()
        with session:
            return stores["gdrive"].sync(drive.files(session, folder),
                                         lambda i: drive.download(session, i), "gdrive")
    except httpx.HTTPError as error:
        raise HTTPException(503, "Check Ollama and pull mxbai-embed-large.") from error
    except Exception as error:
        logging.exception("Sync failed")
        raise HTTPException(502, "Sync failed. Check Drive configuration and server logs.") from error


@app.post("/ask")
def ask(body: Question, demo: bool = False):
    """Ask about synced documents, optionally restricting retrieval to one filename."""
    store = stores["demo" if demo else "gdrive"]
    if not store.docs:
        raise HTTPException(409, "Run /sync-drive for this collection first.")
    try:
        return ollama.answer(body.query, store.search(body.query, body.file_name))
    except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError) as error:
        raise HTTPException(503, "Check Ollama and both models, then retry.") from error
