"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";

import { Skeleton } from "@/components/ui/skeleton";
import { gummySpring } from "@/lib/motion";
import { changeDates, knownAt } from "@/lib/proof/state";
import type { MemoryHistory } from "@/lib/proof/types";

const day = (ms: number) =>
  new Date(ms).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });

/**
 * Drag back in time to see what GUMMY knew on that day.
 *
 * The slider steps through moments something changed, not through days, so
 * every notch shows a difference.
 */
export function TimeMachine({
  load,
}: {
  load: () => Promise<MemoryHistory[]>;
}) {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["memory-history"],
    queryFn: load,
  });
  const [picked, setPicked] = useState<number | null>(null);

  if (isLoading) return <Skeleton className="m-4 h-40" />;
  if (isError || !data)
    return (
      <p role="alert" className="text-destructive p-4 text-sm">
        Your history could not be loaded. Close this panel and try again.
      </p>
    );

  const dates = changeDates(data);
  if (!dates.length)
    return (
      <p className="text-muted-foreground p-4 text-sm">
        Nothing to look back on yet. Tell GUMMY something about yourself first.
      </p>
    );

  const last = dates.length - 1;
  const index = Math.min(picked ?? last, last);
  const memories = knownAt(data, dates[index]);

  return (
    <div className="space-y-5 p-4">
      <div className="bg-background sticky top-0 z-10 space-y-2 pb-3">
        <p className="font-display text-2xl">{day(dates[index])}</p>
        <input
          type="range"
          min={0}
          max={last}
          value={index}
          onChange={(e) => setPicked(Number(e.target.value))}
          aria-label="Date"
          aria-valuetext={day(dates[index])}
          className="accent-primary w-full"
        />
        <p className="text-muted-foreground text-xs">
          GUMMY knew {memories.length}{" "}
          {memories.length === 1 ? "thing" : "things"} about you.
        </p>
      </div>
      <ul className="space-y-2">
        <AnimatePresence initial={false} mode="popLayout">
          {memories.map((memory) => (
            <motion.li
              key={memory.id}
              layout
              initial={{ opacity: 0, scale: 0.96 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.96, transition: { duration: 0.12 } }}
              transition={gummySpring}
              className="bg-card rounded-xl border p-3"
            >
              <p className="text-muted-foreground text-xs capitalize">
                {memory.category}, since {day(memory.since)}
              </p>
              <p className="mt-1 text-sm">{memory.content}</p>
              {memory.now ? (
                <p className="text-warning mt-1 text-xs">Now: {memory.now}</p>
              ) : null}
            </motion.li>
          ))}
        </AnimatePresence>
      </ul>
    </div>
  );
}
