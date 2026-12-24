"""Yellow tool: save one memory, after the user approves its exact wording."""

from __future__ import annotations

from app.models.enums import MemoryCategory
from app.schemas.memory import MemoryCreate
from app.services.agents.tools.context import ToolContext
from app.services.memory import memory_service


async def execute(context: ToolContext, args: dict) -> dict:
    """Store ``args['content']`` verbatim: it is what the user agreed to."""
    memory = await memory_service.create_memory(
        context.session,
        user_id=context.user_id,
        payload=MemoryCreate(
            category=MemoryCategory(args.get("category") or "conversation"),
            content=str(args.get("content", "")),
        ),
        consolidate=False,
    )
    return {"memory_id": str(memory.id)}
