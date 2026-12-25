"""Per-visitor limits for a server that strangers can reach.

Only on in production. One small machine answers everyone, so a single visitor
must not be able to guess passwords, create endless accounts or keep the model
busy for the whole day.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import Callable

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

# path ending -> (requests, seconds). The first match wins.
LIMITS = (
    ("/auth/signup", 5, 3600),
    ("/auth/login", 10, 300),
    ("/auth/forgot-password", 5, 3600),
    ("/auth/reset-password", 10, 3600),
    ("/messages", 20, 600),
    ("/messages/stream", 20, 600),
    ("/files/upload", 10, 3600),
)
MAX_VISITORS = 10_000


class RateLimitMiddleware:
    """Sliding window, kept in memory.

    ponytail: correct for one process, which is what this deployment runs. Move
    the counts to Postgres or Redis before adding a second worker.
    """

    def __init__(
        self,
        app: ASGIApp,
        ip_header: str | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.app = app
        self._ip_header = ip_header.lower().encode() if ip_header else None
        self._clock = clock
        self._seen: dict[tuple[str | bytes, str], deque[float]] = defaultdict(deque)

    def _wait(self, client: str | bytes, path: str) -> int:
        """Seconds until this request is allowed. Zero means go ahead."""
        rule = next((r for r in LIMITS if path.rstrip("/").endswith(r[0])), None)
        if rule is None:
            return 0
        ending, count, seconds = rule
        now = self._clock()
        times = self._seen[(client, ending)]
        while times and times[0] <= now - seconds:
            times.popleft()
        if len(times) >= count:
            return int(times[0] + seconds - now) + 1
        times.append(now)
        if len(self._seen) > MAX_VISITORS:
            self._seen.pop(next(iter(self._seen)))
        return 0

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] == "POST":
            client = (scope.get("client") or ("unknown",))[0]
            if self._ip_header:
                client = dict(scope["headers"]).get(self._ip_header, client)
            if wait := self._wait(client, scope["path"]):
                response = JSONResponse(
                    {"detail": f"Too many requests. Try again in {wait} seconds."},
                    status_code=429,
                    headers={"Retry-After": str(wait)},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
