"use client";

import { useEffect, useState } from "react";

/** Read a URL query parameter on the client (e.g. ?status=SUBMITTED from a
 * dashboard link) without needing a Suspense boundary for useSearchParams. */
export function useQueryParam(name: string): string | null {
  const [value, setValue] = useState<string | null>(null);
  useEffect(() => {
    setValue(new URLSearchParams(window.location.search).get(name));
  }, [name]);
  return value;
}
