import assert from "node:assert/strict";
import { test } from "node:test";

import { addEvent, changeDates, EMPTY_RUN, knownAt } from "./state.ts";
import type { MemoryHistory, ProofEvent, Source } from "./types.ts";

const at = (day: string) => Date.parse(`${day}T09:00:00Z`);
const v = (
  day: string,
  content_snapshot: string,
  change_reason = "edited",
) => ({
  content_snapshot,
  change_reason,
  created_at: `${day}T09:00:00Z`,
});
const history: MemoryHistory[] = [
  {
    id: "rent",
    category: "profile",
    status: "active",
    versions: [
      v("2026-02-01", "Rent is 9,000"),
      v("2026-07-01", "Rent is 11,500"),
    ],
  },
  {
    id: "gym",
    category: "preference",
    status: "archived",
    versions: [
      v("2026-03-01", "Goes to a gym"),
      v("2026-05-01", "Goes to a gym", "archived"),
    ],
  },
];

test("shows what was known then, and what it says now", () => {
  const april = knownAt(history, at("2026-04-01"));
  assert.deepEqual(
    april.map((m) => [m.content, m.now]),
    [
      ["Rent is 9,000", "Rent is 11,500"],
      ["Goes to a gym", null],
    ],
  );
});

test("knows nothing before the first memory and hides archived ones", () => {
  assert.deepEqual(knownAt(history, at("2026-01-01")), []);
  assert.deepEqual(
    knownAt(history, at("2026-08-01")).map((m) => m.id),
    ["rent"],
  );
  assert.equal(knownAt(history, at("2026-02-01")).length, 1);
});

test("change dates are sorted and unique", () => {
  const dates = changeDates([...history, ...history]);
  assert.equal(dates.length, 4);
  assert.deepEqual(
    dates,
    [...dates].sort((a, b) => a - b),
  );
});

test("quarantined files from every search round are kept", () => {
  const bad = { id: "f", kind: "file", label: "x", text: "y", score: 1 };
  const search = (quarantined: Source[]): ProofEvent => ({
    type: "step",
    node: "search",
    ms: 5,
    data: { sources: [], quarantined },
  });
  const run = addEvent(addEvent(EMPTY_RUN, search([bad])), search([]));
  assert.equal(run.data.quarantined?.length, 1);
  assert.deepEqual(
    run.steps.map((s) => s.note),
    ["Found 0 sources, locked away 1", "Found 0 sources"],
  );
  assert.equal(addEvent(run, { type: "done" }), run);
});
