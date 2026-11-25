"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { ListParams, PaginatedResponse } from "@/types";
import { useLiveRefresh } from "@/hooks/useLiveRefresh";

const DEFAULT_PAGE_SIZE = 20;

export function usePaginatedList<T>(
  fetcher: (params: ListParams) => Promise<PaginatedResponse<T>>,
  extraParams: ListParams = {},
  initialSearch = ""
) {
  const [page, setPage] = useState(1);
  const [pageSize] = useState(DEFAULT_PAGE_SIZE);
  const [search, setSearch] = useState(initialSearch);
  const [items, setItems] = useState<T[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // `extraParams` is very often passed as a fresh object/{} literal on every
  // render by callers (or defaults to {} here), which — as a raw dependency —
  // gave reload() a new identity every render, re-triggered the effect below,
  // and looped forever (visible as a 429 storm once the backend rate limiter
  // started rejecting the flood). Serializing it gives a stable dependency
  // that only actually changes when the params' values change.
  const extraParamsKey = JSON.stringify(extraParams);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const stableExtraParams = useMemo(() => extraParams, [extraParamsKey]);

  const reload = useCallback(
    (quiet = false) => {
      if (!quiet) {
        setLoading(true);
        setError(null);
      }
      fetcher({ page, page_size: pageSize, search: search || undefined, ...stableExtraParams })
        .then((res) => {
          setItems(res.items ?? []);
          setTotal(res.total ?? 0);
          if (quiet) setError(null);
        })
        .catch((e: Error) => {
          if (!quiet) setError(e.message);
        })
        .finally(() => {
          if (!quiet) setLoading(false);
        });
    },
    [fetcher, page, pageSize, search, stableExtraParams]
  );

  // Someone changed data elsewhere → refresh this list without a spinner.
  useLiveRefresh(() => reload(true));

  useEffect(() => {
    reload();
  }, [reload]);

  const reloadNow = useCallback(() => reload(), [reload]);

  useEffect(() => {
    setPage(1);
  }, [search]);

  return {
    items,
    total,
    page,
    pageSize,
    setPage,
    search,
    setSearch,
    loading,
    error,
    reload: reloadNow,
  };
}
