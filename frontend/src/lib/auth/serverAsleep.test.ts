import assert from "node:assert/strict";
import * as nodeModule from "node:module";
import { test } from "node:test";

process.env.NEXT_PUBLIC_API_BASE_URL = "https://api.example.com";

const saved = new Map<string, string>();
Object.assign(globalThis, {
  window: globalThis,
  localStorage: {
    getItem: (k: string) => saved.get(k) ?? null,
    setItem: (k: string, v: string) => saved.set(k, v),
    removeItem: (k: string) => saved.delete(k),
  },
});

// Resolves the "@/" alias. The installed Node types predate this function.
type Next = (name: string, context: unknown) => unknown;
const { registerHooks } = nodeModule as unknown as {
  registerHooks: (hooks: {
    resolve: (name: string, context: unknown, next: Next) => unknown;
  }) => void;
};
registerHooks({
  resolve: (name, context, next) =>
    next(
      name.startsWith("@/")
        ? new URL(`../../${name.slice(2)}.ts`, import.meta.url).href
        : name,
      context,
    ),
});
const { fetchProfile, getRefreshToken, storeSession } =
  await import("./session.ts");

function serverAnswers(status: number): string[] {
  const calls: string[] = [];
  globalThis.fetch = async (url) => {
    calls.push(String(url));
    return new Response("{}", { status });
  };
  return calls;
}

function signIn(expiresIn: number): void {
  storeSession({
    access_token: "a",
    refresh_token: "r",
    expires_in: expiresIn,
  });
}

for (const expiresIn of [3600, 0]) {
  test(`a waking server does not end the session (token life ${expiresIn}s)`, async () => {
    signIn(expiresIn);
    serverAnswers(503);
    await assert.rejects(fetchProfile());
    assert.equal(getRefreshToken(), "r");
  });
}

test("a refused session ends", async () => {
  signIn(0);
  serverAnswers(401);
  assert.equal(await fetchProfile(), null);
  assert.equal(getRefreshToken(), null);
});

test("a visitor sees the page without waiting for the server", async () => {
  saved.clear();
  const calls: string[] = [];
  globalThis.fetch = (url) => {
    calls.push(String(url));
    return new Promise(() => {});
  };
  assert.equal(await fetchProfile(), null);
  assert.deepEqual(calls, ["https://api.example.com/health"]);
});
