"""Local HTTP API and browser client."""
from functools import lru_cache
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .answer import ask
from .corpus import ROOT
from .index import load

app = FastAPI(title="RepoLens")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
get_index = lru_cache(maxsize=1)(load)


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    repo: Literal["syncwave", "stackshift", "accessforge"]
    question: str = Field(min_length=5, max_length=300)


@app.post("/api/ask")
def answer(query: Query):
    try:
        return ask(get_index(), query.question, query.repo)
    except (OSError, ValueError, RuntimeError, httpx.HTTPError) as exc:
        raise HTTPException(503, "Check the local index and Docker model service.") from exc


@app.get("/results.json")
def results():
    return FileResponse(ROOT / "evaluation/results.json")


app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")