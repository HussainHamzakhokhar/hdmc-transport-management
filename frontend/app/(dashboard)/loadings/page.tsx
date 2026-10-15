"use client";

import { useState } from "react";
import { toast } from "sonner";
import { Search, Factory, Upload, FileText } from "lucide-react";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import Input, { Select } from "@/components/ui/Input";
import DataTable from "@/components/ui/DataTable";
import Pill from "@/components/shared/Pill";
import { documentsApi, materialLoadingsApi, fileUrl } from "@/lib/api";
import type { DispatchLookup, MaterialLoading, RoyaltyPaidBy } from "@/types";
import { formatCurrency, formatDate } from "@/lib/utils";
import { usePaginatedList } from "@/hooks/usePaginatedList";
import { useAuth } from "@/contexts/AuthContext";

/** Loading-point screen (crush plant, sand, bricks…): the driver shows the
 * dispatch code, the source records what it loaded and attaches its receipt. */
export default function LoadingsPage() {
  const { user } = useAuth();
  const [code, setCode] = useState("");
  const [trip, setTrip] = useState<DispatchLookup | null>(null);
  const [looking, setLooking] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({ quantity: "", quantity_unit: "tons", amount: "", payer: "HDMC", receipt_number: "", loading_date: "" });
  const [receipt, setReceipt] = useState<File | null>(null);
  const { items, total, page, pageSize, setPage, loading, reload } = usePaginatedList<MaterialLoading>(materialLoadingsApi.list);

  async function lookup(e?: React.FormEvent) {
    e?.preventDefault();
    if (!code.trim()) return;
    setLooking(true);
    setTrip(null);
    try {
      setTrip(await materialLoadingsApi.lookup(code.trim().toUpperCase()));
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Code not found");
    } finally {
      setLooking(false);
    }
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!trip) return;
    setSaving(true);
    try {
      const rec = await materialLoadingsApi.record({
        trip_id: trip.trip_id,
        quantity: form.quantity ? parseFloat(form.quantity) : undefined,
        quantity_unit: form.quantity ? form.quantity_unit : undefined,
        amount: form.amount ? parseFloat(form.amount) : undefined,
        payer: form.payer as RoyaltyPaidBy,
        receipt_number: form.receipt_number || undefined,
        loading_date: form.loading_date || undefined,
      });
      if (receipt) {
        await documentsApi.attachReceipt("material-loading", rec.id, receipt).catch((err) =>
          toast.error(`Saved, but the receipt upload failed: ${err instanceof Error ? err.message : ""}`)
        );
      }
      toast.success(`Loading recorded for ${rec.dispatch_code ?? rec.trip_number}`);
      setForm({ quantity: "", quantity_unit: form.quantity_unit, amount: "", payer: "HDMC", receipt_number: "", loading_date: "" });
      setReceipt(null);
      setTrip(null);
      setCode("");
      reload();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not save");
    } finally {
      setSaving(false);
    }
  }

  async function uploadFor(m: MaterialLoading, file: File) {
    try {
      await documentsApi.attachReceipt("material-loading", m.id, file);
      toast.success("Receipt uploaded");
      reload();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Upload failed");
    }
  }

  async function openReceipt(id: string) {
    const doc = await documentsApi.get(id).catch(() => null);
    if (doc?.download_url) window.open(fileUrl(doc.download_url), "_blank", "noopener");
  }

  return (
    <div className="flex-1">
      <Header title="Material Loadings" subtitle={user?.profile?.name} />
      <div className="p-4 sm:p-6 space-y-6">
        <div className="bg-white rounded-xl border border-gray-200 p-4 space-y-4">
          <form onSubmit={lookup} className="flex flex-wrap items-end gap-3">
            <Input label="Dispatch code shown by the driver" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())}
              placeholder="HD-XXXXXX" className="w-56 font-mono uppercase" />
            <Button type="submit" loading={looking} icon={<Search className="w-4 h-4" />}>Check Code</Button>
          </form>
          {trip && (
            <form onSubmit={save} className="space-y-4 border-t border-gray-100 pt-4">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
                <Fact label="Trip" value={trip.trip_number} />
                <Fact label="Vehicle" value={<span className="font-mono font-bold">{trip.vehicle_number ?? "—"}</span>} />
                <Fact label="Driver" value={trip.driver_name} />
                <Fact label="Material" value={trip.material_name} />
                <Fact label="Destination" value={trip.destination} />
                <Fact label="Status" value={<Pill status={trip.trip_status} />} />
                {trip.already_loaded && <Fact label="Note" value={<span className="text-amber-700">A loading is already recorded for this trip</span>} />}
              </div>
              <div className="flex flex-wrap items-end gap-3">
                <Input label="Quantity" type="number" step="any" min={0.01} required className="w-28" value={form.quantity} onChange={(e) => setForm((f) => ({ ...f, quantity: e.target.value }))} />
                <Select label="Unit" className="w-28" value={form.quantity_unit} onChange={(e) => setForm((f) => ({ ...f, quantity_unit: e.target.value }))}
                  options={[{ value: "tons", label: "Tons" }, { value: "ft", label: "Cubic ft" }, { value: "bricks", label: "Bricks" }, { value: "dumper", label: "Dumper" }]} />
                <Input label="Material amount (PKR)" type="number" min={0} max={10000000} required hint="Deducted from the dumper's fare" className="w-40" value={form.amount} onChange={(e) => setForm((f) => ({ ...f, amount: e.target.value }))} />
                <Select label="Paid by" className="w-36" value={form.payer} onChange={(e) => setForm((f) => ({ ...f, payer: e.target.value }))}
                  options={[{ value: "HDMC", label: "HDMC" }, { value: "CONTRACTOR", label: "Contractor" }]} />
                <Input label="Receipt #" required maxLength={100} className="w-32" value={form.receipt_number} onChange={(e) => setForm((f) => ({ ...f, receipt_number: e.target.value }))} />
                <Input label="Date" type="date" className="w-40" value={form.loading_date} onChange={(e) => setForm((f) => ({ ...f, loading_date: e.target.value }))} />
                <label className="text-sm">
                  <span className="block font-medium text-gray-700 mb-1">Receipt photo / PDF</span>
                  <input type="file" accept="image/*,application/pdf" onChange={(e) => setReceipt(e.target.files?.[0] ?? null)} className="text-xs" />
                </label>
                <Button type="submit" loading={saving} icon={<Factory className="w-4 h-4" />}>Record Loading</Button>
              </div>
            </form>
          )}
        </div>

        <div>
          <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-3">Loadings ({total})</h2>
          <DataTable
            columns={[
              { key: "date", header: "Date", render: (m) => formatDate(m.loading_date) },
              { key: "code", header: "Code / Trip", render: (m) => <div><p className="font-mono text-xs font-bold text-orange-700">{m.dispatch_code ?? "—"}</p><p className="text-xs text-gray-500">{m.trip_number}</p></div> },
              { key: "vehicle", header: "Vehicle", render: (m) => <span className="font-mono text-xs">{m.vehicle_number ?? "—"}</span> },
              { key: "material", header: "Material", hideOnMobile: true, render: (m) => m.material_name ?? "—" },
              { key: "qty", header: "Quantity", className: "text-right", render: (m) => (m.quantity != null ? `${m.quantity} ${m.quantity_unit ?? ""}` : "—") },
              { key: "amount", header: "Amount", className: "text-right", render: (m) => (m.amount != null ? formatCurrency(m.amount) : "—") },
              { key: "status", header: "Payment", render: (m) => <Pill status={m.payment_status} label={m.payment_status === "PENDING" ? "Not paid" : undefined} /> },
              {
                key: "check", header: "Check",
                render: (m) => m.confirmed ? (
                  <span className="text-xs text-emerald-700 font-semibold">✓ Confirmed</span>
                ) : (user?.role === "SUPER_ADMIN" || user?.role === "MATERIAL_PROVIDER") ? (
                  <Button size="sm" variant="outline" onClick={async (e) => {
                    e.stopPropagation();
                    if (!confirm(`Confirm ${m.vehicle_number ?? "the dumper"} loaded ${m.quantity ?? "?"} ${m.quantity_unit ?? ""} as per the receipt?`)) return;
                    try { await materialLoadingsApi.confirm(m.id); toast.success("Confirmed"); reload(); }
                    catch (err) { toast.error(err instanceof Error ? err.message : "Could not confirm"); }
                  }}>Confirm</Button>
                ) : <span className="text-xs text-amber-600">Waiting for source</span>,
              },
              {
                key: "receipt", header: "Receipt",
                render: (m) => m.document_id ? (
                  <button type="button" onClick={(e) => { e.stopPropagation(); openReceipt(m.document_id!); }} className="text-brand-700 text-xs inline-flex items-center gap-1 hover:underline"><FileText className="w-3 h-3" />View</button>
                ) : (
                  <label className="text-xs text-brand-700 inline-flex items-center gap-1 cursor-pointer hover:underline" onClick={(e) => e.stopPropagation()}>
                    <Upload className="w-3 h-3" /> Upload
                    <input type="file" accept="image/*,application/pdf" className="hidden" onChange={(e) => e.target.files?.[0] && uploadFor(m, e.target.files[0])} />
                  </label>
                ),
              },
            ]}
            data={items}
            total={total}
            page={page}
            pageSize={pageSize}
            onPageChange={setPage}
            loading={loading}
            rowKey={(m) => m.id}
            emptyMessage="No loadings recorded yet"
          />
        </div>
      </div>
    </div>
  );
}

function Fact({ label, value }: { label: string; value?: React.ReactNode }) {
  return (
    <div className="bg-gray-50 rounded-lg px-3 py-2">
      <p className="text-xs text-gray-500">{label}</p>
      <div className="text-sm text-gray-900">{value ?? "—"}</div>
    </div>
  );
}
