"use client";

import { useEffect, useRef } from "react";
import { LIVE_EVENT, type LiveDetail } from "@/lib/live";

/** Calls `refresh` (quietly — no loading spinner please) whenever data
 * changed on the server. Pass `enabled=false` to pause, e.g. while a form is
 * being edited. */
export function useLiveRefresh(refresh: () => void, enabled = true) {
  const fn = useRef(refresh);
  fn.current = refresh;

  useEffect(() => {
    if (!enabled) return;
    const onLive = (e: Event) => {
      if ((e as CustomEvent<LiveDetail>).detail?.changed) fn.current();
    };
    window.addEventListener(LIVE_EVENT, onLive);
    return () => window.removeEventListener(LIVE_EVENT, onLive);
  }, [enabled]);
}
