"""Proof Mode and Attack Lab endpoints (``/api/v1/proof``, ``/api/v1/security``)."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.api.deps import CurrentUserId, DbSession, EmbeddingServiceDep, LLMProviderDep
from app.services.proof import graph
from app.services.security import attack_lab

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/proof", tags=["proof"])
security_router = APIRouter(prefix="/security", tags=["security"])


class ProofRequest(BaseModel):
    """A question, and any sources to leave out (for "what if" replays)."""

    question: str = Field(min_length=1, max_length=1000)
    exclude: list[str] = Field(default_factory=list, max_length=50)


class ScanRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@router.post("/ask", summary="Answer with evidence, streaming each step")
async def ask(
    payload: ProofRequest,
    user_id: CurrentUserId,
    db: DbSession,
    embeddings: EmbeddingServiceDep,
    llm: LLMProviderDep,
) -> StreamingResponse:
    """Server-Sent Events: one ``step`` per graph node, then ``done``."""

    async def events() -> AsyncIterator[str]:
        last = time.perf_counter()
        try:
            async for node, change in graph.run(
                db,
                user_id=user_id,
                question=payload.question,
                embeddings=embeddings,
                llm=llm,
                exclude=payload.exclude,
            ):
                now = time.perf_counter()
                event = {
                    "type": "step",
                    "node": node,
                    "ms": round((now - last) * 1000),
                    "data": change,
                }
                last = now
                yield f"data: {json.dumps(event)}\n\n"
            yield 'data: {"type": "done"}\n\n'
        except Exception:
            # The response has started, so a status code can no longer say this.
            logger.exception("proof run failed")
            yield 'data: {"type": "error"}\n\n'

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@security_router.get("/attacks", summary="Run every built-in attack")
async def attacks(_: CurrentUserId, embeddings: EmbeddingServiceDep) -> list[dict]:
    return await attack_lab.run_all(embeddings)


@security_router.post("/scan", summary="Score your own text")
async def scan(
    payload: ScanRequest, _: CurrentUserId, embeddings: EmbeddingServiceDep
) -> dict:
    return await attack_lab.scan(payload.text, embeddings)
