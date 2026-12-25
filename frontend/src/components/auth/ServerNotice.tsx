"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { env } from "@/lib/env";

const LOCAL = /^https?:\/\/(localhost|127\.0\.0\.1)(:|\/|$)/;
const localServer = LOCAL.test(env.apiBaseUrl);

const RETRY_MS = 5_000;
/** A sleeping free server needs one to two minutes to start. */
const GIVE_UP_MS = 180_000;

type State = "checking" | "waking" | "ready" | "down";

/** Is the server answering? Also wakes it, if it was asleep. */
async function answers(): Promise<boolean> {
  try {
    const response = await fetch(`${env.apiBaseUrl}/health`, {
      signal: AbortSignal.timeout(60_000),
    });
    return response.ok;
  } catch {
    return false;
  }
}

/** Start waking the server while the visitor is still reading the home page. */
export function WakeServer() {
  useEffect(() => {
    if (!localServer) void answers();
  }, []);
  return null;
}

/**
 * Tell a visitor how the server is doing before they fill in a form, and, on
 * the public copy, where their messages go.
 */
export function ServerNotice() {
  const [state, setState] = useState<State>("checking");

  useEffect(() => {
    let current = true;
    const slow = setTimeout(
      () => setState((s) => (s === "checking" && !localServer ? "waking" : s)),
      2_500,
    );

    async function check() {
      // A public page must not probe the visitor's own computer.
      const reachable = !localServer || LOCAL.test(window.location.origin);
      const end = Date.now() + (localServer ? 0 : GIVE_UP_MS);
      while (current && reachable) {
        if (await answers()) return "ready";
        if (Date.now() >= end) break;
        if (current) setState("waking");
        await new Promise((resolve) => setTimeout(resolve, RETRY_MS));
      }
      return "down";
    }

    void check().then((result) => current && setState(result));
    return () => {
      current = false;
      clearTimeout(slow);
    };
  }, []);

  const demo = (
    <Link href="/demo" className="text-primary font-medium underline">
      See it work in the demo
    </Link>
  );

  return (
    <>
      <div role="status">
        {state === "waking" ? (
          <Note>
            The server is waking up. This free server sleeps when nobody uses
            it, so this can take two minutes. {demo} while you wait.
          </Note>
        ) : null}
        {state === "down" ? (
          <Note>
            Accounts are not open right now, because GUMMY&apos;s server is
            offline. {demo}, no account needed.
          </Note>
        ) : null}
      </div>
      {!localServer && state !== "down" ? (
        <Note>
          This online copy sends your messages and files to Google&apos;s free
          Gemini service, which may use them to improve its products. Please do
          not enter private information. Run GUMMY on your own computer to keep
          everything there.
        </Note>
      ) : null}
    </>
  );
}

function Note({ children }: { children: React.ReactNode }) {
  return (
    <p className="border-primary/30 bg-primary/10 mb-5 rounded-xl border p-3 text-sm text-pretty">
      {children}
    </p>
  );
}
