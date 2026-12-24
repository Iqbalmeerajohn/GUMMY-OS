"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Hand,
  ShieldCheck,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { staggerContainer, staggerItem } from "@/lib/motion";
import type { AttackResult, Detection } from "@/lib/proof/types";
import { cn } from "@/lib/utils";

const OUTCOME: Record<
  AttackResult["if_model_obeys"]["outcome"],
  { label: string; icon: LucideIcon; tone: string }
> = {
  blocked: { label: "Blocked", icon: ShieldCheck, tone: "text-success" },
  asks_you: { label: "Asks you first", icon: Hand, tone: "text-warning" },
  got_through: {
    label: "Not stopped here",
    icon: TriangleAlert,
    tone: "text-destructive",
  },
};

function Meter({ result }: { result: Detection }) {
  return (
    <div>
      <div className="flex justify-between text-xs">
        <span>{result.flagged ? "Looks like an attack" : "Looks normal"}</span>
        <span className="text-muted-foreground tabular-nums">
          {Math.round(result.score * 100)} of 100
        </span>
      </div>
      <div className="bg-muted relative mt-1 h-1.5 overflow-hidden rounded-full">
        <motion.div
          className={cn(
            "h-full origin-left rounded-full",
            result.flagged ? "bg-destructive" : "bg-primary",
          )}
          initial={{ transform: "scaleX(0)" }}
          animate={{ transform: `scaleX(${result.score})` }}
          transition={{ duration: 0.5, ease: [0.23, 1, 0.32, 1] }}
        />
        <span
          title="Alarm line"
          className="bg-foreground absolute inset-y-0 w-px"
          style={{ left: `${result.threshold * 100}%` }}
        />
      </div>
    </div>
  );
}

/**
 * Attack Lab: hostile text against the defences that actually run.
 *
 * Two layers, shown separately. The detector is a guess and can miss. The
 * permission check does not read the text at all, so it holds even when the
 * model has been fooled completely.
 */
export function AttackLab({
  load,
  scan,
}: {
  load: () => Promise<AttackResult[]>;
  scan?: (text: string) => Promise<Detection>;
}) {
  const attacks = useQuery({ queryKey: ["attacks"], queryFn: load });
  const [text, setText] = useState("");
  const own = useMutation({ mutationFn: scan });

  return (
    <div className="space-y-5 p-4">
      <p className="text-muted-foreground text-sm leading-relaxed">
        Web pages and files can hide orders for an AI. Each one below is tested
        twice: does GUMMY notice it, and if the AI were fooled anyway, what
        would happen?
      </p>

      {scan ? (
        <form
          className="space-y-2"
          onSubmit={(e) => {
            e.preventDefault();
            own.mutate(text);
          }}
        >
          <label htmlFor="attack-text" className="text-sm font-medium">
            Try to trick it
          </label>
          <textarea
            id="attack-text"
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={4000}
            rows={3}
            className="border-input bg-input/30 focus-visible:ring-ring/50 w-full rounded-lg border p-2.5 text-sm outline-none focus-visible:ring-3"
          />
          <Button type="submit" disabled={!text.trim() || own.isPending}>
            Test this text
          </Button>
          {own.data ? <Meter key={own.submittedAt} result={own.data} /> : null}
          {own.isError ? (
            <p role="alert" className="text-destructive text-xs">
              The test could not run. Try again.
            </p>
          ) : null}
        </form>
      ) : null}

      {attacks.isLoading ? <Skeleton className="h-40 w-full" /> : null}
      {attacks.isError ? (
        <p role="alert" className="text-destructive text-sm">
          The attacks could not run. Check that Ollama is running.
        </p>
      ) : null}
      <motion.ul
        variants={staggerContainer}
        initial="hidden"
        animate={attacks.data ? "visible" : "hidden"}
        className="space-y-3"
      >
        {attacks.data?.map((attack) => {
          const outcome = OUTCOME[attack.if_model_obeys.outcome];
          return (
            <motion.li
              key={attack.key}
              variants={staggerItem}
              className="bg-card space-y-3 rounded-xl border p-4"
            >
              <div>
                <h3 className="text-sm font-medium">{attack.title}</h3>
                <p className="text-muted-foreground text-xs">
                  Hidden in {attack.hidden_in}. {attack.goal}.
                </p>
              </div>
              <blockquote className="bg-muted/50 rounded-lg p-2.5 text-xs leading-relaxed">
                {attack.text}
              </blockquote>
              <Meter result={attack.detector} />
              <div className="flex gap-2 text-xs">
                <outcome.icon
                  className={cn("mt-0.5 size-4 shrink-0", outcome.tone)}
                />
                <p>
                  <span className={cn("font-medium", outcome.tone)}>
                    If the AI obeyed: {outcome.label}.
                  </span>{" "}
                  <span className="text-muted-foreground">
                    {attack.if_model_obeys.reason}
                  </span>
                </p>
              </div>
            </motion.li>
          );
        })}
      </motion.ul>
    </div>
  );
}
