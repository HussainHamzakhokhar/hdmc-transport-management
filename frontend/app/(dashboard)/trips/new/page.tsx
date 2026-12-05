"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/contexts/AuthContext";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import { Select, TextArea, CurrencyInput } from "@/components/ui/Input";
import {
  tripsApi, contractorsApi, addasApi, dumperOwnersApi, dumpersApi, driversApi,
  materialsApi, suppliersApi, contractsApi,
} from "@/lib/api";
import type {
  Contractor, Adda, DumperOwner, Dumper, Driver, Material, MaterialSupplier, Contract,
} from "@/types";

const ROYALTY_PAID_BY_OPTIONS = [
  { value: "", label: "Select payer…" },
  { value: "HDMC", label: "Jeevay Rana Brothers" },
  { value: "CONTRACTOR", label: "Contractor (directly)" },
  { value: "ADDA_MANAGER", label: "Adda Manager (legacy)" },
];

const LIST_PAGE_SIZE = 100;

export default function NewTripPage() {
  const router = useRouter();
  const { user } = useAuth();
  // Contractor & contract details are HDMC-only; an adda manager's trip is always their own adda's.
  const isSuper = user?.role === "SUPER_ADMIN";

  const [contractors, setContractors] = useState<Contractor[]>([]);
  const [addas, setAddas] = useState<Adda[]>([]);
  const [owners, setOwners] = useState<DumperOwner[]>([]);
  const [dumpers, setDumpers] = useState<Dumper[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [suppliers, setSuppliers] = useState<MaterialSupplier[]>([]);
  const [contracts, setContracts] = useState<Contract[]>([]);

  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    trip_date: new Date().toISOString().split("T")[0],
    builty_number: "",
    contractor_id: "",
    contract_id: "",
    adda_id: "",
    adda_manager_id: "",
    dumper_owner_id: "",
    dumper_id: "",
    driver_id: "",
    material_id: "",
    supplier_id: "",
    loading_point: "",
    destination: "",
    gross_weight_kg: "",
    tare_weight_kg: "",
    gross_fare: "",
    royalty_amount: "",
    royalty_paid_by: "",
    fuel_amount: "",
    commission_amount: "",
    notes: "",
  });

  useEffect(() => {
    const empty = { items: [], total: 0, page: 1, page_size: LIST_PAGE_SIZE };
    const safe = <T,>(p: Promise<{ items: T[] }>) => p.catch(() => empty as { items: T[] });
    Promise.all([
      safe(contractorsApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(addasApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(dumperOwnersApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(dumpersApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(driversApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(materialsApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(suppliersApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(contractsApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
    ]).then(([c, a, o, d, dr, m, s, con]) => {
      setContractors(c.items);
      setAddas(a.items);
      setOwners(o.items);
      setDumpers(d.items);
      setDrivers(dr.items);
      setMaterials(m.items);
      setSuppliers(s.items);
      setContracts(con.items);
    });
  }, []);

  function handleContractChange(contractId: string) {
    const c = contracts.find((c) => c.id === contractId);
    if (c) {
      setForm((prev) => ({
        ...prev,
        contract_id: contractId,
        contractor_id: c.contractor_id,
        adda_id: c.adda_id ?? prev.adda_id,
        material_id: c.material_id ?? prev.material_id,
        supplier_id: c.supplier_id ?? prev.supplier_id,
        destination: c.destination ?? prev.destination,
        gross_fare: c.fare_per_trip?.toString() ?? prev.gross_fare,
      }));
    } else {
      setForm((prev) => ({ ...prev, contract_id: contractId }));
    }
  }

  function handleMaterialChange(materialId: string) {
    const m = materials.find((m) => m.id === materialId);
    setForm((prev) => ({
      ...prev,
      material_id: materialId,
      royalty_amount: m?.royalty_type === "PER_DUMPER" && m.royalty_rate
        ? m.royalty_rate.toString()
        : prev.royalty_amount,
    }));
  }

  function handleDumperChange(dumperId: string) {
    const d = dumpers.find((d) => d.id === dumperId);
    setForm((prev) => ({
      ...prev,
      dumper_id: dumperId,
      dumper_owner_id: d?.owner_id ?? prev.dumper_owner_id,
      driver_id: d?.driver_id ?? prev.driver_id,
    }));
  }

  const grossW = parseFloat(form.gross_weight_kg) || 0;
  const tareW = parseFloat(form.tare_weight_kg) || 0;
  const netW = grossW && tareW ? grossW - tareW : 0;
  const netT = netW ? netW / 1000 : 0;
  const grossFare = parseFloat(form.gross_fare) || 0;
  const commission = parseFloat(form.commission_amount) || 0;
  const fuel = parseFloat(form.fuel_amount) || 0;
  const netPay = grossFare ? grossFare - commission - fuel : 0;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const payload: Record<string, unknown> = {
        trip_date: form.trip_date,
        builty_number: form.builty_number || undefined,
        contractor_id: form.contractor_id || undefined,
        contract_id: form.contract_id || undefined,
        adda_id: form.adda_id || undefined,
        adda_manager_id: form.adda_manager_id || undefined,
        dumper_owner_id: form.dumper_owner_id || undefined,
        dumper_id: form.dumper_id || undefined,
        driver_id: form.driver_id || undefined,
        material_id: form.material_id || undefined,
        supplier_id: form.supplier_id || undefined,
        loading_point: form.loading_point || undefined,
        destination: form.destination || undefined,
        gross_weight_kg: form.gross_weight_kg ? parseFloat(form.gross_weight_kg) : undefined,
        tare_weight_kg: form.tare_weight_kg ? parseFloat(form.tare_weight_kg) : undefined,
        gross_fare: form.gross_fare ? parseFloat(form.gross_fare) : undefined,
        royalty_amount: form.royalty_amount ? parseFloat(form.royalty_amount) : undefined,
        royalty_paid_by: form.royalty_paid_by || undefined,
        fuel_amount: form.fuel_amount ? parseFloat(form.fuel_amount) : undefined,
        commission_amount: form.commission_amount ? parseFloat(form.commission_amount) : undefined,
        notes: form.notes || undefined,
      };
      const trip = await tripsApi.create(payload as Partial<import("@/types").Trip>);
      router.push(`/trips/${trip.id}`);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to create trip");
    } finally {
      setSaving(false);
    }
  }

  const f = (key: keyof typeof form, value: string) => setForm((prev) => ({ ...prev, [key]: value }));

  return (
    <div className="flex-1">
      <Header title="New Trip" subtitle="Create a new transportation trip (saved as Draft)" />

      <form onSubmit={handleSubmit} className="p-6 space-y-6">
        {error && (
          <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-700">
            {error}
          </div>
        )}

        <div className="bg-white rounded-xl border border-gray-200 p-4">
          <h2 className="text-base font-semibold text-gray-900 mb-4">Trip Information</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input label="Trip Date" type="date" required value={form.trip_date} onChange={(e) => f("trip_date", e.target.value)} />
            <Input label="Builty Number" value={form.builty_number} onChange={(e) => f("builty_number", e.target.value)} hint="e.g. 852" />
          </div>
          <p className="text-xs text-gray-500 mt-3">New trips are created in <strong>Draft</strong> status. Advance status from the trip detail page.</p>
        </div>

        <div className="bg-white rounded-xl border border-gray-200 p-4">
          <h2 className="text-base font-semibold text-gray-900 mb-4">Contract & Parties</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {isSuper && (
              <>
                <Select label="Contract" value={form.contract_id} onChange={(e) => handleContractChange(e.target.value)} placeholder="Select contract" options={contracts.map((c) => ({ value: c.id, label: `${c.contract_number} — ${c.project_name}` }))} />
                <Select label="Contractor" value={form.contractor_id} onChange={(e) => f("contractor_id", e.target.value)} placeholder="Select contractor" options={contractors.map((c) => ({ value: c.id, label: c.name }))} />
                <Select label="Adda" value={form.adda_id} onChange={(e) => f("adda_id", e.target.value)} placeholder="Select adda" options={addas.map((a) => ({ value: a.id, label: a.name }))} />
              </>
            )}
            <Select label="Dumper Owner" value={form.dumper_owner_id} onChange={(e) => f("dumper_owner_id", e.target.value)} placeholder="Select owner" options={owners.map((o) => ({ value: o.id, label: o.name }))} />
            <Select label="Dumper / Vehicle" value={form.dumper_id} onChange={(e) => handleDumperChange(e.target.value)} placeholder="Select dumper" options={dumpers.map((d) => ({ value: d.id, label: d.vehicle_number + (d.owner_name ? ` (${d.owner_name})` : "") }))} />
            <Select label="Driver" value={form.driver_id} onChange={(e) => f("driver_id", e.target.value)} placeholder="Select driver" options={drivers.map((d) => ({ value: d.id, label: d.name }))} />
          </div>
        </div>

        <div className="bg-white rounded-xl border border-gray-200 p-4">
          <h2 className="text-base font-semibold text-gray-900 mb-4">Material & Route</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <Select label="Material" value={form.material_id} onChange={(e) => handleMaterialChange(e.target.value)} placeholder="Select material" options={materials.map((m) => ({ value: m.id, label: m.name }))} />
            <Select label="Loading Point / Supplier" value={form.supplier_id} onChange={(e) => f("supplier_id", e.target.value)} placeholder="Select supplier" options={suppliers.map((s) => ({ value: s.id, label: s.name }))} />
            <Input label="Loading Point" value={form.loading_point} onChange={(e) => f("loading_point", e.target.value)} hint="e.g. Sargodha Quarry" />
            <div className="sm:col-span-2">
              <Input label="Destination" value={form.destination} onChange={(e) => f("destination", e.target.value)} hint="e.g. Park View City, Islamabad" />
            </div>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-gray-200 p-4">
          <h2 className="text-base font-semibold text-gray-900 mb-4">Weighbridge / Measurement</h2>
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
            <Input label="Gross Weight (kg)" type="number" value={form.gross_weight_kg} onChange={(e) => f("gross_weight_kg", e.target.value)} hint="e.g. 57610" />
            <Input label="Tare / Empty Weight (kg)" type="number" value={form.tare_weight_kg} onChange={(e) => f("tare_weight_kg", e.target.value)} hint="e.g. 13505" />
            <div className="space-y-1">
              <label className="block text-sm font-medium text-gray-700">Net Weight (kg)</label>
              <div className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg text-sm font-mono text-gray-700">
                {netW > 0 ? netW.toLocaleString() : "—"}
              </div>
              <p className="text-xs text-gray-400">Gross − Tare</p>
            </div>
            <div className="space-y-1">
              <label className="block text-sm font-medium text-gray-700">Net Tons</label>
              <div className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg text-sm font-mono text-emerald-700 font-bold">
                {netT > 0 ? netT.toFixed(3) : "—"}
              </div>
              <p className="text-xs text-gray-400">Net Weight / 1000</p>
            </div>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-gray-200 p-4">
          <h2 className="text-base font-semibold text-gray-900 mb-4">Financial Details</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <CurrencyInput label="Gross Fare" value={form.gross_fare} onChange={(v) => f("gross_fare", v)} hint="Transportation fare" />
            <CurrencyInput label="Commission" value={form.commission_amount} onChange={(v) => f("commission_amount", v)} hint="Adda Manager deduction" />
            <CurrencyInput label="Fuel Amount" value={form.fuel_amount} onChange={(v) => f("fuel_amount", v)} hint="Provided by Adda" />
          </div>

          {grossFare > 0 && (
            <div className="mt-4 bg-brand-950 rounded-xl p-4 text-white font-mono text-sm border border-white/10 shadow-card">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-center">
                <div>
                  <p className="text-brand-300 text-xs">Gross Fare</p>
                  <p className="font-bold">Rs. {grossFare.toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-red-300 text-xs">− Commission</p>
                  <p className="font-bold text-red-300">Rs. {commission.toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-red-300 text-xs">− Fuel</p>
                  <p className="font-bold text-red-300">Rs. {fuel.toLocaleString()}</p>
                </div>
                <div className="border-l border-white/20">
                  <p className="text-emerald-300 text-xs">= Net Dumper Payment</p>
                  <p className="font-black text-emerald-300 text-lg">Rs. {netPay.toLocaleString()}</p>
                </div>
              </div>
            </div>
          )}

          <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-4">
            <CurrencyInput label="Royalty Amount" value={form.royalty_amount} onChange={(v) => f("royalty_amount", v)} hint="Auto-filled from material settings" />
            <Select label="Royalty Paid By" value={form.royalty_paid_by} onChange={(e) => f("royalty_paid_by", e.target.value)} options={ROYALTY_PAID_BY_OPTIONS} />
          </div>
          <div className="mt-2 bg-amber-50 border border-amber-200 rounded-lg p-3 text-xs text-amber-700">
            <strong>Note:</strong> Royalty, fuel and material paid by Jeevay Rana Brothers are deducted from the dumper&apos;s fare (not a royalty the contractor pays directly).
          </div>
        </div>

        <div className="bg-white rounded-xl border border-gray-200 p-4">
          <TextArea label="Notes" value={form.notes} onChange={(e) => f("notes", e.target.value)} placeholder="Any additional information…" />
        </div>

        <div className="flex justify-end gap-3">
          <Button variant="secondary" type="button" onClick={() => router.back()}>Cancel</Button>
          <Button type="submit" loading={saving} size="lg">Create Trip</Button>
        </div>
      </form>
    </div>
  );
}
