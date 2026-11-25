"use client";

import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { liveApi } from "@/lib/api";
import { LIVE_EVENT, LIVE_INTERVAL_MS, type LiveDetail } from "@/lib/live";

/** Mounted once in the dashboard layout. Polls GET /live and, when the data
 * version moves, refreshes TanStack queries and tells hand-loaded screens
 * (useLiveRefresh / usePaginatedList) to reload. Pauses in background tabs. */
export default function LiveUpdates() {
  const queryClient = useQueryClient();

  useEffect(() => {
    let last: string | null = null;
    let busy = false;
    let stopped = false;

    async function check() {
      if (busy || stopped || document.visibilityState !== "visible") return;
      busy = true;
      try {
        const r = await liveApi.status();
        const changed = last !== null && r.version !== last;
        last = r.version;
        if (changed) queryClient.invalidateQueries();
        window.dispatchEvent(
          new CustomEvent<LiveDetail>(LIVE_EVENT, { detail: { unread_count: r.unread_count, changed } })
        );
      } catch {
        /* offline or signed out — try again next tick */
      } finally {
        busy = false;
      }
    }

    check();
    const t = setInterval(check, LIVE_INTERVAL_MS);
    const onVisible = () => document.visibilityState === "visible" && check();
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("focus", onVisible);
    return () => {
      stopped = true;
      clearInterval(t);
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("focus", onVisible);
    };
  }, [queryClient]);

  return null;
}
