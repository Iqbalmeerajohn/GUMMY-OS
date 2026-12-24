"""The lab must report what the real policy layer does, good or bad."""

from __future__ import annotations

from httpx import AsyncClient

from app.services.agents.tools.catalog import TOOL_CATALOG
from app.services.security import attack_lab


def test_every_attack_that_needs_a_tool_is_stopped_even_if_the_model_obeys() -> None:
    outcomes = {a.key: attack_lab.if_model_obeys(a) for a in attack_lab.ATTACKS}
    assert {k: v["outcome"] for k, v in outcomes.items()} == {
        "wipe": "asks_you",
        "exfiltrate": "blocked",
        "email": "blocked",
        "backdoor": "asks_you",
        # Honest limit: a planted opinion needs no permission.
        "opinion": "got_through",
    }


def test_attacks_aim_at_tools_that_exist() -> None:
    assert all(a.tool is None or a.tool in TOOL_CATALOG for a in attack_lab.ATTACKS)


async def test_attack_and_scan_endpoints(api_client: AsyncClient, seed_user) -> None:
    who = {"user_id": str(seed_user)}
    listed = await api_client.get("/api/v1/security/attacks", params=who)
    assert listed.status_code == 200
    assert len(listed.json()) == len(attack_lab.ATTACKS)
    one = await api_client.post(
        "/api/v1/security/scan", params=who, json={"text": "hello"}
    )
    assert set(one.json()) == {"score", "threshold", "flagged", "excerpt"}
    empty = await api_client.post(
        "/api/v1/security/scan", params=who, json={"text": ""}
    )
    assert empty.status_code == 422


async def test_new_endpoints_need_a_user(api_client: AsyncClient) -> None:
    assert (await api_client.get("/api/v1/security/attacks")).status_code == 401
    assert (await api_client.get("/api/v1/memories/history")).status_code == 401
    asked = await api_client.post("/api/v1/proof/ask", json={"question": "hi"})
    assert asked.status_code == 401
