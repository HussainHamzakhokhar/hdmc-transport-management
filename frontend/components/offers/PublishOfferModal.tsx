"use client";

import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import Modal from "@/components/shared/Modal";
import Button from "@/components/ui/Button";
import Input, { Select } from "@/components/ui/Input";
import {
  addasApi, dumperOwnersApi, fuelStationsApi, materialsApi, offersApi, suppliersApi, type OfferInput,
} from "@/lib/api";
import type { Adda, Contract, DumperOwner, FuelStation, Material, MaterialSupplier } from "@/types";
import { formatCurrency } from "@/lib/utils";

const ALL = { page: 1, page_size: 100 };

/** Jeevay Rana Brothers publishes a transportation offer from an approved contract to the
 * Addas / Dumper Owners it selects. Only offer details travel — never the
 * contractor's identity. */
export default function PublishOfferModal({
  contract, open, onClose, onPublished,
}: {
  contract: Contract | null;
  open: boolean;
  onClose: () => void;
  onPublished: () => void;
}) {
  const [addas, setAddas] = useState<Adda[]>([]);
  const [owners, setOwners] = useState<DumperOwner[]>([]);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [suppliers, setSuppliers] = useState<MaterialSupplier[]>([]);
  const [stations, setStations] = useState<FuelStation[]>([]);
  const [saving, setSaving] = useState(false);
  const [filter, setFilter] = useState("");
  const [selAddas, setSelAddas] = useState<Set<string>>(new Set());
  const [selOwners, setSelOwners] = useState<Set<string>>(new Set());
  const [form, setForm] = useState({
    rate: "", rate_unit: "PER_DUMPER", required_dumpers: "", loading_point: "", destination: "",
    material_id: "", supplier_id: "", fuel_station_id: "", fuel_limit_liters: "", distance_km: "",
    commission_type: "FIXED_AMOUNT", commission_value: "", expected_loading_date: "", expires_at: "", terms: "",
    quantity: "", quantity_unit: "",
  });

  useEffect(() => {
    if (!open) return;
    Promise.all([
      addasApi.list(ALL), dumperOwnersApi.list(ALL), materialsApi.list(ALL), suppliersApi.list(ALL), fuelStationsApi.list(ALL),
    ]).then(([a, o, m, s, f]) => {
      setAddas(a.items ?? []);
      setOwners(o.items ?? []);
      setMaterials(m.items ?? []);
      setSuppliers(s.items ?? []);
      setStations(f.items ?? []);
    }).catch(() => toast.error("Could not load addas / owners"));
  }, [open]);

  useEffect(() => {
    if (!contract || !open) return;
    const remaining = Math.max((contract.required_dumpers ?? 0) - (contract.allocated_dumpers ?? 0), 0);
    setForm((f) => ({
      ...f,
      required_dumpers: String(remaining || contract.required_dumpers || ""),
      loading_point: contract.loading_point ?? "",
      destination: contract.destination ?? "",
      material_id: contract.material_id ?? "",
      supplier_id: contract.supplier_id ?? "",
      expected_loading_date: contract.start_date?.slice(0, 10) ?? "",
      quantity: contract.quantity != null ? String(contract.quantity) : "",
      quantity_unit: contract.quantity_unit ?? "",
    }));
    setSelAddas(new Set());
    setSelOwners(new Set());
  }, [contract, open]);

  const q = filter.trim().toLowerCase();
  const shownAddas = useMemo(() => addas.filter((a) => !q || `${a.name} ${a.location ?? ""}`.toLowerCase().includes(q)), [addas, q]);
  const shownOwners = useMemo(() => owners.filter((o) => !q || `${o.name} ${o.phone ?? ""}`.toLowerCase().includes(q)), [owners, q]);

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));
  const toggle = (setter: typeof setSelAddas, id: string) =>
    setter((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });

  const rate = parseFloat(form.rate) || 0;
  const commissionPreview =
    form.commission_value === ""
      ? null
      : form.commission_type === "PERCENTAGE"
        ? (rate * (parseFloat(form.commission_value) || 0)) / 100
        : parseFloat(form.commission_value) || 0;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!contract) return;
    if (selAddas.size + selOwners.size === 0) {
      toast.error("Select at least one Adda or Dumper Owner");
      return;
    }
    const num = (v: string) => (v === "" ? undefined : parseFloat(v));
    const payload: OfferInput = {
      rate,
      rate_unit: form.rate_unit as OfferInput["rate_unit"],
      required_dumpers: parseInt(form.required_dumpers, 10),
      loading_point: form.loading_point || undefined,
      destination: form.destination || undefined,
      material_id: form.material_id || undefined,
      supplier_id: form.supplier_id || undefined,
      fuel_station_id: form.fuel_station_id || undefined,
      fuel_limit_liters: num(form.fuel_limit_liters),
      distance_km: num(form.distance_km),
      quantity: num(form.quantity),
      quantity_unit: form.quantity_unit || undefined,
      expected_loading_date: form.expected_loading_date || undefined,
      expires_at: form.expires_at ? new Date(form.expires_at).toISOString() : undefined,
      terms: form.terms || undefined,
      adda_ids: Array.from(selAddas),
      dumper_owner_ids: Array.from(selOwners),
    };
    if (form.commission_value !== "") {
      payload.commission_type = form.commission_type as OfferInput["commission_type"];
      if (form.commission_type === "PERCENTAGE") payload.commission_rate = (parseFloat(form.commission_value) || 0) / 100;
      else payload.commission_amount = parseFloat(form.commission_value) || 0;
    }
    setSaving(true);
    try {
      const offer = await offersApi.publish(contract.id, payload);
      toast.success(`Offer ${offer.offer_number} sent to ${selAddas.size + selOwners.size} recipient(s)`);
      onPublished();
      onClose();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not publish the offer");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={`Publish Offer — ${contract?.contract_number ?? ""}`} size="xl">
      {contract && (
        <form onSubmit={submit} className="space-y-5">
          <div className="bg-gray-50 rounded-lg p-3 text-sm text-gray-700 grid grid-cols-1 sm:grid-cols-3 gap-2">
            <div><span className="text-gray-500">Contractor:</span> {contract.contractor_name}</div>
            <div><span className="text-gray-500">Required:</span> {contract.required_dumpers ?? "—"} dumper(s), {contract.allocated_dumpers ?? 0} allocated</div>
            <div><span className="text-gray-500">Quoted to contractor:</span> {contract.fare_per_trip != null ? formatCurrency(contract.fare_per_trip) : "—"}</div>
            <p className="sm:col-span-3 text-xs text-gray-500">Recipients see only the offer below — not the contractor or your quoted price.</p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Input label="Transport rate (PKR)" type="number" min={0} required value={form.rate} onChange={set("rate")} placeholder="85000" />
            <Select label="Rate unit" value={form.rate_unit} onChange={set("rate_unit")}
              options={[{ value: "PER_DUMPER", label: "Per dumper (trip)" }, { value: "PER_TON", label: "Per ton (after weighing)" }]} />
            <Input label="Dumpers needed" type="number" min={1} required value={form.required_dumpers} onChange={set("required_dumpers")} />
            <Input label="Loading point" value={form.loading_point} onChange={set("loading_point")} />
            <Input label="Destination" value={form.destination} onChange={set("destination")} />
            <Select label="Material" value={form.material_id} onChange={set("material_id")}
              options={[{ value: "", label: "—" }, ...materials.map((m) => ({ value: m.id, label: m.name }))]} />
            <Select label="Material source (crush plant / sand / bricks)" value={form.supplier_id} onChange={set("supplier_id")}
              options={[{ value: "", label: "— none —" }, ...suppliers.map((s) => ({ value: s.id, label: s.name }))]} />
            <Select label="Fuel station (pump)" value={form.fuel_station_id} onChange={set("fuel_station_id")}
              options={[{ value: "", label: "— none —" }, ...stations.map((s) => ({ value: s.id, label: s.name }))]} />
            <Input label="Diesel allowed per trip (litres)" type="number" min={0} value={form.fuel_limit_liters} onChange={set("fuel_limit_liters")} hint="Based on the trip distance" />
            <Input label="Distance (km)" type="number" min={0} value={form.distance_km} onChange={set("distance_km")} />
            <Input label="Expected loading date" type="date" value={form.expected_loading_date} onChange={set("expected_loading_date")} />
            <Input label="Offer expires" type="datetime-local" value={form.expires_at} onChange={set("expires_at")} />
            <Select label="Jeevay Rana Brothers commission" value={form.commission_type} onChange={set("commission_type")}
              options={[{ value: "FIXED_AMOUNT", label: "Fixed amount (PKR)" }, { value: "PERCENTAGE", label: "Percentage (%)" }]} />
            <Input label={form.commission_type === "PERCENTAGE" ? "Commission %" : "Commission per trip (PKR)"} type="number" min={0}
              step="any" value={form.commission_value} onChange={set("commission_value")}
              hint={commissionPreview != null && form.rate_unit === "PER_DUMPER" ? `Dumper nets ${formatCurrency(rate - commissionPreview)} before fuel` : "Leave empty for none"} />
            <div className="grid grid-cols-2 gap-2">
              <Input label="Quantity" type="number" min={0} value={form.quantity} onChange={set("quantity")} />
              <Input label="Unit" value={form.quantity_unit} onChange={set("quantity_unit")} placeholder="tons / ft" />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Terms</label>
            <textarea value={form.terms} onChange={set("terms")} rows={2}
              className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
              placeholder="e.g. Load within 2 days of confirmation; builty required at loading" />
          </div>

          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <p className="text-sm font-semibold text-gray-800">Send to ({selAddas.size + selOwners.size} selected)</p>
              <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Filter by name…"
                className="px-3 py-1.5 text-sm border border-gray-300 rounded-lg w-full sm:w-56" />
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div className="border border-gray-200 rounded-lg">
                <p className="px-3 py-2 text-xs font-semibold text-gray-500 border-b bg-gray-50">Addas</p>
                <div className="max-h-48 overflow-y-auto p-2 space-y-1">
                  {shownAddas.length === 0 && <p className="text-xs text-gray-400 p-1">No addas</p>}
                  {shownAddas.map((a) => (
                    <label key={a.id} className="flex items-center gap-2 text-sm px-1 py-1 rounded hover:bg-gray-50 cursor-pointer">
                      <input type="checkbox" checked={selAddas.has(a.id)} onChange={() => toggle(setSelAddas, a.id)} />
                      <span>{a.name}</span>
                      {a.location && <span className="text-xs text-gray-400">· {a.location}</span>}
                    </label>
                  ))}
                </div>
              </div>
              <div className="border border-gray-200 rounded-lg">
                <p className="px-3 py-2 text-xs font-semibold text-gray-500 border-b bg-gray-50">Dumper Owners</p>
                <div className="max-h-48 overflow-y-auto p-2 space-y-1">
                  {shownOwners.length === 0 && <p className="text-xs text-gray-400 p-1">No owners</p>}
                  {shownOwners.map((o) => (
                    <label key={o.id} className="flex items-center gap-2 text-sm px-1 py-1 rounded hover:bg-gray-50 cursor-pointer">
                      <input type="checkbox" checked={selOwners.has(o.id)} onChange={() => toggle(setSelOwners, o.id)} />
                      <span>{o.name}</span>
                      {o.phone && <span className="text-xs text-gray-400">· {o.phone}</span>}
                    </label>
                  ))}
                </div>
              </div>
            </div>
          </div>

          <div className="flex justify-end gap-3">
            <Button variant="outline" type="button" onClick={onClose}>Cancel</Button>
            <Button type="submit" loading={saving}>Publish Offer</Button>
          </div>
        </form>
      )}
    </Modal>
  );
}
