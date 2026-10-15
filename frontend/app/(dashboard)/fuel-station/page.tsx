"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Search, Fuel, Upload, FileText } from "lucide-react";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import Input, { Select } from "@/components/ui/Input";
import DataTable from "@/components/ui/DataTable";
import Pill from "@/components/shared/Pill";
import { documentsApi, fuelApi, fuelStationsApi, fileUrl } from "@/lib/api";
import type { DispatchLookup, FuelStation, FuelTransaction } from "@/types";
import { formatCurrency, formatDate } from "@/lib/utils";
import { usePaginatedList } from "@/hooks/usePaginatedList";
import { useAuth } from "@/contexts/AuthContext";

/** Pump screen: the driver shows the dispatch code, the pump records the fuel
 * given against it (within the authorised litres) and attaches its receipt. */
export default function FuelStationPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "SUPER_ADMIN";
  const [code, setCode] = useState("");
  const [trip, setTrip] = useState<DispatchLookup | null>(null);
  const [looking, setLooking] = useState(false);
  const [saving, setSaving] = useState(false);
  const [stations, setStations] = useState<FuelStation[]>([]);
  const [form, setForm] = useState({ fuel_liters: "", fuel_amount: "", receipt_number: "", fuel_date: "", fuel_station_id: "" });
  const [receipt, setReceipt] = useState<File | null>(null);
  const { items, total, page, pageSize, setPage, loading, reload } = usePaginatedList<FuelTransaction>(fuelStationsApi.transactions);

  useEffect(() => {
    if (isAdmin) fuelStationsApi.list({ page: 1, page_size: 100 }).then((r) => setStations(r.items)).catch(() => {});
  }, [isAdmin]);

  async function lookup(e?: React.FormEvent) {
    e?.preventDefault();
    if (!code.trim()) return;
    setLooking(true);
    setTrip(null);
    try {
      setTrip(await fuelStationsApi.lookup(code.trim().toUpperCase()));
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Code not found");
    } finally {
      setLooking(false);
    }
  }

  const remaining = trip?.fuel_limit_liters != null ? trip.fuel_limit_liters - (trip.liters_already_given ?? 0) : null;

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!trip) return;
    setSaving(true);
    try {
      const tx = await fuelStationsApi.record({
        trip_id: trip.trip_id,
        fuel_liters: parseFloat(form.fuel_liters),
        fuel_amount: parseFloat(form.fuel_amount),
        receipt_number: form.receipt_number || undefined,
        fuel_date: form.fuel_date || undefined,
        fuel_station_id: isAdmin ? form.fuel_station_id || undefined : undefined,
      });
      if (receipt) {
        await documentsApi.attachReceipt("fuel", tx.id, receipt).catch((err) =>
          toast.error(`Fuel saved, but the receipt upload failed: ${err instanceof Error ? err.message : ""}`)
        );
      }
      toast.success(`Fuel recorded for ${tx.dispatch_code ?? tx.trip_number}`);
      setForm({ fuel_liters: "", fuel_amount: "", receipt_number: "", fuel_date: "", fuel_station_id: form.fuel_station_id });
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

  async function uploadFor(tx: FuelTransaction, file: File) {
    try {
      await documentsApi.attachReceipt("fuel", tx.id, file);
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
      <Header title="Fuel Entries" subtitle={user?.profile?.name ?? (isAdmin ? "All stations" : undefined)} />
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
                <Fact label="Route" value={`${trip.loading_point ?? "—"} → ${trip.destination ?? "—"}`} />
                <Fact label="Authorised diesel" value={trip.fuel_limit_liters != null ? `${trip.fuel_limit_liters} L` : "No limit set"} />
                <Fact label="Already given" value={`${trip.liters_already_given ?? 0} L`} />
                {remaining != null && <Fact label="Remaining" value={<span className={remaining <= 0 ? "text-red-600 font-bold" : "text-emerald-700 font-bold"}>{remaining} L</span>} />}
                <Fact label="Status" value={<Pill status={trip.trip_status} />} />
              </div>
              <div className="flex flex-wrap items-end gap-3">
                {isAdmin && (
                  <Select label="Station" className="w-48" value={form.fuel_station_id} onChange={(e) => setForm((f) => ({ ...f, fuel_station_id: e.target.value }))}
                    options={[{ value: "", label: "Select…" }, ...stations.map((s) => ({ value: s.id, label: s.name }))]} />
                )}
                <Input label="Litres" type="number" step="any" min={0.1} max={2000} required className="w-28" value={form.fuel_liters} onChange={(e) => setForm((f) => ({ ...f, fuel_liters: e.target.value }))} />
                <Input label="Amount (PKR)" type="number" min={1} max={2000000} required className="w-36" value={form.fuel_amount} onChange={(e) => setForm((f) => ({ ...f, fuel_amount: e.target.value }))} />
                <Input label="Receipt #" required maxLength={100} className="w-32" value={form.receipt_number} onChange={(e) => setForm((f) => ({ ...f, receipt_number: e.target.value }))} />
                <Input label="Date" type="date" className="w-40" value={form.fuel_date} onChange={(e) => setForm((f) => ({ ...f, fuel_date: e.target.value }))} />
                <label className="text-sm">
                  <span className="block font-medium text-gray-700 mb-1">Receipt photo / PDF</span>
                  <input type="file" accept="image/*,application/pdf" onChange={(e) => setReceipt(e.target.files?.[0] ?? null)} className="text-xs" />
                </label>
                <Button type="submit" loading={saving} icon={<Fuel className="w-4 h-4" />}>Record Fuel</Button>
              </div>
            </form>
          )}
        </div>

        <div>
          <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-3">Fuel transactions ({total})</h2>
          <DataTable
            columns={[
              { key: "date", header: "Date", render: (t) => formatDate(t.fuel_date) },
              { key: "code", header: "Code / Trip", render: (t) => <div><p className="font-mono text-xs font-bold text-orange-700">{t.dispatch_code ?? "—"}</p><p className="text-xs text-gray-500">{t.trip_number}</p></div> },
              { key: "vehicle", header: "Vehicle", render: (t) => <span className="font-mono text-xs">{t.vehicle_number ?? "—"}</span> },
              ...(isAdmin || user?.role !== "FUEL_PROVIDER" ? [{ key: "station", header: "Station", hideOnMobile: true, render: (t: FuelTransaction) => t.fuel_station_name ?? "—" }] : []),
              { key: "liters", header: "Litres", className: "text-right", render: (t) => t.fuel_liters ?? "—" },
              { key: "amount", header: "Amount", className: "text-right", render: (t) => formatCurrency(t.fuel_amount) },
              { key: "status", header: "Payment", render: (t) => <Pill status={t.payment_status} label={t.payment_status === "PENDING" ? "Not paid" : undefined} /> },
              {
                key: "check", header: "Check",
                render: (t) => t.confirmed ? (
                  <span className="text-xs text-emerald-700 font-semibold">✓ Confirmed</span>
                ) : (isAdmin || user?.role === "FUEL_PROVIDER") ? (
                  <Button size="sm" variant="outline" onClick={async (e) => {
                    e.stopPropagation();
                    if (!confirm(`Confirm ${t.vehicle_number ?? "the dumper"} took ${t.fuel_liters ?? "?"} L for ${formatCurrency(t.fuel_amount)} as per the receipt?`)) return;
                    try { await fuelApi.confirm(t.id); toast.success("Confirmed"); reload(); }
                    catch (err) { toast.error(err instanceof Error ? err.message : "Could not confirm"); }
                  }}>Confirm</Button>
                ) : <span className="text-xs text-amber-600">Waiting for pump</span>,
              },
              {
                key: "receipt", header: "Receipt",
                render: (t) => t.document_id ? (
                  <button type="button" onClick={(e) => { e.stopPropagation(); openReceipt(t.document_id!); }} className="text-brand-700 text-xs inline-flex items-center gap-1 hover:underline"><FileText className="w-3 h-3" />View</button>
                ) : (
                  <label className="text-xs text-brand-700 inline-flex items-center gap-1 cursor-pointer hover:underline" onClick={(e) => e.stopPropagation()}>
                    <Upload className="w-3 h-3" /> Upload
                    <input type="file" accept="image/*,application/pdf" className="hidden" onChange={(e) => e.target.files?.[0] && uploadFor(t, e.target.files[0])} />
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
            rowKey={(t) => t.id}
            emptyMessage="No fuel recorded yet"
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
