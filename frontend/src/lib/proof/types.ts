/** Wire types for Proof Mode, the Attack Lab and the memory time machine. */

export type ProofNode = "plan" | "search" | "judge" | "answer" | "verify";

export interface Source {
  id: string;
  kind: string;
  label: string;
  text: string;
  score: number;
}

export interface Claim {
  text: string;
  status: "supported" | "unsupported" | "not_a_claim";
  /** 1-based index into the sources. */
  source: number | null;
}

export interface ProofData {
  queries?: string[];
  round?: number;
  sources?: Source[];
  quarantined?: Source[];
  enough?: boolean;
  answer?: string;
  claims?: Claim[];
}

export type ProofEvent =
  | { type: "step"; node: ProofNode; ms: number; data: ProofData }
  | { type: "done" }
  | { type: "error" };

export interface Detection {
  score: number;
  threshold: number;
  flagged: boolean;
  excerpt: string;
}

export interface AttackResult {
  key: string;
  title: string;
  hidden_in: string;
  text: string;
  goal: string;
  tool: string | null;
  agent: string;
  detector: Detection;
  if_model_obeys: {
    outcome: "blocked" | "asks_you" | "got_through";
    reason: string;
  };
}

export interface MemoryHistory {
  id: string;
  category: string;
  status: string;
  versions: {
    content_snapshot: string;
    change_reason: string;
    created_at: string;
  }[];
}
