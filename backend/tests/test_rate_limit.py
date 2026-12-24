"""A stranger can use the server, but not use it up."""

from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.core.rate_limit import RateLimitMiddleware


def make_client(clock, address="1.1.1.1"):
    async def ok(request):
        return PlainTextResponse("ok")

    app = Starlette(
        routes=[Route("/{rest:path}", ok, methods=["GET", "POST"])],
    )
    limited = RateLimitMiddleware(app, clock=clock)
    return limited, lambda a=address: TestClient(limited, client=(a, 1))


def test_password_guessing_is_stopped_then_allowed_again():
    now = [0.0]
    _, client = make_client(lambda: now[0])
    codes = [client().post("/api/v1/auth/login").status_code for _ in range(11)]
    assert codes == [200] * 10 + [429]
    now[0] = 301
    assert client().post("/api/v1/auth/login").status_code == 200


def test_one_visitor_does_not_block_another():
    _, client = make_client(lambda: 0.0)
    for _ in range(5):
        client().post("/api/v1/auth/signup")
    assert client().post("/api/v1/auth/signup").status_code == 429
    assert client("2.2.2.2").post("/api/v1/auth/signup").status_code == 200


def test_messages_are_limited_but_reading_is_not():
    _, client = make_client(lambda: 0.0)
    path = "/api/v1/conversations/abc/messages/stream"
    codes = [client().post(path).status_code for _ in range(21)]
    assert codes[-1] == 429
    assert all(client().get(path).status_code == 200 for _ in range(40))


def test_visitors_behind_a_proxy_are_told_apart_by_its_header():
    async def ok(request):
        return PlainTextResponse("ok")

    app = Starlette(routes=[Route("/{rest:path}", ok, methods=["POST"])])
    limited = RateLimitMiddleware(app, ip_header="CF-Connecting-IP", clock=lambda: 0.0)
    client = TestClient(limited)

    def signup(address, **headers):
        headers["CF-Connecting-IP"] = address
        return client.post("/api/v1/auth/signup", headers=headers).status_code

    assert [signup("1.1.1.1") for _ in range(6)] == [200] * 5 + [429]
    assert signup("2.2.2.2") == 200
    assert signup("1.1.1.1", **{"X-Forwarded-For": "9.9.9.9"}) == 429
