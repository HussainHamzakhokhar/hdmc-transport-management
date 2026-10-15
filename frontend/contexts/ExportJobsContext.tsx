"use client";

import {
  createContext, useCallback, useContext, useEffect, useRef, useState, ReactNode,
} from "react";
import { toast } from "sonner";
import { reportsApi } from "@/lib/api";
import { getAccessToken } from "@/lib/auth";
import type { ReportType } from "@/types";

export interface ExportJobRecord {
  jobId: string;
  reportType: ReportType;
  status: "queued" | "processing" | "completed" | "failed";
  downloadUrl?: string;
  dataB64?: string;
  filename?: string;
  seen: boolean;
  createdAt: number;
}

interface ExportJobsContextValue {
  jobs: ExportJobRecord[];
  unreadCount: number;
  queueExport: (reportType: ReportType, filters?: Record<string, string | number | undefined>) => Promise<void>;
  markAllSeen: () => void;
  downloadJob: (job: ExportJobRecord) => void;
}

const STORAGE_KEY = "hdmc:export-jobs";

const ExportJobsContext = createContext<ExportJobsContextValue>({
  jobs: [],
  unreadCount: 0,
  queueExport: async () => {},
  markAllSeen: () => {},
  downloadJob: () => {},
});

function loadStored(): ExportJobRecord[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as ExportJobRecord[]) : [];
  } catch {
    return [];
  }
}

function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export async function downloadExportJob(job: ExportJobRecord) {
  const filename = job.filename ?? `HDMC_${job.reportType}_${new Date().toISOString().slice(0, 10)}.xlsx`;

  // Prefer the already-fetched base64 payload — no extra request, no auth needed.
  if (job.dataB64) {
    const bytes = Uint8Array.from(atob(job.dataB64), (c) => c.charCodeAt(0));
    const blob = new Blob([bytes], {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    });
    saveBlob(blob, filename);
    return;
  }

  // Fallback: the download URL is an authenticated API route, so it must be
  // fetched with the Bearer token rather than opened directly (window.open
  // sends no auth header and silently fails).
  if (job.downloadUrl) {
    const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    const token = getAccessToken();
    const res = await fetch(`${API_BASE}${job.downloadUrl}`, {
      credentials: "include",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error("Download failed");
    saveBlob(await res.blob(), filename);
  }
}

export function ExportJobsProvider({ children }: { children: ReactNode }) {
  const [jobs, setJobs] = useState<ExportJobRecord[]>([]);
  const pollersRef = useRef<Set<string>>(new Set());
  const jobsRef = useRef<ExportJobRecord[]>([]);

  useEffect(() => {
    setJobs(loadStored());
  }, []);

  useEffect(() => {
    jobsRef.current = jobs;
    if (typeof window === "undefined") return;
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(jobs));
  }, [jobs]);

  const updateJob = useCallback((jobId: string, patch: Partial<ExportJobRecord>) => {
    setJobs((prev) => prev.map((j) => (j.jobId === jobId ? { ...j, ...patch } : j)));
  }, []);

  const pollJob = useCallback(async (jobId: string) => {
    if (pollersRef.current.has(jobId)) return;
    pollersRef.current.add(jobId);
    try {
      for (let attempt = 0; attempt < 90; attempt++) {
        const status = (await reportsApi.jobStatus(jobId)) as {
          status: string; download_url?: string; data_b64?: string; filename?: string;
        };
        if (status.status === "completed") {
          const completed: ExportJobRecord = {
            ...jobsRef.current.find((j) => j.jobId === jobId)!,
            status: "completed",
            downloadUrl: status.download_url,
            dataB64: status.data_b64,
            filename: status.filename,
          };
          updateJob(jobId, completed);
          downloadExportJob(completed)
            .then(() => toast.success(`${completed.filename ?? "Report"} downloaded`))
            .catch(() => toast.error("Report ready, but download failed — retry from Reports."));
          return;
        }
        if (status.status === "failed") {
          updateJob(jobId, { status: "failed" });
          toast.error("Report export failed");
          return;
        }
        updateJob(jobId, { status: status.status as ExportJobRecord["status"] });
        await new Promise((r) => setTimeout(r, 2000));
      }
      updateJob(jobId, { status: "failed" });
    } catch {
      updateJob(jobId, { status: "failed" });
    } finally {
      pollersRef.current.delete(jobId);
    }
  }, [updateJob]);

  const queueExport = useCallback(async (
    reportType: ReportType,
    filters?: Record<string, string | number | undefined>
  ) => {
    const job = await reportsApi.export(reportType, filters);
    if (!job.job_id) return;
    const record: ExportJobRecord = {
      jobId: job.job_id,
      reportType,
      status: "queued",
      seen: false,
      createdAt: Date.now(),
    };
    setJobs((prev) => [record, ...prev].slice(0, 20));
    pollJob(job.job_id);
  }, [pollJob]);

  const markAllSeen = useCallback(() => {
    setJobs((prev) => prev.map((j) => ({ ...j, seen: true })));
  }, []);

  const downloadJob = useCallback((job: ExportJobRecord) => {
    downloadExportJob(job).catch(() => toast.error("Download failed"));
    updateJob(job.jobId, { seen: true });
  }, [updateJob]);

  const unreadCount = jobs.filter((j) => !j.seen && (j.status === "completed" || j.status === "failed")).length;

  return (
    <ExportJobsContext.Provider value={{ jobs, unreadCount, queueExport, markAllSeen, downloadJob }}>
      {children}
    </ExportJobsContext.Provider>
  );
}

export function useExportJobs(): ExportJobsContextValue {
  return useContext(ExportJobsContext);
}
