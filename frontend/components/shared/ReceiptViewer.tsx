"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import Link from "next/link";
import { Download, FileText, Loader2, X, Calendar, Hash, Paperclip, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { useAuth } from "@/contexts/AuthContext";
import { LIVE_EVENT } from "@/lib/live";
import { documentsApi, fileUrl } from "@/lib/api";
import type { TripDocument } from "@/types";
import { formatDate, humanize } from "@/lib/utils";

/** Opens any receipt / document inside Jeevay Rana Brothers: picture or PDF shown in a tidy
 * card with its trip, type and date, plus a Download button that saves it
 * with a readable name ("Fuel Receipt - TRP-2026-000012 - 2026-11-24.pdf")
 * instead of a random code. Works in the Android app too (download goes to
 * the phone's Downloads and opens in the PDF / photo app). */

type Ctx = { openReceipt: (doc: TripDocument | string) => void };
const ReceiptCtx = createContext<Ctx>({ openReceipt: () => {} });
export const useReceiptViewer = () => useContext(ReceiptCtx);

const MIME: Record<string, string> = {
  pdf: "application/pdf", png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg",
};

function extOf(doc: TripDocument): string {
  const t = (doc.file_type || "").toLowerCase();
  if (MIME[t]) return t;
  const name = doc.original_filename || doc.file_name || "";
  const e = name.includes(".") ? name.split(".").pop()!.toLowerCase() : "";
  return MIME[e] ? e : "pdf";
}

function niceName(doc: TripDocument): string {
  const day = (doc.created_at || doc.uploaded_at || "").slice(0, 10);
  const parts = [humanize(doc.document_type), doc.trip_number, day].filter(Boolean);
  return parts.join(" - ").replace(/[^A-Za-z0-9 ._()-]/g, "_") + "." + extOf(doc);
}

function inApp(): boolean {
  return typeof window !== "undefined" && (Boolean((window as { Capacitor?: unknown }).Capacitor) || /; wv\)/.test(navigator.userAgent));
}

export function ReceiptViewerProvider({ children }: { children: React.ReactNode }) {
  const [doc, setDoc] = useState<TripDocument | null>(null);
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [wide, setWide] = useState(true);
  const [deleting, setDeleting] = useState(false);
  const { user } = useAuth();
  const isAdmin = user?.role === "SUPER_ADMIN";

  const close = useCallback(() => {
    setDoc(null);
    setError(null);
    setBlobUrl((u) => {
      if (u) URL.revokeObjectURL(u);
      return null;
    });
  }, []);

  const openReceipt = useCallback(async (d: TripDocument | string) => {
    setError(null);
    setBlobUrl(null);
    setLoading(true);
    setWide(window.innerWidth >= 768 && !inApp());
    try {
      const full = typeof d === "string" ? await documentsApi.get(d) : d;
      setDoc(full);
      if (!full.download_url) throw new Error("This receipt has no file attached");
      const res = await fetch(fileUrl(full.download_url)!);
      if (!res.ok) throw new Error("Could not load the file — please try again");
      const blob = new Blob([await res.arrayBuffer()], { type: MIME[extOf(full)] });
      setBlobUrl(URL.createObjectURL(blob));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load the file");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!doc) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && close();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [doc, close]);

  function download() {
    if (!doc || !blobUrl) return;
    const a = document.createElement("a");
    a.href = blobUrl;
    a.download = niceName(doc);
    document.body.appendChild(a);
    a.click(); // the Android app catches this and saves to Downloads
    a.remove();
  }

  async function remove() {
    if (!doc) return;
    if (!confirm(`Delete this ${humanize(doc.document_type).toLowerCase()} (${doc.original_filename || "file"}) from ${doc.trip_number || "the trip"}? This can't be undone.`)) return;
    setDeleting(true);
    try {
      await documentsApi.delete(doc.id);
      toast.success("Receipt deleted");
      close();
      // refresh whatever list is open
      window.dispatchEvent(new CustomEvent(LIVE_EVENT, { detail: { unread_count: -1, changed: true } }));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Could not delete");
    } finally {
      setDeleting(false);
    }
  }

  const ext = doc ? extOf(doc) : "";
  const isImage = ext === "png" || ext === "jpg" || ext === "jpeg";

  return (
    <ReceiptCtx.Provider value={{ openReceipt }}>
      {children}
      {(doc || loading) && (
        <div className="fixed inset-0 z-[60] flex items-end sm:items-center justify-center bg-black/60 p-0 sm:p-4" onClick={close}>
          <div
            className="bg-white w-full sm:max-w-3xl max-h-[95vh] sm:rounded-2xl rounded-t-2xl shadow-2xl flex flex-col overflow-hidden"
            onClick={(e) => e.stopPropagation()}
            role="dialog"
            aria-label="Receipt"
          >
            {/* Header */}
            <div className="flex items-start gap-3 px-4 sm:px-5 py-4 border-b border-gray-200 bg-gradient-to-r from-brand-950 to-brand-700 text-white">
              <div className="w-10 h-10 rounded-xl bg-white/15 flex items-center justify-center shrink-0">
                <FileText className="w-5 h-5" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-bold text-base leading-tight">{doc ? humanize(doc.document_type) : "Receipt"}</p>
                <p className="text-xs text-white/75 mt-0.5">Jeevay Rana Brothers Stone Suppliers</p>
              </div>
              <button type="button" onClick={close} className="p-1.5 rounded-lg hover:bg-white/15" aria-label="Close">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Details */}
            {doc && (
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 px-4 sm:px-5 py-3 bg-gray-50 border-b border-gray-200 text-sm">
                <div className="flex items-center gap-2 min-w-0">
                  <Hash className="w-4 h-4 text-gray-400 shrink-0" />
                  <span className="text-gray-500">Trip</span>
                  {doc.trip_number ? (
                    <Link href={`/trips/${doc.trip_id}`} onClick={close} className="font-semibold text-brand-700 hover:underline truncate" data-no-translate>
                      {doc.trip_number}
                    </Link>
                  ) : <span className="text-gray-400">—</span>}
                </div>
                <div className="flex items-center gap-2">
                  <Calendar className="w-4 h-4 text-gray-400 shrink-0" />
                  <span className="text-gray-500">Uploaded</span>
                  <span className="font-medium text-gray-800">{formatDate(doc.created_at || doc.uploaded_at)}</span>
                </div>
                <div className="flex items-center gap-2 min-w-0">
                  <Paperclip className="w-4 h-4 text-gray-400 shrink-0" />
                  <span className="truncate text-gray-700" data-no-translate>{doc.original_filename || doc.file_name || "File"}</span>
                </div>
                {doc.description && <p className="sm:col-span-3 text-gray-600" data-no-translate>{doc.description}</p>}
              </div>
            )}

            {/* The file itself */}
            <div className="flex-1 min-h-[240px] overflow-auto bg-gray-100 flex items-center justify-center p-3">
              {loading && (
                <div className="flex flex-col items-center gap-2 text-gray-500 text-sm">
                  <Loader2 className="w-6 h-6 animate-spin" /> Loading receipt…
                </div>
              )}
              {!loading && error && <p className="text-sm text-red-600 text-center px-4">{error}</p>}
              {!loading && !error && blobUrl && isImage && (
                <img src={blobUrl} alt="Receipt" className="max-w-full max-h-[62vh] object-contain rounded-lg shadow bg-white" />
              )}
              {!loading && !error && blobUrl && !isImage && (wide ? (
                <iframe src={`${blobUrl}#toolbar=0&navpanes=0&view=FitH`} title="Receipt PDF" className="w-full h-[62vh] rounded-lg bg-white shadow" />
              ) : (
                <div className="flex flex-col items-center gap-3 text-center py-8">
                  <div className="w-16 h-20 rounded-lg bg-white shadow flex items-center justify-center">
                    <FileText className="w-8 h-8 text-red-500" />
                  </div>
                  <p className="text-sm text-gray-600">PDF receipt — tap below to open it.</p>
                  <button type="button" onClick={download} className="px-4 h-10 rounded-lg bg-brand-700 text-white text-sm font-medium">
                    Open PDF
                  </button>
                </div>
              ))}
            </div>

            {/* Actions */}
            <div className="flex items-center justify-end gap-2 px-4 sm:px-5 py-3 border-t border-gray-200 bg-white">
              {isAdmin && doc && (
                <button
                  type="button"
                  onClick={remove}
                  disabled={deleting}
                  className="mr-auto px-3 h-10 rounded-lg text-sm font-medium text-red-600 hover:bg-red-50 inline-flex items-center gap-1.5 disabled:opacity-50"
                >
                  <Trash2 className="w-4 h-4" /> {deleting ? "Deleting…" : "Delete"}
                </button>
              )}
              <button type="button" onClick={close} className="px-4 h-10 rounded-lg border border-gray-300 text-sm font-medium text-gray-700 hover:bg-gray-50">
                Close
              </button>
              <button
                type="button"
                onClick={download}
                disabled={!blobUrl}
                className="px-4 h-10 rounded-lg bg-accent text-white text-sm font-semibold inline-flex items-center gap-2 disabled:opacity-50"
              >
                <Download className="w-4 h-4" /> Download
              </button>
            </div>
          </div>
        </div>
      )}
    </ReceiptCtx.Provider>
  );
}
