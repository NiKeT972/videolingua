"use client";

import { useSyncExternalStore } from "react";
import { api, type Health } from "./api";

/**
 * One shared health poll for the whole page. The API runs on a free host that sleeps when
 * idle; the first request wakes it, which takes up to a minute. Instead of showing an error,
 * keep retrying and tell the visitor what is happening.
 */
export type ServerState =
  | { phase: "checking" }
  | { phase: "waking"; since: number }
  | { phase: "ready"; health: Health }
  | { phase: "down" };

let state: ServerState = { phase: "checking" };
const listeners = new Set<() => void>();
let started = false;

function set(next: ServerState) {
  state = next;
  listeners.forEach((l) => l());
}

async function poll(firstAttemptAt: number) {
  try {
    const health = await api.health();
    set({ phase: "ready", health });
  } catch {
    const waited = Date.now() - firstAttemptAt;
    if (waited > 150_000) return set({ phase: "down" });
    set({ phase: "waking", since: firstAttemptAt });
    setTimeout(() => poll(firstAttemptAt), 4000);
  }
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  if (!started) {
    started = true;
    poll(Date.now());
  }
  return () => listeners.delete(listener);
}

export function retryHealth() {
  set({ phase: "checking" });
  poll(Date.now());
}

const SERVER_SNAPSHOT: ServerState = { phase: "checking" };

export function useHealth(): ServerState {
  // Both snapshots must return stable objects, or React re-renders in a loop.
  return useSyncExternalStore(subscribe, () => state, () => SERVER_SNAPSHOT);
}
