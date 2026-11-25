"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { CheckSquare, Square, Download, Receipt, FileText } from "lucide-react";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import Pill from "@/components/shared/Pill";
import EmptyState from "@/components/shared/EmptyState";
import { billsApi, documentsApi, downloadFile } from "@/lib/api";
import type { Bill, BillsSummary, BillType } from "@/types";
import { formatCurrency, formatDate } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";
import { useQueryParam } from "@/hooks/useQueryParam";
import { useLiveRefresh } from "@/hooks/useLiveRefresh";
import { useReceiptViewer } from "@/components/shared/ReceiptViewer";

const TYPE_LABELS: Record<BillType, string> = {
  TRANSPORTER: "Dumper settlement",
  FUEL: "Fuel (pump)",
  ROYALTY: "Royalty",
  MATERIAL: "Material",
  CONTRACTOR: "Contractor bill",
};

export default function BillsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "SUPER_ADMIN";
  const typeParam = useQueryParam("bill_type");
  const statusParam = useQueryParam("status");
  const [billType, setBillType] = useState<BillType | "">("");
  const [status, setStatus] = useState("");
  const [readyOnly, setReadyOnly] = useState(false);
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [items, setItems] = useState<Bill[]>([]);
  const [summary, setSummary] = useState<BillsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);

  useEffect(() => { if (typeParam) setBillType(typeParam as BillType); }, [typeParam]);
  useEffect(() => { if (statusParam) setStatus(statusParam); }, [statusParam]);

  const params = useMemo(() => ({
    bill_type: billType || undefined, status: status || undefined,
    date_from: dateFrom || undefined, date_to: dateTo || undefined,
  }), [billType, status, dateFrom, dateTo]);

  const load = useCallback((quiet = false) => {
    if (!quiet) setLoading(true);
    billsApi.list(params)
      .then((r) => { setItems(r.items); setSummary(r.summary); })
      .catch((e) => { if (!quiet) toast.error(e.message); })
      .finally(() => { if (!quiet) setLoading(false); });
  }, [params]);
  useEffect(() => load(), [load]);
  useLiveRefresh(() => load(true));

  async function tick(b: Bill) {
    const paying = b.status !== "PAID";
    if (paying && b.bill_type === "TRANSPORTER" && !b.delivery_confirmed &&
        !confirm("The contractor has not confirmed this delivery yet. Pay anyway?")) return;
    if (paying && (b.bill_type === "TRANSPORTER" || b.bill_type === "CONTRACTOR")) {
      if (!confirm(`Record ${formatCurrency(b.outstanding)} as ${b.direction === "RECEIVABLE" ? "received from" : "paid to"} ${b.party_name ?? "party"}?`)) return;
    }
    let reference: string | undefined;
    if (paying) reference = prompt("Payment reference / cheque # (optional)") ?? undefined;
    setBusy(b.bill_id);
    try {
      await billsApi.markPaid({ bill_type: b.bill_type, ref_id: b.ref_id, paid: paying, reference_number: reference || undefined });
      toast.success(paying ? "Marked paid" : "Marked not paid");
      load();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Update failed");
    } finally {
      setBusy(null);
    }
  }

  const { openReceipt } = useReceiptViewer();

  const types = (isAdmin
    ? ["TRANSPORTER", "FUEL", "ROYALTY", "MATERIAL", "CONTRACTOR"]
    : Array.from(new Set(items.map((i) => i.bill_type)))) as BillType[];

  return (
    <div className="flex-1">
      <Header
        title={isAdmin ? "Bills & Pay Orders" : "My Bills"}
        subtitle={summary ? `${summary.count} bill(s) · ${summary.unpaid_count} not fully paid` : undefined}
        actions={
          <Button size="sm" variant="outline" icon={<Download className="w-4 h-4" />}
            onClick={() => downloadFile("/dashboard/export", "HDMC_bills.xlsx").catch((e) => toast.error(e.message))}>
            Excel
          </Button>
        }
      />
      <div className="p-4 sm:p-6 space-y-4">
        {summary && (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            {(user?.role === "CONTRACTOR"
              ? [
                  ["Billed to you", summary.receivable_total, "text-gray-900"],
                  ["Paid", summary.receivable_received, "text-emerald-700"],
                  ["Due", summary.receivable_outstanding, "text-amber-700"],
                ]
              : [
                  [isAdmin ? "Total payable" : "Total billed", summary.payable_total, "text-gray-900"],
                  ["Paid", summary.payable_paid, "text-emerald-700"],
                  ["Outstanding", summary.payable_outstanding, "text-amber-700"],
                  ...(isAdmin ? [["Due from contractors", summary.receivable_outstanding, "text-blue-700"]] : []),
                ]
            ).map(([label, value, color]) => (
              <div key={label as string} className="bg-white rounded-xl border border-gray-200 p-4">
                <p className="text-xs text-gray-500">{label}</p>
                <p className={`text-lg font-bold ${color}`}>{formatCurrency(value as number)}</p>
              </div>
            ))}
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2">
          {types.length > 1 && (
            <select value={billType} onChange={(e) => setBillType(e.target.value as BillType | "")} className="px-3 py-2 text-sm border border-gray-300 rounded-lg bg-white">
              <option value="">All types</option>
              {types.map((t) => <option key={t} value={t}>{TYPE_LABELS[t]}</option>)}
            </select>
          )}
          <select value={status} onChange={(e) => setStatus(e.target.value)} className="px-3 py-2 text-sm border border-gray-300 rounded-lg bg-white">
            <option value="">Paid & unpaid</option>
            <option value="UNPAID">Not fully paid</option>
            <option value="PENDING">Not paid</option>
            <option value="PARTIAL">Partially paid</option>
            <option value="PAID">Paid</option>
          </select>
          <label className="flex items-center gap-1.5 text-sm text-gray-700 px-2">
            <input type="checkbox" checked={readyOnly} onChange={(e) => setReadyOnly(e.target.checked)} />
            Ready to pay (delivery confirmed)
          </label>
          <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} className="px-3 py-2 text-sm border border-gray-300 rounded-lg" aria-label="From" />
          <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} className="px-3 py-2 text-sm border border-gray-300 rounded-lg" aria-label="To" />
        </div>

        {!loading && items.length === 0 ? (
          <EmptyState title="No bills" description="Bills appear here once trips have fares, fuel, royalty or material records." icon={<Receipt className="w-8 h-8" />} />
        ) : (
          <div className="bg-white rounded-xl border border-gray-200 overflow-x-auto">
            <table className="w-full text-sm min-w-[760px]">
              <thead className="bg-gray-50">
                <tr className="text-left text-xs text-gray-500">
                  {isAdmin && <th className="px-3 py-2 w-10">Paid</th>}
                  <th className="px-3 py-2">Type</th>
                  <th className="px-3 py-2">Trip</th>
                  <th className="px-3 py-2">{user?.role === "CONTRACTOR" ? "Bill" : "Pay to / from"}</th>
                  <th className="px-3 py-2 text-right">Amount</th>
                  <th className="px-3 py-2 text-right">Paid</th>
                  <th className="px-3 py-2 text-right">Outstanding</th>
                  <th className="px-3 py-2">Status</th>
                </tr>
              </thead>
              <tbody>
                {loading && (
                  <tr><td colSpan={8} className="px-3 py-6 text-center text-gray-400">Loading…</td></tr>
                )}
                {!loading && items.filter((b) => !readyOnly || (b.bill_type === "TRANSPORTER" && b.delivery_confirmed && b.status !== "PAID")).map((b) => (
                  <tr key={b.bill_id} className="border-t border-gray-100 align-top">
                    {isAdmin && (
                      <td className="px-3 py-2">
                        <button type="button" disabled={busy === b.bill_id} onClick={() => tick(b)}
                          title={b.status === "PAID" ? "Mark not paid" : "Mark paid"}
                          className="text-brand-700 disabled:opacity-40">
                          {b.status === "PAID" ? <CheckSquare className="w-5 h-5 text-emerald-600" /> : <Square className="w-5 h-5" />}
                        </button>
                      </td>
                    )}
                    <td className="px-3 py-2">
                      <p className="font-medium text-gray-900">{TYPE_LABELS[b.bill_type]}</p>
                      <p className="text-xs text-gray-500">{b.direction === "RECEIVABLE" ? "Receivable" : "Payable"}</p>
                    </td>
                    <td className="px-3 py-2">
                      <Link href={`/trips/${b.trip_id}`} className="font-semibold text-brand-700 hover:underline">{b.trip_number}</Link>
                      <p className="text-xs text-gray-500">{formatDate(b.trip_date)}{b.vehicle_number ? ` · ${b.vehicle_number}` : ""}</p>
                      {b.dispatch_code && <p className="text-xs font-mono text-orange-700">{b.dispatch_code}</p>}
                    </td>
                    <td className="px-3 py-2">
                      <p className="text-gray-900">{b.party_name ?? "—"}</p>
                      <p className="text-xs text-gray-500">{b.description}</p>
                      {b.bill_type === "TRANSPORTER" && (
                        <p className={`text-xs font-semibold mt-0.5 ${b.delivery_confirmed ? "text-emerald-700" : "text-amber-600"}`}>
                          {b.delivery_confirmed ? "✓ Delivery confirmed — pay order ready" : "Waiting for contractor's delivery check"}
                        </p>
                      )}
                      {b.bill_type === "TRANSPORTER" && (
                        <Link href={`/trips/${b.trip_id}/receipt`} className="text-xs text-brand-700 hover:underline mr-2">Settlement receipt</Link>
                      )}
                      {b.receipt_document_id && (
                        <button type="button" onClick={() => openReceipt(b.receipt_document_id!)} className="text-xs text-brand-700 hover:underline inline-flex items-center gap-1 mt-0.5">
                          <FileText className="w-3 h-3" /> Receipt
                        </button>
                      )}
                    </td>
                    <td className="px-3 py-2 text-right font-mono">{formatCurrency(b.amount)}</td>
                    <td className="px-3 py-2 text-right font-mono text-emerald-700">{formatCurrency(b.paid)}</td>
                    <td className="px-3 py-2 text-right font-mono font-semibold">{formatCurrency(b.outstanding)}</td>
                    <td className="px-3 py-2"><Pill status={b.status} label={b.status === "PENDING" ? "Not paid" : b.status === "PARTIAL" ? "Partially paid" : "Paid"} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {isAdmin && (
          <p className="text-xs text-gray-500">
            Tick a box to record the full outstanding amount as paid (a payment record and audit entry are created).
            Partial payments can be recorded on the Payments page. Dumper settlement = fare − commission − fuel − royalty
            − material. The trip completes by itself once the contractor confirmed delivery and the settlement is paid.
          </p>
        )}
      </div>
    </div>
  );
}
