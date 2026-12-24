"use client";

import { useState } from "react";
import Link from "next/link";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { motion } from "framer-motion";

import { LivingOrb } from "@/components/brand/LivingOrb";
import { AttackLab } from "@/components/proof/AttackLab";
import { ProofPanel } from "@/components/proof/ProofPanel";
import { TimeMachine } from "@/components/proof/TimeMachine";
import { Button, buttonVariants } from "@/components/ui/button";
import recording from "@/demo/recording.json";
import type {
  AttackResult,
  MemoryHistory,
  ProofEvent,
} from "@/lib/proof/types";
import { cn } from "@/lib/utils";

const runs = recording.runs as {
  question: string;
  exclude: string[];
  events: ProofEvent[];
}[];
const score = recording.score;

const find = (question: string, exclude: string[]) =>
  runs.find(
    (r) => r.question === question && r.exclude.join() === exclude.join(),
  );

/** Play a recorded run back, faster than it happened. */
async function* replay(question: string, exclude: string[]) {
  for (const event of find(question, exclude)?.events ?? []) {
    const ms = event.type === "step" ? event.ms : 0;
    await new Promise((r) => setTimeout(r, Math.min(300 + ms / 8, 900)));
    yield event;
  }
}

const questions = runs.filter((r) => !r.exclude.length).map((r) => r.question);
const loadHistory = async () => recording.history as MemoryHistory[];
const loadAttacks = async () => recording.attacks as AttackResult[];

function Scorecard() {
  const rows: [string, number[]][] = [
    ["Questions answered correctly", score.questions_right],
    ["True statements it accepted", score.true_claims_accepted],
    ["False statements it caught", score.false_claims_rejected],
    ["Attacks it noticed", score.attacks_detected],
    ["Attacks stopped even if fooled", score.attacks_stopped_if_model_obeys],
  ];
  return (
    <div className="space-y-4 p-4">
      <p className="text-muted-foreground text-sm leading-relaxed">
        Measured with one command on a laptop with a 4 GB graphics card, using
        the small free model {score.model}. The set is small and the wording was
        tuned once on these questions, so treat it as a health check, not a
        benchmark.
      </p>
      <dl className="space-y-3">
        {rows.map(([label, [got, total]]) => (
          <div key={label}>
            <div className="flex justify-between text-sm">
              <dt>{label}</dt>
              <dd className="tabular-nums">
                {got} of {total}
              </dd>
            </div>
            <div className="bg-muted mt-1 h-1.5 overflow-hidden rounded-full">
              <motion.div
                className="bg-primary h-full origin-left"
                initial={{ transform: "scaleX(0)" }}
                animate={{ transform: `scaleX(${got / total})` }}
                transition={{ duration: 0.5, ease: [0.23, 1, 0.32, 1] }}
              />
            </div>
          </div>
        ))}
        <div className="flex justify-between text-sm">
          <dt>Usual time for a checked answer</dt>
          <dd className="tabular-nums">{score.median_seconds} s</dd>
        </div>
      </dl>
    </div>
  );
}

const STOPS = [
  {
    title: "Proof",
    line: "Every sentence shows its evidence, or gets crossed out.",
    view: (
      <ProofPanel
        ask={replay}
        suggestions={questions}
        canLeaveOut={(q, id) => Boolean(find(q, [id]))}
      />
    ),
  },
  {
    title: "Time",
    line: "Drag back to see what it knew about Asha on any day.",
    view: <TimeMachine load={loadHistory} />,
  },
  {
    title: "Attack",
    line: "Real tricks against the real defences, including one that works.",
    view: <AttackLab load={loadAttacks} />,
  },
  {
    title: "Score",
    line: "How well it did, misses included.",
    view: <Scorecard />,
  },
];

/**
 * The public demo: a four-stop tour that needs no account and no server.
 *
 * It replays runs recorded by `backend/evals/scorecard.py`, through the same
 * components the app uses. Nothing is generated here, and the page says so.
 */
export function Demo() {
  const [stop, setStop] = useState(0);
  // Its own cache, so recorded data can never show up inside the real app.
  const [client] = useState(() => new QueryClient());
  const next = STOPS[stop + 1];

  return (
    <QueryClientProvider client={client}>
      <main className="mx-auto w-full max-w-2xl px-4 py-8 sm:py-12">
        <header className="flex items-center gap-4">
          <LivingOrb size={52} state="idle" />
          <div>
            <h1 className="font-heading text-2xl font-bold sm:text-3xl">
              Meet GUMMY
            </h1>
            <p className="text-muted-foreground text-sm">
              A private AI that runs on your own computer and proves what it
              says.
            </p>
          </div>
        </header>

        <p className="text-muted-foreground mt-5 rounded-lg border p-3 text-xs leading-relaxed">
          This is a recording from {score.recorded_on}. Asha is an invented
          person. The answers, times and scores are what the model really
          produced, played back faster.
        </p>

        <nav aria-label="Tour" className="mt-6 grid grid-cols-4 gap-1.5">
          {STOPS.map((s, i) => (
            <button
              key={s.title}
              onClick={() => setStop(i)}
              aria-current={i === stop ? "step" : undefined}
              className={cn(
                "rounded-lg px-2 py-2 text-sm font-medium transition-[background-color,color,transform] duration-150 active:scale-[0.97]",
                i === stop
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted text-muted-foreground hover:text-foreground",
              )}
            >
              {s.title}
            </button>
          ))}
        </nav>
        <p className="mt-4 px-4 text-lg font-medium text-balance">
          {STOPS[stop].line}
        </p>

        <div key={stop}>{STOPS[stop].view}</div>

        <footer className="mt-6 flex flex-wrap items-center gap-3 border-t px-4 pt-6">
          {next ? (
            <Button size="lg" onClick={() => setStop(stop + 1)}>
              Next: {next.title}
            </Button>
          ) : null}
          <Link
            href="https://github.com/Iqbalmeerajohn/GUMMY-OS"
            className={buttonVariants({ variant: "outline", size: "lg" })}
          >
            See the code
          </Link>
        </footer>
      </main>
    </QueryClientProvider>
  );
}
