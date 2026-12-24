import type { MemoryHistory, ProofData, ProofEvent, ProofNode } from "./types";

export interface ProofRun {
  steps: { node: ProofNode; ms: number; note: string }[];
  data: ProofData;
}

export const EMPTY_RUN: ProofRun = { steps: [], data: {} };

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

function describe(node: ProofNode, data: ProofData): string {
  switch (node) {
    case "plan":
      return `Planned ${plural(data.queries?.length ?? 0, "search").replace("searchs", "searches")}`;
    case "search": {
      const held = data.quarantined?.length ?? 0;
      const found = `Found ${plural(data.sources?.length ?? 0, "source")}`;
      return held ? `${found}, locked away ${held}` : found;
    }
    case "judge":
      return data.enough
        ? "Enough to answer"
        : data.queries
          ? "Not enough, searching again"
          : "Nothing to go on";
    case "answer":
      return "Wrote the answer";
    case "verify": {
      const claims = data.claims?.filter((c) => c.status !== "not_a_claim");
      return `Checked ${plural(claims?.length ?? 0, "claim")}`;
    }
  }
}

/** Fold one backend event into what the panel shows. */
export function addEvent(run: ProofRun, event: ProofEvent): ProofRun {
  if (event.type !== "step") return run;
  const { node, ms, data } = event;
  return {
    steps: [...run.steps, { node, ms, note: describe(node, data) }],
    data: {
      ...run.data,
      ...data,
      quarantined: [
        ...(run.data.quarantined ?? []),
        ...(data.quarantined ?? []),
      ],
    },
  };
}

export interface MemoryThen {
  id: string;
  category: string;
  content: string;
  /** What it says today, when that is different. */
  now: string | null;
  since: number;
}

/** What GUMMY knew at a moment: the latest version of each memory by then. */
export function knownAt(history: MemoryHistory[], when: number): MemoryThen[] {
  return history.flatMap((memory) => {
    const past = memory.versions.filter(
      (v) => Date.parse(v.created_at) <= when,
    );
    const then = past.at(-1);
    if (!then || then.change_reason === "archived") return [];
    const latest = memory.versions.at(-1)!;
    return [
      {
        id: memory.id,
        category: memory.category,
        content: then.content_snapshot,
        now:
          latest.content_snapshot === then.content_snapshot
            ? null
            : latest.content_snapshot,
        since: Date.parse(then.created_at),
      },
    ];
  });
}

/** Every moment something changed, oldest first, without repeats. */
export function changeDates(history: MemoryHistory[]): number[] {
  const all = history.flatMap((m) =>
    m.versions.map((v) => Date.parse(v.created_at)),
  );
  return [...new Set(all)].sort((a, b) => a - b);
}
