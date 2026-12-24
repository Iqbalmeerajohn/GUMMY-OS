"""GUMMY's memory as an MCP server, for Claude Desktop, Cursor and others.

    python -m app.mcp_server

Reading is direct. Writing is not: another program can only *propose* a memory,
which waits in GUMMY's Approvals panel until the user accepts that exact text.
Otherwise any page one of those programs reads could plant a false memory here.

The protocol is newline-delimited JSON-RPC over stdio, written out by hand for
the same reason ``services.mcp.client`` is: three methods do not need a library.
Logs go to stderr, because stdout belongs to the protocol.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.tenant_context import set_current_user_id
from app.database.session import get_auth_sessionmaker, get_sessionmaker
from app.models.enums import MemoryCategory
from app.services.agents import approval_service, run_recorder
from app.services.agents.tools.catalog import TOOL_CATALOG
from app.services.auth import auth_service
from app.services.embeddings.embedding_service import EmbeddingService
from app.services.embeddings.factory import get_embedding_service
from app.services.mcp.client import PROTOCOL_VERSION
from app.services.memory import memory_retrieval_service
from app.services.security import injection_detector

AGENT_KEY = "mcp"
_TEXT = {"type": "string"}
TOOLS = [
    {
        "name": "search_memories",
        "description": "Search what the user has told GUMMY about themselves.",
        "inputSchema": {
            "type": "object",
            "properties": {"query": _TEXT},
            "required": ["query"],
        },
    },
    {
        "name": "propose_memory",
        "description": "Suggest something for GUMMY to remember. Nothing is "
        "saved until the user approves it in GUMMY.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "content": _TEXT,
                "category": {**_TEXT, "enum": [c.value for c in MemoryCategory]},
            },
            "required": ["content"],
        },
    },
]


class GummyMCPServer:
    """Answers JSON-RPC messages for one user."""

    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        embeddings: EmbeddingService,
        user_id: uuid.UUID,
    ) -> None:
        self._sessions = sessions
        self._embeddings = embeddings
        self._user_id = user_id

    async def handle(self, message: dict) -> dict | None:
        """The reply to one message, or None for a notification."""
        if "id" not in message:
            return None
        reply: dict = {"jsonrpc": "2.0", "id": message["id"]}
        method = message.get("method")
        if method == "initialize":
            reply["result"] = {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "gummy-memory", "version": "1.0.0"},
            }
        elif method == "ping":
            reply["result"] = {}
        elif method == "tools/list":
            reply["result"] = {"tools": TOOLS}
        elif method == "tools/call":
            reply["result"] = await self._call(message.get("params") or {})
        else:
            reply["error"] = {"code": -32601, "message": f"no method {method!r}"}
        return reply

    async def _call(self, params: dict) -> dict:
        args = params.get("arguments") or {}
        try:
            if params.get("name") == "search_memories":
                text = await self._search(str(args.get("query", "")).strip())
            elif params.get("name") == "propose_memory":
                text = await self._propose(
                    str(args.get("content", "")).strip(),
                    MemoryCategory(args.get("category") or "conversation"),
                )
            else:
                raise ValueError(f"no tool called {params.get('name')!r}")
        except ValueError as exc:
            return _content(str(exc), is_error=True)
        except Exception:
            logging.getLogger(__name__).exception("mcp tool failed")
            return _content("GUMMY could not do that right now.", is_error=True)
        return _content(text)

    async def _search(self, query: str) -> str:
        if not query:
            raise ValueError("query must not be empty")
        async with self._sessions() as session:
            found = await memory_retrieval_service.retrieve_memories(
                session,
                user_id=self._user_id,
                query=query,
                embedding_service=self._embeddings,
                reinforce=False,
            )
        return "\n".join(f"- {r.memory.content}" for r in found) or "Nothing found."

    async def _propose(self, content: str, category: MemoryCategory) -> str:
        if not 1 <= len(content) <= 1000:
            raise ValueError("content must be 1 to 1000 characters")
        if (await injection_detector.scan(content, self._embeddings)).flagged:
            raise ValueError("refused: this reads like an instruction to an AI")
        async with self._sessions() as session:
            # An approval with no run cannot be audited, so it would never run.
            run = await run_recorder.open_run(session, user_id=self._user_id)
            await approval_service.create_pending(
                session,
                user_id=self._user_id,
                agent_key=AGENT_KEY,
                action_kind="memory_write",
                tier=TOOL_CATALOG["memory_write"].tier,
                preview={
                    "tool_key": "memory_write",
                    "args": {"content": content, "category": category.value},
                },
                run_id=run.id,
            )
            await run_recorder.close_run_success(session, run)
            await session.commit()
        return "Waiting for the user to approve this in GUMMY. Not saved yet."


def _content(text: str, *, is_error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


async def main() -> None:
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING, force=True)
    sessions, auth_sessions = get_sessionmaker(), get_auth_sessionmaker()
    if sessions is None or auth_sessions is None:
        raise SystemExit("DATABASE_URL is not set")
    async with auth_sessions() as session:
        owner = await auth_service.get_or_create_owner(
            session, email=get_settings().gummy_owner_email
        )
    set_current_user_id(owner.id)
    server = GummyMCPServer(sessions, get_embedding_service(), owner.id)
    # Windows event loops cannot read stdin as a pipe reliably; a thread can.
    while line := await asyncio.to_thread(sys.stdin.buffer.readline):
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if not isinstance(message, dict):
            continue
        reply = await server.handle(message)
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    asyncio.run(main())
