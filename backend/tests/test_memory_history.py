"""Time machine: the history has every version, and no one else's."""

from __future__ import annotations

from httpx import AsyncClient

from app.models.user import User


async def test_history_records_edit_archive_and_restore(
    api_client: AsyncClient, seed_user, sessionmaker_fixture
) -> None:
    who = {"user_id": str(seed_user)}
    url = "/api/v1/memories"
    made = await api_client.post(
        url, params=who, json={"category": "career", "content": "Works in Chennai"}
    )
    one = f"{url}/{made.json()['id']}"
    await api_client.patch(one, params=who, json={"content": "Works in Bengaluru"})
    await api_client.post(f"{one}/archive", params=who)
    await api_client.post(f"{one}/restore", params=who)

    [memory] = (await api_client.get(f"{url}/history", params=who)).json()
    assert [v["change_reason"] for v in memory["versions"]] == [
        "created",
        "edited",
        "archived",
        "reinforced",
    ]
    assert memory["versions"][0]["content_snapshot"] == "Works in Chennai"
    assert memory["status"] == "active"

    async with sessionmaker_fixture() as session:
        other = User(email="other@example.com")
        session.add(other)
        await session.commit()
    theirs = await api_client.get(f"{url}/history", params={"user_id": str(other.id)})
    assert theirs.json() == []

    await api_client.delete(one, params=who)
    assert (await api_client.get(f"{url}/history", params=who)).json() == []
