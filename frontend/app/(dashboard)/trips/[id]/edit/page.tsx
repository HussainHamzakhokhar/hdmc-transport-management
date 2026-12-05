"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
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
  TripAggregate,
} from "@/types";
import { useAuth } from "@/contexts/AuthContext";

const ROYALTY_PAID_BY_OPTIONS = [
  { value: "", label: "Select payer…" },
  { value: "HDMC", label: "Jeevay Rana Brothers" },
  { value: "CONTRACTOR", label: "Contractor (directly)" },
  { value: "ADDA_MANAGER", label: "Adda Manager (legacy)" },
];

const LIST_PAGE_SIZE = 100;

export default function EditTripPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const isFinancialReadOnly = user?.role === "CONTRACTOR" || user?.role === "DUMPER_OWNER";

  const [contractors, setContractors] = useState<Contractor[]>([]);
  const [addas, setAddas] = useState<Adda[]>([]);
  const [owners, setOwners] = useState<DumperOwner[]>([]);
  const [dumpers, setDumpers] = useState<Dumper[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [suppliers, setSuppliers] = useState<MaterialSupplier[]>([]);
  const [contracts, setContracts] = useState<Contract[]>([]);

  const [trip, setTrip] = useState<TripAggregate | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    trip_date: "",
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
    if (!id) return;
    const empty = { items: [], total: 0, page: 1, page_size: LIST_PAGE_SIZE };
    const safe = <T,>(p: Promise<{ items: T[] }>) => p.catch(() => empty as { items: T[] });
    Promise.all([
      tripsApi.get(id),
      safe(contractorsApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(addasApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(dumperOwnersApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(dumpersApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(driversApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(materialsApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(suppliersApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
      safe(contractsApi.list({ page: 1, page_size: LIST_PAGE_SIZE })),
    ])
      .then(([t, c, a, o, d, dr, m, s, con]) => {
        setTrip(t);
        setContractors(c.items);
        setAddas(a.items);
        setOwners(o.items);
        setDumpers(d.items);
        setDrivers(dr.items);
        setMaterials(m.items);
        setSuppliers(s.items);
        setContracts(con.items);
        setForm({
          trip_date: t.trip_date?.slice(0, 10) ?? "",
          builty_number: t.builty_number ?? "",
          contractor_id: t.contractor_id ?? "",
          contract_id: t.contract_id ?? "",
          adda_id: t.adda_id ?? "",
          adda_manager_id: t.adda_manager_id ?? "",
          dumper_owner_id: t.dumper_owner_id ?? "",
          dumper_id: t.dumper_id ?? "",
          driver_id: t.driver_id ?? "",
          material_id: t.material_id ?? "",
          supplier_id: t.supplier_id ?? "",
          loading_point: t.loading_point ?? "",
          destination: t.destination ?? "",
          gross_weight_kg: t.gross_weight_kg?.toString() ?? "",
          tare_weight_kg: t.tare_weight_kg?.toString() ?? "",
          gross_fare: t.gross_fare?.toString() ?? "",
          royalty_amount: t.royalty_amount?.toString() ?? "",
          royalty_paid_by: t.royalty_paid_by ?? "",
          fuel_amount: t.fuel_amount?.toString() ?? "",
          commission_amount: t.commission_amount?.toString() ?? "",
          notes: t.notes ?? "",
        });
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load trip"))
      .finally(() => setLoading(false));
  }, [id]);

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
    if (!trip) return;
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
        notes: form.notes || undefined,
      };
      if (!isFinancialReadOnly) {
        payload.gross_fare = form.gross_fare ? parseFloat(form.gross_fare) : undefined;
        payload.royalty_amount = form.royalty_amount ? parseFloat(form.royalty_amount) : undefined;
        payload.royalty_paid_by = form.royalty_paid_by || undefined;
        payload.fuel_amount = form.fuel_amount ? parseFloat(form.fuel_amount) : undefined;
        payload.commission_amount = form.commission_amount ? parseFloat(form.commission_amount) : undefined;
      }
      await tripsApi.update(trip.id, payload as Partial<import("@/types").Trip>);
      router.push(`/trips/${trip.id}`);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to update trip");
    } finally {
      setSaving(false);
    }
  }

  const f = (key: keyof typeof form, value: string) => setForm((prev) => ({ ...prev, [key]: value }));

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="w-8 h-8 border-4 border-brand-600 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!trip) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="text-center">
          <p className="text-gray-500">Trip not found</p>
          <Button variant="ghost" onClick={() => router.back()} className="mt-3">Go Back</Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1">
      <Header title={`Edit ${trip.trip_number}`} subtitle="Update trip details" />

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
        </div>

        <div className="bg-white rounded-xl border border-gray-200 p-4">
          <h2 className="text-base font-semibold text-gray-900 mb-4">Contract & Parties</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {user?.role === "SUPER_ADMIN" && (
              <>
                <Select label="Contract" value={form.contract_id} onChange={(e) => f("contract_id", e.target.value)} placeholder="Select contract" options={contracts.map((c) => ({ value: c.id, label: `${c.contract_number} — ${c.project_name}` }))} />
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
            <Select label="Material" value={form.material_id} onChange={(e) => f("material_id", e.target.value)} placeholder="Select material" options={materials.map((m) => ({ value: m.id, label: m.name }))} />
            <Select label="Loading Point / Supplier" value={form.supplier_id} onChange={(e) => f("supplier_id", e.target.value)} placeholder="Select supplier" options={suppliers.map((s) => ({ value: s.id, label: s.name }))} />
            <Input label="Loading Point" value={form.loading_point} onChange={(e) => f("loading_point", e.target.value)} hint="e.g. Sargodha Quarry" />
            <div className="sm:col-span-2">
              <Input label="Destination" value={form.destination} onChange={(e) => f("destination", e.target.value)} hint="e.g. Park View City, Islamabad" />
            </div>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-gray-200 p-4">
          <h2 className="text-base font-semibold text-gray-900 mb-4">Weighbridge / Measurement</h2>
          <p className="text-xs text-gray-500 mb-3">
            These are the trip&apos;s summary weight fields. To record a full weighbridge
            reading with a receipt and verification, use the Measurement section on the
            trip detail page instead.
          </p>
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

        {isFinancialReadOnly ? (
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 text-sm text-amber-700">
            Financial fields (fare, commission, fuel, royalty) are read-only for your role.
            Contact an Adda Manager to change them.
          </div>
        ) : (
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
        )}

        <div className="bg-white rounded-xl border border-gray-200 p-4">
          <TextArea label="Notes" value={form.notes} onChange={(e) => f("notes", e.target.value)} placeholder="Any additional information…" />
        </div>

        <div className="flex justify-end gap-3">
          <Button variant="secondary" type="button" onClick={() => router.push(`/trips/${trip.id}`)}>Cancel</Button>
          <Button type="submit" loading={saving} size="lg">Save Changes</Button>
        </div>
      </form>
    </div>
  );
}
