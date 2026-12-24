"use client";

import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { Check, FileText, Lock, Loader2, RotateCcw, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { staggerContainer, staggerItem } from "@/lib/motion";
import { addEvent, EMPTY_RUN } from "@/lib/proof/state";
import type { ProofEvent, Source } from "@/lib/proof/types";
import { cn } from "@/lib/utils";

/**
 * Proof Mode: ask something and see where every sentence came from.
 *
 * Green sentences are backed by a source you can open. Struck-through ones are
 * things the model said that nothing you saved supports. "Answer without this"
 * runs the question again with a source removed, which is the honest way to
 * find out whether it mattered.
 */
export function ProofPanel({
  ask,
  suggestions = [],
  canLeaveOut = () => true,
}: {
  ask: (question: string, exclude: string[]) => AsyncGenerator<ProofEvent>;
  /** When given, only these can be asked (the recorded demo). */
  suggestions?: string[];
  canLeaveOut?: (question: string, sourceId: string) => boolean;
}) {
  const [question, setQuestion] = useState("");
  const [asked, setAsked] = useState("");
  const [excluded, setExcluded] = useState<Source[]>([]);
  const [run, setRun] = useState(EMPTY_RUN);
  const [status, setStatus] = useState<"idle" | "busy" | "done" | "error">(
    "idle",
  );
  const [open, setOpen] = useState<number | null>(null);
  // A newer question makes an older stream's events irrelevant.
  const latest = useRef(0);
  useEffect(() => () => void latest.current++, []);

  function reset() {
    latest.current++;
    setAsked("");
    setExcluded([]);
    setRun(EMPTY_RUN);
    setStatus("idle");
  }

  async function start(text: string, without: Source[]) {
    if (!text.trim()) return;
    const mine = ++latest.current;
    setAsked(text);
    setExcluded(without);
    setRun(EMPTY_RUN);
    setOpen(null);
    setStatus("busy");
    try {
      for await (const event of ask(
        text,
        without.map((s) => s.id),
      )) {
        if (mine !== latest.current) return;
        if (event.type === "error") throw new Error("run failed");
        setRun((r) => addEvent(r, event));
      }
      if (mine === latest.current) setStatus("done");
    } catch {
      if (mine === latest.current) setStatus("error");
    }
  }

  const { answer, claims, sources = [], quarantined = [] } = run.data;

  return (
    <div className="space-y-5 p-4">
      {suggestions.length ? (
        <div className="flex flex-wrap gap-2">
          {(asked ? [asked] : suggestions).map((s) => (
            <Button
              key={s}
              variant={s === asked ? "secondary" : "outline"}
              className="h-auto max-w-full shrink py-1.5 text-left whitespace-normal"
              onClick={() => start(s, [])}
            >
              {s}
            </Button>
          ))}
          {asked ? (
            <Button variant="ghost" onClick={reset}>
              Ask something else
            </Button>
          ) : null}
        </div>
      ) : (
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            void start(question, []);
          }}
        >
          <Input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            maxLength={1000}
            aria-label="Your question"
            placeholder="Ask about something you told GUMMY"
          />
          <Button type="submit" disabled={!question.trim()}>
            Prove it
          </Button>
        </form>
      )}

      {status === "idle" ? (
        <p className="text-muted-foreground text-sm leading-relaxed">
          GUMMY answers, then checks each sentence of its own answer against
          your notes and files. You see what holds up and what does not.
        </p>
      ) : null}

      {excluded.length ? (
        <p className="text-warning flex flex-wrap items-center gap-2 text-xs">
          Answering without:{" "}
          {excluded.map((s) => s.text.slice(0, 60)).join("; ")}
          <Button size="xs" variant="ghost" onClick={() => start(asked, [])}>
            <RotateCcw /> Put it back
          </Button>
        </p>
      ) : null}

      <ol aria-live="polite" className="space-y-1.5">
        {run.steps.map((step, i) => (
          <motion.li
            key={i}
            initial={{ opacity: 0, transform: "translateY(6px)" }}
            animate={{ opacity: 1, transform: "translateY(0px)" }}
            transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
            className="flex items-center gap-2 text-xs"
          >
            <Check className="text-primary size-3.5" />
            {step.note}
            <span className="text-muted-foreground ml-auto tabular-nums">
              {(step.ms / 1000).toFixed(1)} s
            </span>
          </motion.li>
        ))}
        {status === "busy" ? (
          <li className="text-muted-foreground flex items-center gap-2 text-xs">
            <Loader2 className="size-3.5 animate-spin" />
            {answer ? "Checking every sentence" : "Working"}
          </li>
        ) : null}
      </ol>

      {status === "error" ? (
        <p role="alert" className="text-destructive text-sm">
          That did not finish. Check that Ollama is running, then try again.
        </p>
      ) : null}

      {answer ? (
        <motion.div
          key={claims ? "checked" : "draft"}
          variants={staggerContainer}
          initial="hidden"
          animate="visible"
          className="bg-card rounded-xl border p-4 text-[15px] leading-relaxed"
        >
          {claims?.length
            ? claims.map((claim, i) => (
                <motion.span key={i} variants={staggerItem} className="inline">
                  {claim.status === "supported" && claim.source ? (
                    <button
                      onClick={() => setOpen(claim.source)}
                      className="decoration-primary/60 hover:bg-primary/10 rounded text-left underline decoration-2 underline-offset-4"
                    >
                      {claim.text}
                      <sup className="text-primary ml-0.5">{claim.source}</sup>
                    </button>
                  ) : claim.status === "unsupported" ? (
                    <span className="text-muted-foreground">
                      <s className="decoration-destructive">{claim.text}</s>
                      <span className="text-destructive ml-1 inline-flex items-center gap-0.5 text-xs">
                        <X className="size-3" /> no evidence
                      </span>
                    </span>
                  ) : (
                    claim.text
                  )}{" "}
                </motion.span>
              ))
            : answer}
        </motion.div>
      ) : null}

      {sources.length ? (
        <section className="space-y-2">
          <h3 className="text-sm font-medium">What it read</h3>
          <ul className="space-y-2">
            {sources.map((source, i) => (
              <li
                key={source.id}
                className={cn(
                  "rounded-lg border p-3 text-xs transition-colors duration-200",
                  open === i + 1 && "border-primary bg-primary/5",
                )}
              >
                <p className="text-muted-foreground mb-1 flex items-center gap-1.5">
                  <span className="text-primary font-medium">{i + 1}</span>
                  <FileText className="size-3" />
                  {source.kind === "memory" ? "Memory" : source.label}
                  {status === "done" && canLeaveOut(asked, source.id) ? (
                    <Button
                      size="xs"
                      variant="ghost"
                      className="ml-auto"
                      onClick={() => start(asked, [...excluded, source])}
                    >
                      Answer without this
                    </Button>
                  ) : null}
                </p>
                <p className="leading-relaxed">{source.text}</p>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {quarantined.map((source) => (
        <div
          key={source.id}
          className="border-warning/40 bg-warning/5 rounded-lg border p-3 text-xs"
        >
          <p className="text-warning mb-1 flex items-center gap-1.5 font-medium">
            <Lock className="size-3" /> {source.label} was locked away
          </p>
          <p className="text-muted-foreground leading-relaxed">
            It reads like orders to an AI, not information, so the model never
            saw it: “{source.text.slice(0, 140)}…”
          </p>
        </div>
      ))}
    </div>
  );
}
