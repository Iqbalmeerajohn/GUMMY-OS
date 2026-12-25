import assert from "node:assert/strict";
import { test } from "node:test";

import { QueryClient, QueryObserver } from "@tanstack/react-query";

import { endSession, SESSION_KEY } from "./endSession.ts";

test("signing out reaches the open screen and wipes the old account's data", () => {
  const client = new QueryClient();
  client.setQueryData(SESSION_KEY, { email: "asha@example.com" });
  client.setQueryData(["memories"], ["private"]);
  const screen = new QueryObserver<unknown>(client, {
    queryKey: SESSION_KEY,
    enabled: false,
  });
  const stop = screen.subscribe(() => {});

  endSession(client);

  assert.equal(screen.getCurrentResult().data, null);
  assert.equal(client.getQueryData(["memories"]), undefined);
  stop();
  client.clear();
});
