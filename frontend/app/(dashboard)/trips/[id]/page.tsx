"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  Edit2, Truck, Scale, CreditCard, CheckCircle, MapPin,
  FileText, Upload, ChevronRight, ChevronDown, ChevronUp,
  Banknote, History, Clock, Fuel as FuelIcon, Percent, QrCode, Factory,
  ShieldCheck, CircleCheck, CircleDashed, CircleAlert, Receipt,
} from "lucide-react";
import Header from "@/components/layout/Header";
import BrandLogo from "@/components/brand/BrandLogo";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import { Select } from "@/components/ui/Input";
import StatusBadge from "@/components/trips/TripStatusBadge";
import {
  tripsApi, documentsApi, reachingApi, contractsApi, addasApi,
  measurementsApi, royaltyApi, fuelApi, commissionApi, materialLoadingsApi,
} from "@/lib/api";
import type {
  TripAggregate, ReachingRecord, TripDocument,
  AuditLogEntry, DocumentType, Contract, AddaManager,
  Measurement, RoyaltyRecord, FuelRecord, CommissionRecord, UserRole, TripCheck, TripStatus,
} from "@/types";
import { formatCurrency, formatDate, formatWeight, formatTons, tripStatusLabel } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";
import { useLiveRefresh } from "@/hooks/useLiveRefresh";
import { useReceiptViewer } from "@/components/shared/ReceiptViewer";

const STATUS_PROGRESSION = [
  "DRAFT", "ASSIGNED", "BUILTY_ISSUED", "LOADING", "LOADED",
  "ON_ROUTE", "REACHED", "MEASUREMENT_VERIFIED", "PAYMENT_PENDING", "PAID", "COMPLETED",
] as const;

const DOCUMENT_TYPES: { value: DocumentType; label: string }[] = [
  { value: "BUILTY", label: "Builty" },
  { value: "WEIGHBRIDGE", label: "Weighbridge" },
  { value: "ROYALTY_RECEIPT", label: "Royalty Receipt" },
  { value: "FUEL_RECEIPT", label: "Fuel Receipt" },
  { value: "MATERIAL_RECEIPT", label: "Material / Loading Receipt" },
  { value: "REACHING_RECEIPT", label: "Reaching / Delivery Proof" },
  { value: "PAYMENT_RECEIPT", label: "Payment Receipt" },
  { value: "OTHER", label: "Other" },
];

// Mirrors the backend's upload rules (app/core/redaction.py) — the server enforces them.
const UPLOADABLE: Record<UserRole, DocumentType[] | "ALL"> = {
  SUPER_ADMIN: "ALL",
  ADDA_MANAGER: "ALL",
  DUMPER_OWNER: ["BUILTY", "WEIGHBRIDGE", "ROYALTY_RECEIPT", "FUEL_RECEIPT", "REACHING_RECEIPT", "MATERIAL_RECEIPT", "OTHER"],
  CONTRACTOR: ["ROYALTY_RECEIPT", "REACHING_RECEIPT"],
  DRIVER: ["BUILTY", "WEIGHBRIDGE", "ROYALTY_RECEIPT", "REACHING_RECEIPT", "FUEL_RECEIPT", "MATERIAL_RECEIPT"],
  FUEL_PROVIDER: ["FUEL_RECEIPT"],
  MATERIAL_PROVIDER: ["MATERIAL_RECEIPT", "ROYALTY_RECEIPT", "WEIGHBRIDGE"],
};

function InfoRow({ label, value }: { label: string; value?: React.ReactNode }) {
  return (
    <div className="flex items-start gap-2 py-2 border-b border-gray-50 last:border-0">
      <span className="text-xs font-medium text-gray-500 w-36 flex-shrink-0 pt-0.5">{label}</span>
      <span className="text-sm text-gray-800 flex-1">{value ?? <span className="text-gray-400">—</span>}</span>
    </div>
  );
}

function Card({ title, icon: Icon, children, className }: {
  title: string;
  icon: React.ElementType;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`bg-white rounded-xl border border-gray-200 overflow-hidden ${className ?? ""}`}>
      <div className="flex items-center gap-2 px-4 py-2.5 border-b border-gray-100 bg-gray-50">
        <Icon className="w-4 h-4 text-brand-600" />
        <h3 className="text-sm font-semibold text-gray-900">{title}</h3>
      </div>
      <div className="px-4 py-2.5">{children}</div>
    </div>
  );
}

const CHECK_LABELS: Record<TripCheck["key"], { title: string; who: string }> = {
  contract: { title: "Contract issued", who: "Jeevay Rana Brothers" },
  fuel: { title: "Fuel as per receipt", who: "Petrol pump" },
  material: { title: "Material loaded as per receipt", who: "Material provider" },
  delivery: { title: "Delivery: material OK & weight complete", who: "Contractor" },
};

function checkText(c: TripCheck): string {
  if (c.key === "contract") return c.state === "ok" ? (c.detail ? `Contract ${c.detail}` : "Issued") : "No contract linked";
  if (c.key === "delivery") {
    if (c.state === "ok") return "Confirmed by contractor";
    if (c.state === "problem") {
      const missing = [c.material_ok ? null : "material", c.weight_ok ? null : "weight"].filter(Boolean).join(" & ");
      return `Not OK: ${missing}${c.remarks ? ` — ${c.remarks}` : ""}`;
    }
    return c.state === "pending" ? "Reached — waiting for contractor" : "Not reached yet";
  }
  if (c.state === "none") return "Nothing recorded yet";
  return `${c.confirmed ?? 0} of ${c.total ?? 0} confirmed`;
}

function ChecksPanel({ checks }: { checks: TripCheck[] }) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
      <div className="flex items-center gap-2 px-4 py-2.5 border-b border-gray-100 bg-gray-50">
        <ShieldCheck className="w-4 h-4 text-brand-600" />
        <h3 className="text-sm font-semibold text-gray-900">Checks</h3>
      </div>
      <ul className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 divide-y sm:divide-y-0 divide-gray-100">
        {checks.map((c) => {
          const Icon = c.state === "ok" ? CircleCheck : c.state === "problem" ? CircleAlert : CircleDashed;
          const color = c.state === "ok" ? "text-emerald-600" : c.state === "problem" ? "text-red-600" : c.state === "pending" ? "text-amber-500" : "text-gray-300";
          return (
            <li key={c.key} className="flex items-start gap-2.5 px-4 py-3">
              <Icon className={`w-7 h-7 flex-shrink-0 ${color}`} />
              <div className="min-w-0">
                <p className="text-sm font-semibold text-gray-900">{CHECK_LABELS[c.key].title}</p>
                <p className="text-xs text-gray-500">{CHECK_LABELS[c.key].who}</p>
                <p className={`text-xs mt-0.5 ${c.state === "problem" ? "text-red-700" : "text-gray-700"}`}>{checkText(c)}</p>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export default function TripDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const isAdmin = user?.role === "SUPER_ADMIN" || user?.role === "ADDA_MANAGER";
  const isHdmc = user?.role === "SUPER_ADMIN";
  const role = user?.role;
  const seesMoney = isAdmin || role === "DUMPER_OWNER";
  const uploadable = role ? UPLOADABLE[role] : [];
  const docTypes = uploadable === "ALL" ? DOCUMENT_TYPES : DOCUMENT_TYPES.filter((t) => uploadable.includes(t.value));

  const [trip, setTrip] = useState<TripAggregate | null>(null);
  const [contract, setContract] = useState<Contract | null>(null);
  const [addaManager, setAddaManager] = useState<AddaManager | null>(null);
  const [reaching, setReaching] = useState<ReachingRecord | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState(false);
  const [auditOpen, setAuditOpen] = useState(false);
  const [uploadType, setUploadType] = useState<DocumentType | "">("");
  const [docList, setDocList] = useState<TripDocument[]>([]);
  const [uploading, setUploading] = useState(false);
  const [reachingNotes, setReachingNotes] = useState("");
  const [receiverName, setReceiverName] = useState("");
  const [receiverPhone, setReceiverPhone] = useState("");
  const [statusSelect, setStatusSelect] = useState("");
  const [delivery, setDelivery] = useState({ material_ok: false, weight_ok: false, remarks: "" });

  // Financial sub-resources — Measurement / Royalty / Fuel / Commission
  const [measurementList, setMeasurementList] = useState<Measurement[]>([]);
  const [royalties, setRoyalties] = useState<RoyaltyRecord[]>([]);
  const [fuelRecords, setFuelRecords] = useState<FuelRecord[]>([]);
  const [commissionRecord, setCommissionRecord] = useState<CommissionRecord | null>(null);
  const [savingSub, setSavingSub] = useState(false);

  const [measurementForm, setMeasurementForm] = useState({
    gross_weight_kg: "", tare_weight_kg: "", weighbridge_name: "", receipt_number: "", measurement_date: "",
  });
  const [royaltyForm, setRoyaltyForm] = useState({
    amount: "", paid_by: "", receipt_number: "", payment_date: "", deduct_from_fare: true,
  });
  const [fuelForm, setFuelForm] = useState({
    fuel_amount: "", fuel_liters: "", fuel_provider: "ADDA_MANAGER", receipt_number: "", deduct_from_fare: true, payer: "HDMC",
  });
  const [commissionForm, setCommissionForm] = useState({
    commission_type: "FIXED_AMOUNT", commission_amount: "", commission_rate: "",
  });

  const loadTrip = useCallback(async () => {
    if (!id) return;
    const data = await tripsApi.get(id);
    setTrip(data);
    setAuditLogs((data.audit_trail as AuditLogEntry[] | undefined) ?? []);
    return data;
  }, [id]);

  const loadRelated = useCallback(async (data: TripAggregate, quiet = false) => {
    const tasks: Promise<void>[] = [
      reachingApi.get(data.id).then((r) => {
        setReaching(r);
        // A quiet (live) refresh must not wipe what someone is typing.
        if (!quiet) {
          setReceiverName(r?.receiver_name ?? "");
          setReceiverPhone(r?.receiver_phone ?? "");
        }
      }).catch(() => setReaching(null)),
      documentsApi.list(data.id).then(setDocList).catch(() => setDocList([])),
      measurementsApi.get(data.id).then(setMeasurementList).catch(() => setMeasurementList([])),
      royaltyApi.get(data.id).then(setRoyalties).catch(() => setRoyalties([])),
    ];
    // Fuel and commission are hidden from roles that may not see them (backend returns 404).
    const r = user?.role;
    if (r !== "CONTRACTOR" && r !== "MATERIAL_PROVIDER") {
      tasks.push(fuelApi.list(data.id).then(setFuelRecords).catch(() => setFuelRecords([])));
    }
    if (r === "SUPER_ADMIN" || r === "ADDA_MANAGER" || r === "DUMPER_OWNER") {
      tasks.push(commissionApi.get(data.id).then(setCommissionRecord).catch(() => setCommissionRecord(null)));
    }
    if (data.contract_id && (user?.role === "SUPER_ADMIN" || user?.role === "CONTRACTOR")) {
      tasks.push(
        contractsApi.get(data.contract_id).then(setContract).catch(() => setContract(null))
      );
    } else {
      setContract(null);
    }
    if (data.adda_manager_id && user?.role === "SUPER_ADMIN") {
      tasks.push(
        addasApi.listManagers()
          .then((managers) => setAddaManager(managers.find((m) => m.id === data.adda_manager_id) ?? null))
          .catch(() => setAddaManager(null))
      );
    } else {
      setAddaManager(null);
    }
    await Promise.all(tasks);
  }, [user?.role]);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    loadTrip()
      .then((data) => { if (data) return loadRelated(data); })
      .finally(() => setLoading(false));
  }, [id, loadTrip, loadRelated]);

  // Pump / loading point / contractor ticked something → show it here.
  useLiveRefresh(() => {
    loadTrip()
      .then((data) => { if (data) return loadRelated(data, true); })
      .catch(() => {});
  });

  async function refreshAll() {
    const data = await loadTrip();
    if (data) await loadRelated(data);
  }

  async function advanceStatus() {
    if (!trip) return;
    const idx = STATUS_PROGRESSION.indexOf(trip.trip_status as typeof STATUS_PROGRESSION[number]);
    if (idx < 0 || idx >= STATUS_PROGRESSION.length - 1) return;
    const nextStatus = STATUS_PROGRESSION[idx + 1];
    setUpdating(true);
    try {
      await tripsApi.transition(trip.id, nextStatus);
      await refreshAll();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Update failed");
    } finally {
      setUpdating(false);
    }
  }

  async function setStatus(to: string) {
    if (!trip || !to || to === trip.trip_status) return;
    if (!confirm(`Set trip ${trip.trip_number} to "${tripStatusLabel(to as TripStatus)}"?`)) return;
    setUpdating(true);
    try {
      await tripsApi.transition(trip.id, to, true);
      setStatusSelect("");
      await refreshAll();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Status change failed");
    } finally {
      setUpdating(false);
    }
  }

  async function handleStatusChange() {
    await setStatus(statusSelect);
  }

  async function runAction(fn: () => Promise<unknown>, failMsg: string) {
    setSavingSub(true);
    try {
      await fn();
      await refreshAll();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : failMsg);
    } finally {
      setSavingSub(false);
    }
  }

  async function handleDeliveryCheck() {
    if (!trip) return;
    if (!delivery.material_ok || !delivery.weight_ok) {
      if (!delivery.remarks.trim()) {
        alert("Please write what is wrong (remarks) before sending.");
        return;
      }
      if (!confirm("You did not tick both checks. Jeevay Rana Brothers will be told there is a problem. Send?")) return;
    } else if (!confirm("Confirm that the material is OK and the weight is complete? This releases the dumper's payment.")) {
      return;
    }
    await runAction(
      () => reachingApi.deliveryCheck(trip.id, { ...delivery, remarks: delivery.remarks.trim() || undefined }),
      "Could not confirm delivery",
    );
  }

  async function cancelTrip() {
    if (!trip || !confirm(`Cancel Trip ${trip.trip_number}? This action records the cancellation.`)) return;
    setUpdating(true);
    try {
      await tripsApi.cancel(trip.id);
      await refreshAll();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Cancel failed");
    } finally {
      setUpdating(false);
    }
  }

  async function handleDocumentUpload(e: React.ChangeEvent<HTMLInputElement>) {
    if (!trip || !e.target.files?.[0]) return;
    const type = (uploadType || docTypes[0]?.value) as DocumentType | undefined;
    if (!type) return;
    setUploading(true);
    try {
      await documentsApi.upload(trip.id, e.target.files[0], type);
      await refreshAll();
      e.target.value = "";
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function handleRecordReaching() {
    if (!trip) return;
    if (receiverPhone && !/^(\+92|0)\d{9,10}$/.test(receiverPhone.replace(/[\s-]/g, ""))) {
      alert("Receiver phone must be like 03001234567");
      return;
    }
    setUpdating(true);
    try {
      if (reaching) {
        await reachingApi.update(reaching.id, { status: "REACHED", notes: reachingNotes || undefined });
      } else {
        await reachingApi.create(trip.id, {
          status: "REACHED",
          receiver_name: receiverName || undefined,
          receiver_phone: receiverPhone || undefined,
          notes: reachingNotes || undefined,
        });
      }
      await refreshAll();
      setReachingNotes("");
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Failed to record reaching");
    } finally {
      setUpdating(false);
    }
  }

  async function handleRecordMeasurement() {
    if (!trip) return;
    setSavingSub(true);
    try {
      await measurementsApi.create(trip.id, {
        gross_weight_kg: parseFloat(measurementForm.gross_weight_kg),
        tare_weight_kg: parseFloat(measurementForm.tare_weight_kg),
        weighbridge_name: measurementForm.weighbridge_name || undefined,
        receipt_number: measurementForm.receipt_number || undefined,
        measurement_date: measurementForm.measurement_date || undefined,
      });
      setMeasurementForm({ gross_weight_kg: "", tare_weight_kg: "", weighbridge_name: "", receipt_number: "", measurement_date: "" });
      await refreshAll();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Failed to record measurement");
    } finally {
      setSavingSub(false);
    }
  }

  async function handleVerifyMeasurement(measurementId: string) {
    setSavingSub(true);
    try {
      await measurementsApi.verify(measurementId);
      await refreshAll();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Failed to verify measurement");
    } finally {
      setSavingSub(false);
    }
  }

  async function handleRecordRoyalty() {
    if (!trip || !royaltyForm.paid_by) return;
    setSavingSub(true);
    try {
      await royaltyApi.create(trip.id, {
        // empty = calculate from the material's royalty rule (per dumper / per ton / fixed)
        amount: royaltyForm.amount ? parseFloat(royaltyForm.amount) : undefined,
        paid_by: royaltyForm.paid_by as RoyaltyRecord["paid_by"],
        receipt_number: royaltyForm.receipt_number || undefined,
        payment_date: royaltyForm.payment_date || undefined,
        deduct_from_fare: royaltyForm.paid_by === "CONTRACTOR" ? false : royaltyForm.deduct_from_fare,
      });
      setRoyaltyForm({ amount: "", paid_by: "", receipt_number: "", payment_date: "", deduct_from_fare: true });
      await refreshAll();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Failed to record royalty");
    } finally {
      setSavingSub(false);
    }
  }

  async function handleMarkRoyaltyPaid(r: RoyaltyRecord) {
    setSavingSub(true);
    try {
      await royaltyApi.update(r.id, { status: "PAID" });
      await refreshAll();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Failed to update royalty");
    } finally {
      setSavingSub(false);
    }
  }

  async function handleRecordFuel() {
    if (!trip) return;
    setSavingSub(true);
    try {
      await fuelApi.create(trip.id, {
        fuel_amount: parseFloat(fuelForm.fuel_amount),
        fuel_liters: fuelForm.fuel_liters ? parseFloat(fuelForm.fuel_liters) : undefined,
        fuel_provider: fuelForm.fuel_provider as FuelRecord["fuel_provider"],
        receipt_number: fuelForm.receipt_number || undefined,
        deduct_from_fare: fuelForm.deduct_from_fare,
        payer: fuelForm.payer as FuelRecord["payer"],
      });
      setFuelForm({ fuel_amount: "", fuel_liters: "", fuel_provider: "ADDA_MANAGER", receipt_number: "", deduct_from_fare: true, payer: "HDMC" });
      await refreshAll();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Failed to record fuel");
    } finally {
      setSavingSub(false);
    }
  }

  async function attachReceipt(kind: "fuel" | "royalty", recordId: string, file?: File) {
    if (!file) return;
    setSavingSub(true);
    try {
      await documentsApi.attachReceipt(kind, recordId, file);
      await refreshAll();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setSavingSub(false);
    }
  }

  const { openReceipt } = useReceiptViewer();
  function receiptLink(documentId?: string | null) {
    const d = documentId ? docList.find((x) => x.id === documentId) : undefined;
    return d?.download_url ? (
      <button type="button" onClick={() => openReceipt(d)} className="text-xs text-brand-700 hover:underline">Receipt</button>
    ) : null;
  }

  function receiptUpload(kind: "fuel" | "royalty", recordId: string) {
    return (
      <label className="text-xs text-brand-700 hover:underline cursor-pointer no-print">
        Upload receipt
        <input type="file" accept="image/*,application/pdf" className="hidden" onChange={(e) => attachReceipt(kind, recordId, e.target.files?.[0])} />
      </label>
    );
  }

  async function handleUpsertCommission() {
    if (!trip) return;
    setSavingSub(true);
    try {
      await commissionApi.upsert(trip.id, {
        commission_type: commissionForm.commission_type as CommissionRecord["commission_type"],
        commission_amount: commissionForm.commission_amount ? parseFloat(commissionForm.commission_amount) : 0,
        commission_rate: commissionForm.commission_rate ? parseFloat(commissionForm.commission_rate) : undefined,
      });
      await refreshAll();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Failed to update commission");
    } finally {
      setSavingSub(false);
    }
  }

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

  const currentIdx = STATUS_PROGRESSION.indexOf(trip.trip_status as typeof STATUS_PROGRESSION[number]);
  const canAdvance = isAdmin && !isHdmc && currentIdx >= 0 && currentIdx < STATUS_PROGRESSION.length - 1 && trip.trip_status !== "CANCELLED";
  const nextStatus = canAdvance ? STATUS_PROGRESSION[currentIdx + 1] : null;

  const grossFare = trip.gross_fare ?? 0;
  const commission = trip.commission_amount ?? 0;
  const fuel = trip.fuel_amount ?? 0;
  const royalty = trip.royalty_amount ?? 0;
  const royaltyDeducted = trip.royalty_deducted ?? 0;
  const materialDeducted = trip.material_deducted ?? 0;
  const canRecordReaching = (isAdmin || role === "DRIVER" || role === "DUMPER_OWNER") && trip.trip_status !== "CANCELLED";
  const canCheckDelivery = (role === "CONTRACTOR" || isHdmc) && trip.trip_status !== "CANCELLED" && reaching?.status !== "VERIFIED";

  const measurement = trip.measurements?.[0];
  const grossKg = measurement?.gross_weight_kg ?? trip.gross_weight_kg;
  const tareKg = measurement?.tare_weight_kg ?? trip.tare_weight_kg;
  const netKg = measurement?.net_weight_kg ?? trip.net_weight_kg;
  const netTons = measurement?.net_tons ?? trip.net_tons;

  const documents = docList;
  const payments = trip.payments ?? [];

  let runningBalance = trip.net_dumper_payment ?? 0;
  const paymentsWithBalance = payments.map((p) => {
    const paid = p.paid_amount ?? p.amount ?? 0;
    runningBalance -= paid;
    return { ...p, paid, balance: runningBalance };
  });

  const breadcrumbParts = [
    trip.contractor_name && { label: trip.contractor_name, href: trip.contractor_id ? `/contractors` : undefined },
    contract && { label: contract.contract_number, href: `/contracts` },
    trip.adda_name && { label: trip.adda_name, href: trip.adda_id ? `/addas` : undefined },
    addaManager && { label: addaManager.name },
  ].filter(Boolean) as { label: string; href?: string }[];

  return (
    <div className="flex-1">
      <Header
        title={trip.trip_number}
        subtitle={trip.builty_number ? `Builty: ${trip.builty_number}` : formatDate(trip.trip_date)}
        actions={
          <div className="flex flex-wrap items-center gap-2 no-print">
            <StatusBadge status={trip.trip_status} type="trip" />
            {canAdvance && (
              <Button
                size="sm"
                icon={<CheckCircle className="w-4 h-4" />}
                loading={updating}
                onClick={advanceStatus}
              >
                Advance to {nextStatus ? tripStatusLabel(nextStatus) : ""}
              </Button>
            )}
            {isHdmc && (
              <div className="flex items-center gap-1">
                <select
                  value={statusSelect}
                  onChange={(e) => setStatusSelect(e.target.value)}
                  className="px-2 py-1.5 text-xs border border-gray-200 rounded-lg bg-white"
                >
                  <option value="">Change status…</option>
                  {[...STATUS_PROGRESSION, "CANCELLED" as const].filter((s) => s !== trip.trip_status).map((s) => (
                    <option key={s} value={s}>{tripStatusLabel(s)}</option>
                  ))}
                </select>
                <Button size="sm" variant="outline" loading={updating} disabled={!statusSelect} onClick={handleStatusChange}>
                  Apply
                </Button>
              </div>
            )}
            {seesMoney && trip.net_dumper_payment != null && (
              <Link href={`/trips/${trip.id}/receipt`}>
                <Button size="sm" variant="outline" icon={<Receipt className="w-4 h-4" />}>Receipt</Button>
              </Link>
            )}
            {isAdmin && trip.trip_status !== "CANCELLED" && trip.trip_status !== "COMPLETED" && (
              <Link href={`/trips/${trip.id}/edit`}>
                <Button size="sm" variant="outline" icon={<Edit2 className="w-4 h-4" />}>Edit</Button>
              </Link>
            )}
            {isAdmin && trip.trip_status !== "CANCELLED" && (
              <Button size="sm" variant="danger" loading={updating} onClick={cancelTrip}>Cancel Trip</Button>
            )}
          </div>
        }
      />

      <div className="p-6 print-document space-y-4">
        <div className="print-only hidden mb-4">
          <BrandLogo size="lg" className="print-logo mb-2" />
          <p className="text-lg font-bold text-brand-950">Jeevay Rana Brothers Stone Suppliers</p>
          <p className="print-meta">Trip Record — Generated {formatDate(new Date().toISOString())}</p>
        </div>

        {/* Parties breadcrumb */}
        {breadcrumbParts.length > 0 && (
          <div className="bg-white rounded-xl border border-gray-200 px-4 py-2.5">
            <p className="text-xs font-medium text-gray-500 mb-1">Parties</p>
            <div className="flex flex-wrap items-center gap-1 text-sm">
              {breadcrumbParts.map((part, i) => (
                <span key={part.label} className="flex items-center gap-1">
                  {i > 0 && <ChevronRight className="w-3.5 h-3.5 text-gray-400" />}
                  {part.href ? (
                    <Link href={part.href} className="text-brand-700 hover:underline font-medium">{part.label}</Link>
                  ) : (
                    <span className="text-gray-800 font-medium">{part.label}</span>
                  )}
                </span>
              ))}
            </div>
          </div>
        )}

        {trip.dispatch_code && (
          <div className="bg-orange-50 border border-orange-200 rounded-xl px-4 py-3 flex flex-wrap items-center gap-x-6 gap-y-2">
            <div className="flex items-center gap-2">
              <QrCode className="w-5 h-5 text-orange-600" />
              <div>
                <p className="text-xs text-orange-700">Dispatch code — show at the pump & loading point</p>
                <p className="text-2xl font-mono font-black tracking-widest text-orange-800">{trip.dispatch_code}</p>
              </div>
            </div>
            {trip.offer_number && <p className="text-sm text-gray-700">Offer <span className="font-mono">{trip.offer_number}</span></p>}
            {trip.fuel_station_name && (
              <p className="text-sm text-gray-700">Fuel: {trip.fuel_station_name}{trip.fuel_limit_liters ? ` · up to ${trip.fuel_limit_liters} L` : ""}</p>
            )}
            {trip.supplier_name && <p className="text-sm text-gray-700">Load at: {trip.supplier_name}</p>}
          </div>
        )}

        {trip.checks && trip.checks.length > 0 && <ChecksPanel checks={trip.checks} />}

        {/* Trip info + Financial summary */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Card title="Trip Info" icon={Truck}>
            <InfoRow label="Builty #" value={trip.builty_number ? <span className="font-mono font-bold">{trip.builty_number}</span> : undefined} />
            <InfoRow label="Vehicle" value={<span className="font-mono font-bold text-brand-700">{trip.vehicle_number ?? "—"}</span>} />
            <InfoRow label="Driver" value={trip.driver_name} />
            <InfoRow label="Material" value={trip.material_name} />
            <InfoRow label="Supplier" value={trip.supplier_name} />
            <InfoRow
              label="Route"
              value={
                <span>
                  {trip.loading_point ?? "—"} → {trip.destination ?? "—"}
                </span>
              }
            />
            <InfoRow label="Trip Date" value={formatDate(trip.trip_date)} />
            {trip.dumper_owner_name && <InfoRow label="Dumper Owner" value={trip.dumper_owner_name} />}
          </Card>

          {!seesMoney ? (
            <Card title="Royalty & Delivery" icon={Banknote}>
              {role === "CONTRACTOR" && contract?.fare_per_trip != null && (
                <InfoRow label="Fare per dumper" value={formatCurrency(contract.fare_per_trip)} />
              )}
              {trip.royalty_amount != null && <InfoRow label="Royalty" value={formatCurrency(trip.royalty_amount)} />}
              {trip.royalty_paid_by && <InfoRow label="Royalty paid by" value={trip.royalty_paid_by === "HDMC" ? "Jeevay Rana Brothers" : trip.royalty_paid_by === "CONTRACTOR" ? "Contractor (directly)" : trip.royalty_paid_by.replace("_", " ")} />}
              {trip.royalty_status && <InfoRow label="Royalty status" value={trip.royalty_status} />}
              <div className="mt-2 flex items-center gap-2">
                <StatusBadge status={trip.reaching_status} type="reaching" />
              </div>
            </Card>
          ) : (
          <Card title="Financial Summary" icon={CreditCard}>
            <div className="space-y-2 font-mono text-sm py-1">
              <div className="flex justify-between py-1 border-b border-gray-100">
                <span className="text-gray-600">Gross Fare</span>
                <span className="font-semibold">{formatCurrency(grossFare)}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-gray-100 text-red-600">
                <span>− Commission</span>
                <span>{formatCurrency(commission)}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-gray-100 text-red-600">
                <span>− Fuel</span>
                <span>{formatCurrency(fuel)}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-gray-100 text-red-600">
                <span>− Royalty</span>
                <span>{formatCurrency(royaltyDeducted)}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-gray-100 text-red-600">
                <span>− Material</span>
                <span>{formatCurrency(materialDeducted)}</span>
              </div>
              <div className="flex justify-between py-2 text-emerald-700 font-black text-base border-t-2 border-gray-200">
                <span>= Net Payment</span>
                <span>{formatCurrency(trip.net_dumper_payment)}</span>
              </div>
            </div>
            {royalty > royaltyDeducted && (
              <p className="text-xs text-gray-500 mt-1">
                Royalty not deducted: {formatCurrency(royalty - royaltyDeducted)} (paid by the contractor directly)
              </p>
            )}
            <div className="mt-3 flex items-center gap-2">
              <StatusBadge status={trip.payment_status} type="payment" />
              <StatusBadge status={trip.reaching_status} type="reaching" />
            </div>
          </Card>
          )}
        </div>

        {/* Measurement */}
        <Card title="Measurement" icon={Scale}>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
            <div>
              <p className="text-xs text-gray-500">Gross</p>
              <p className="font-mono font-semibold">{formatWeight(grossKg)}</p>
            </div>
            <div>
              <p className="text-xs text-gray-500">Tare</p>
              <p className="font-mono font-semibold">{formatWeight(tareKg)}</p>
            </div>
            <div>
              <p className="text-xs text-gray-500">Net Weight</p>
              <p className="font-mono font-bold">{formatWeight(netKg)}</p>
            </div>
            <div>
              <p className="text-xs text-gray-500">Net Tons</p>
              <p className="font-mono font-bold text-brand-700">{formatTons(netTons)}</p>
            </div>
          </div>

          {measurementList.length > 0 && (
            <ul className="divide-y divide-gray-50 mt-3">
              {measurementList.map((m) => (
                <li key={m.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
                  <span>
                    {formatWeight(m.gross_weight_kg)} − {formatWeight(m.tare_weight_kg)} = <strong>{formatWeight(m.net_weight_kg)}</strong>
                    {m.weighbridge_name && <span className="text-gray-500"> · {m.weighbridge_name}</span>}
                  </span>
                  <span className="flex items-center gap-2 no-print">
                    <StatusBadge status={m.verification_status ?? "PENDING"} type="reaching" />
                    {isAdmin && m.verification_status === "PENDING" && (
                      <Button size="sm" variant="outline" loading={savingSub} onClick={() => handleVerifyMeasurement(m.id)}>
                        Verify
                      </Button>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          )}

          {isAdmin && trip.trip_status !== "CANCELLED" && (
            <div className="flex flex-wrap items-end gap-3 pt-3 mt-3 border-t border-gray-100 no-print">
              <Input label="Gross (kg)" type="number" className="w-32" value={measurementForm.gross_weight_kg} onChange={(e) => setMeasurementForm((p) => ({ ...p, gross_weight_kg: e.target.value }))} />
              <Input label="Tare (kg)" type="number" className="w-32" value={measurementForm.tare_weight_kg} onChange={(e) => setMeasurementForm((p) => ({ ...p, tare_weight_kg: e.target.value }))} />
              <Input label="Weighbridge" className="w-40" value={measurementForm.weighbridge_name} onChange={(e) => setMeasurementForm((p) => ({ ...p, weighbridge_name: e.target.value }))} />
              <Input label="Receipt #" className="w-32" value={measurementForm.receipt_number} onChange={(e) => setMeasurementForm((p) => ({ ...p, receipt_number: e.target.value }))} />
              <Button
                size="sm"
                loading={savingSub}
                disabled={!measurementForm.gross_weight_kg || !measurementForm.tare_weight_kg}
                onClick={handleRecordMeasurement}
              >
                Record Weighbridge Reading
              </Button>
            </div>
          )}
        </Card>

        {/* Royalty */}
        {role !== "FUEL_PROVIDER" && (
        <Card title="Royalty" icon={Banknote}>
          {royalties.length === 0 ? (
            <p className="text-sm text-gray-500 py-2">No royalty records for this trip.</p>
          ) : (
            <ul className="divide-y divide-gray-50">
              {royalties.map((r) => (
                <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
                  <span>
                    <span className="font-mono font-semibold">{formatCurrency(r.amount)}</span>
                    {" · "}
                    <span className="text-gray-500">Paid by {r.paid_by?.replace("_", " ") ?? "—"}</span>
                    {r.receipt_number && <span className="text-gray-400"> · Receipt {r.receipt_number}</span>}
                    {r.royalty_type && <span className="text-gray-400"> · {r.royalty_type.replace("_", " ").toLowerCase()}</span>}
                    {r.deduct_from_fare === false && <span className="text-gray-400"> · not deducted</span>}
                  </span>
                  <span className="flex items-center gap-2 no-print">
                    {receiptLink(r.document_id)}
                    {(isAdmin || role === "MATERIAL_PROVIDER" || (role === "CONTRACTOR" && r.paid_by === "CONTRACTOR")) &&
                      !r.document_id && receiptUpload("royalty", r.id)}
                    <StatusBadge status={r.status} type="payment" />
                    {isAdmin && r.status === "PENDING" && (
                      <Button size="sm" variant="outline" loading={savingSub} onClick={() => handleMarkRoyaltyPaid(r)}>
                        Mark Paid
                      </Button>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          )}
          {isAdmin && trip.trip_status !== "CANCELLED" && (
            <div className="flex flex-wrap items-end gap-3 pt-3 mt-3 border-t border-gray-100 no-print">
              <Input label="Amount (PKR)" type="number" min={0} className="w-40" value={royaltyForm.amount} onChange={(e) => setRoyaltyForm((p) => ({ ...p, amount: e.target.value }))} hint="Empty = material's rate" />
              <Select label="Paid By" className="w-44" value={royaltyForm.paid_by} onChange={(e) => setRoyaltyForm((p) => ({ ...p, paid_by: e.target.value }))} placeholder={trip.royalty_paid_by ? `As contract (${trip.royalty_paid_by})` : "Select payer"} options={[{ value: "HDMC", label: "Jeevay Rana Brothers" }, { value: "CONTRACTOR", label: "Contractor (directly)" }, { value: "ADDA_MANAGER", label: "Adda Manager (legacy)" }]} />
              <Input label="Receipt #" className="w-32" maxLength={100} value={royaltyForm.receipt_number} onChange={(e) => setRoyaltyForm((p) => ({ ...p, receipt_number: e.target.value }))} />
              {royaltyForm.paid_by !== "CONTRACTOR" && (
                <label className="flex items-center gap-1.5 text-sm text-gray-600 pb-2">
                  <input type="checkbox" checked={royaltyForm.deduct_from_fare} onChange={(e) => setRoyaltyForm((p) => ({ ...p, deduct_from_fare: e.target.checked }))} />
                  Deduct from fare
                </label>
              )}
              <Button size="sm" loading={savingSub} disabled={!royaltyForm.paid_by} onClick={handleRecordRoyalty}>
                Record Royalty
              </Button>
            </div>
          )}
        </Card>
        )}

        {/* Fuel */}
        {role !== "CONTRACTOR" && role !== "MATERIAL_PROVIDER" && (
        <Card title="Fuel" icon={FuelIcon}>
          {fuelRecords.length === 0 ? (
            <p className="text-sm text-gray-500 py-2">No fuel records for this trip.</p>
          ) : (
            <ul className="divide-y divide-gray-50">
              {fuelRecords.map((f) => (
                <li key={f.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
                  <span>
                    <span className="font-mono font-semibold">{formatCurrency(f.fuel_amount)}</span>
                    {f.fuel_liters != null && <span className="text-gray-500"> · {f.fuel_liters} L</span>}
                    <span className="text-gray-400"> · {f.fuel_provider.replace("_", " ")}</span>
                    {f.receipt_number && <span className="text-gray-400"> · #{f.receipt_number}</span>}
                    {!f.deduct_from_fare && <span className="text-gray-400"> · not deducted</span>}
                  </span>
                  <span className="flex items-center gap-2">
                    {f.confirmed || f.confirmed_at ? (
                      <span className="text-xs text-emerald-700 inline-flex items-center gap-1"><CircleCheck className="w-3.5 h-3.5" />Pump confirmed</span>
                    ) : (
                      <span className="text-xs text-amber-600 inline-flex items-center gap-1"><CircleDashed className="w-3.5 h-3.5" />Waiting for pump</span>
                    )}
                    {!(f.confirmed || f.confirmed_at) && (isHdmc || role === "FUEL_PROVIDER") && (
                      <Button size="sm" variant="outline" loading={savingSub} className="no-print"
                        onClick={() => runAction(() => fuelApi.confirm(f.id), "Could not confirm fuel")}>
                        Confirm
                      </Button>
                    )}
                    {receiptLink(f.document_id)}
                    {!f.document_id && (isAdmin || role === "FUEL_PROVIDER") && receiptUpload("fuel", f.id)}
                    {f.payment_status && seesMoney && <StatusBadge status={f.payment_status} type="payment" />}
                  </span>
                </li>
              ))}
            </ul>
          )}
          {isAdmin && trip.trip_status !== "CANCELLED" && (
            <div className="flex flex-wrap items-end gap-3 pt-3 mt-3 border-t border-gray-100 no-print">
              <Input label="Amount (PKR)" type="number" min={1} className="w-32" value={fuelForm.fuel_amount} onChange={(e) => setFuelForm((p) => ({ ...p, fuel_amount: e.target.value }))} />
              <Input label="Liters" type="number" min={0} className="w-28" value={fuelForm.fuel_liters} onChange={(e) => setFuelForm((p) => ({ ...p, fuel_liters: e.target.value }))} />
              <Select label="Provider" className="w-36" value={fuelForm.fuel_provider} onChange={(e) => setFuelForm((p) => ({ ...p, fuel_provider: e.target.value }))} options={[{ value: "ADDA_MANAGER", label: "Adda Manager" }, { value: "FUEL_STATION", label: "Fuel station" }, { value: "OTHER", label: "Other" }]} />
              <Select label="Pump paid by" className="w-36" value={fuelForm.payer} onChange={(e) => setFuelForm((p) => ({ ...p, payer: e.target.value }))} options={[{ value: "HDMC", label: "Jeevay Rana Brothers" }, { value: "DUMPER_OWNER", label: "Dumper owner" }, { value: "ADDA_MANAGER", label: "Adda manager" }]} />
              <label className="flex items-center gap-1.5 text-sm text-gray-600 pb-2">
                <input type="checkbox" checked={fuelForm.deduct_from_fare} onChange={(e) => setFuelForm((p) => ({ ...p, deduct_from_fare: e.target.checked }))} />
                Deduct from fare
              </label>
              <Button size="sm" loading={savingSub} disabled={!fuelForm.fuel_amount} onClick={handleRecordFuel}>
                Add Fuel Record
              </Button>
            </div>
          )}
        </Card>
        )}

        {/* Material loading */}
        {(trip.material_loadings?.length ?? 0) > 0 && (
          <Card title="Material Loading" icon={Factory}>
            <ul className="divide-y divide-gray-50">
              {trip.material_loadings!.map((m) => (
                <li key={m.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
                  <span>
                    {m.quantity != null ? <span className="font-mono font-semibold">{m.quantity} {m.quantity_unit ?? ""}</span> : "—"}
                    {m.supplier_name && <span className="text-gray-500"> · {m.supplier_name}</span>}
                    {m.amount != null && <span className="text-gray-500"> · {formatCurrency(m.amount)}</span>}
                    {m.receipt_number && <span className="text-gray-400"> · #{m.receipt_number}</span>}
                    {m.loading_date && <span className="text-gray-400"> · {formatDate(m.loading_date)}</span>}
                    {m.deduct_from_fare === false && <span className="text-gray-400"> · not deducted</span>}
                  </span>
                  <span className="flex items-center gap-2">
                    {receiptLink(m.document_id)}
                    {m.confirmed ? (
                      <span className="text-xs text-emerald-700 inline-flex items-center gap-1"><CircleCheck className="w-3.5 h-3.5" />Source confirmed</span>
                    ) : (
                      <span className="text-xs text-amber-600 inline-flex items-center gap-1"><CircleDashed className="w-3.5 h-3.5" />Waiting for source</span>
                    )}
                    {!m.confirmed && (isHdmc || role === "MATERIAL_PROVIDER") && (
                      <Button size="sm" variant="outline" loading={savingSub} className="no-print"
                        onClick={() => runAction(() => materialLoadingsApi.confirm(m.id), "Could not confirm loading")}>
                        Confirm
                      </Button>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          </Card>
        )}

        {/* Commission */}
        {seesMoney && (
        <Card title="Commission" icon={Percent}>
          {commissionRecord ? (
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4 text-sm">
              <div>
                <p className="text-xs text-gray-500">Type</p>
                <p className="font-semibold">{commissionRecord.commission_type.replace("_", " ")}</p>
              </div>
              <div>
                <p className="text-xs text-gray-500">Amount</p>
                <p className="font-mono font-semibold">{formatCurrency(commissionRecord.commission_amount)}</p>
              </div>
              <div>
                <p className="text-xs text-gray-500">Net Fare</p>
                <p className="font-mono font-bold text-emerald-700">{formatCurrency(commissionRecord.net_fare)}</p>
              </div>
            </div>
          ) : (
            <p className="text-sm text-gray-500 py-2">No commission recorded for this trip.</p>
          )}
          {isAdmin && trip.trip_status !== "CANCELLED" && (
            <div className="flex flex-wrap items-end gap-3 pt-3 mt-3 border-t border-gray-100 no-print">
              <Select label="Type" className="w-40" value={commissionForm.commission_type} onChange={(e) => setCommissionForm((p) => ({ ...p, commission_type: e.target.value }))} options={[{ value: "FIXED_AMOUNT", label: "Fixed Amount" }, { value: "PERCENTAGE", label: "Percentage" }]} />
              {commissionForm.commission_type === "PERCENTAGE" ? (
                <Input label="Rate (e.g. 0.05 = 5%)" type="number" step="0.01" className="w-40" value={commissionForm.commission_rate} onChange={(e) => setCommissionForm((p) => ({ ...p, commission_rate: e.target.value }))} />
              ) : (
                <Input label="Amount (PKR)" type="number" className="w-36" value={commissionForm.commission_amount} onChange={(e) => setCommissionForm((p) => ({ ...p, commission_amount: e.target.value }))} />
              )}
              <Button size="sm" loading={savingSub} onClick={handleUpsertCommission}>
                {commissionRecord ? "Update Commission" : "Set Commission"}
              </Button>
            </div>
          )}
        </Card>
        )}

        {/* Reaching */}
        <Card title="Reaching" icon={MapPin}>
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <span className="text-xs text-gray-500">Status</span>
                <StatusBadge status={reaching?.status ?? trip.reaching_status} type="reaching" />
              </div>
              {reaching?.reached_at && (
                <p className="text-sm text-gray-700 flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5" />
                  Reached: {formatDate(reaching.reached_at)}
                </p>
              )}
              {reaching?.receiver_name && (
                <p className="text-sm text-gray-700">
                  Received by: {reaching.receiver_name}
                  {reaching.receiver_phone && ` (${reaching.receiver_phone})`}
                </p>
              )}
              {reaching?.notes && (
                <p className="text-sm text-gray-600">{reaching.notes}</p>
              )}
              {reaching?.contractor_confirmed_at && (
                <div className="text-sm space-y-0.5">
                  <p className={reaching.material_ok ? "text-emerald-700" : "text-red-700"}>
                    {reaching.material_ok ? "✓" : "✗"} Material is satisfactory
                  </p>
                  <p className={reaching.weight_ok ? "text-emerald-700" : "text-red-700"}>
                    {reaching.weight_ok ? "✓" : "✗"} Weight is complete
                  </p>
                  {reaching.contractor_remarks && <p className="text-gray-600">“{reaching.contractor_remarks}”</p>}
                  <p className="text-xs text-gray-400">Checked by contractor on {formatDate(reaching.contractor_confirmed_at)}</p>
                </div>
              )}
              {canCheckDelivery && (reaching || ["ON_ROUTE", "REACHED", "MEASUREMENT_VERIFIED", "PAYMENT_PENDING", "PAID"].includes(trip.trip_status)) && (
                <div className="mt-2 p-3 rounded-lg border-2 border-brand-200 bg-brand-50 space-y-2 no-print max-w-md">
                  <p className="text-sm font-semibold text-brand-900">Delivery check (contractor)</p>
                  <label className="flex items-center gap-2 text-base">
                    <input type="checkbox" className="w-5 h-5" checked={delivery.material_ok}
                      onChange={(e) => setDelivery((d) => ({ ...d, material_ok: e.target.checked }))} />
                    Material is satisfactory
                  </label>
                  <label className="flex items-center gap-2 text-base">
                    <input type="checkbox" className="w-5 h-5" checked={delivery.weight_ok}
                      onChange={(e) => setDelivery((d) => ({ ...d, weight_ok: e.target.checked }))} />
                    Weight is complete
                  </label>
                  <textarea value={delivery.remarks} maxLength={1000} rows={2} placeholder="Remarks (required if something is wrong)"
                    onChange={(e) => setDelivery((d) => ({ ...d, remarks: e.target.value }))}
                    className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg bg-white" />
                  <Button size="sm" loading={savingSub} onClick={handleDeliveryCheck} icon={<CheckCircle className="w-4 h-4" />}>
                    Confirm Delivery
                  </Button>
                </div>
              )}
            </div>
            {canRecordReaching && !reaching && (
              <div className="flex flex-col gap-2 min-w-[240px] no-print">
                <Input label="Receiver Name" maxLength={120} value={receiverName} onChange={(e) => setReceiverName(e.target.value)} />
                <Input label="Receiver Phone" type="tel" inputMode="tel" maxLength={15} placeholder="03001234567" value={receiverPhone} onChange={(e) => setReceiverPhone(e.target.value)} />
                <textarea
                  value={reachingNotes}
                  onChange={(e) => setReachingNotes(e.target.value)}
                  placeholder="Reaching notes…"
                  rows={2}
                  className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
                <Button size="sm" loading={updating} onClick={handleRecordReaching}>
                  Reached Site
                </Button>
                <p className="text-xs text-gray-400">Upload delivery proof below under Documents (type &quot;Reaching Receipt&quot;).</p>
              </div>
            )}
          </div>
        </Card>

        {/* Timeline stepper */}
        <div className="bg-white rounded-xl border border-gray-200 p-4">
          <h3 className="text-sm font-semibold text-gray-900 mb-1">Trip Timeline</h3>
          {isHdmc && <p className="text-xs text-gray-500 mb-3 no-print">Tap any step to move the trip there.</p>}
          <div className="flex items-center gap-0 overflow-x-auto pb-2">
            {STATUS_PROGRESSION.map((s, i) => {
              const isCurrent = s === trip.trip_status;
              const isPast = currentIdx > i;
              const isCancelled = trip.trip_status === "CANCELLED";
              return (
                <div key={s} className="flex items-center flex-shrink-0">
                  <button
                    type="button"
                    disabled={!isHdmc || isCurrent || updating}
                    onClick={() => setStatus(s)}
                    title={isHdmc && !isCurrent ? `Set to ${tripStatusLabel(s)}` : undefined}
                    className={`flex flex-col items-center min-w-[72px] rounded-lg py-1 ${isHdmc && !isCurrent ? "hover:bg-brand-50 cursor-pointer" : "cursor-default"}`}
                  >
                    <div className={`w-4 h-4 rounded-full flex-shrink-0 ${
                      isCancelled ? "bg-gray-300" :
                      isCurrent ? "bg-brand-600 ring-2 ring-brand-200" :
                      isPast ? "bg-emerald-500" : "bg-gray-200"
                    }`} />
                    <span className={`text-[10px] mt-1 text-center leading-tight max-w-[72px] ${
                      isCurrent ? "font-bold text-brand-600" :
                      isPast ? "text-emerald-600" : "text-gray-400"
                    }`}>
                      {tripStatusLabel(s)}
                    </span>
                  </button>
                  {i < STATUS_PROGRESSION.length - 1 && (
                    <div className={`w-6 h-0.5 mb-4 ${isPast && !isCancelled ? "bg-emerald-400" : "bg-gray-200"}`} />
                  )}
                </div>
              );
            })}
            {trip.trip_status === "CANCELLED" && (
              <div className="flex items-center ml-2">
                <StatusBadge status="CANCELLED" type="trip" />
              </div>
            )}
          </div>
        </div>

        {/* Documents */}
        <Card title="Documents" icon={FileText}>
          {documents.length === 0 ? (
            <p className="text-sm text-gray-500 py-2">No documents uploaded yet.</p>
          ) : (
            <ul className="divide-y divide-gray-50 mb-4">
              {documents.map((doc: TripDocument & { original_filename?: string }) => (
                <li key={doc.id} className="flex items-center justify-between py-2 text-sm">
                  <span>
                    <span className="font-medium">{doc.document_type.replace(/_/g, " ")}</span>
                    {" — "}
                    <span className="text-gray-600">{doc.file_name ?? doc.original_filename ?? "Document"}</span>
                  </span>
                  {doc.download_url && (
                    <button type="button" onClick={() => openReceipt(doc)} className="text-brand-600 hover:underline text-xs font-medium">
                      View
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
          {docTypes.length > 0 && trip.trip_status !== "CANCELLED" && (
            <div className="flex flex-wrap items-end gap-3 pt-2 border-t border-gray-100 no-print">
              <div>
                <label className="block text-xs font-medium text-gray-500 mb-1">Document type</label>
                <select
                  value={uploadType || docTypes[0]?.value}
                  onChange={(e) => setUploadType(e.target.value as DocumentType)}
                  className="px-3 py-2 text-sm border border-gray-200 rounded-lg bg-white"
                >
                  {docTypes.map((t) => (
                    <option key={t.value} value={t.value}>{t.label}</option>
                  ))}
                </select>
              </div>
              <label className="cursor-pointer">
                <input type="file" accept="image/*,application/pdf" className="hidden" onChange={handleDocumentUpload} disabled={uploading} />
                <span className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-brand-700 bg-brand-50 border border-brand-200 rounded-lg hover:bg-brand-100">
                  <Upload className="w-4 h-4" />
                  {uploading ? "Uploading…" : "Upload Document"}
                </span>
              </label>
            </div>
          )}
        </Card>

        {/* Payments */}
        {trip.payments !== undefined && (
        <Card title="Payments" icon={Banknote}>
          {payments.length === 0 ? (
            <p className="text-sm text-gray-500 py-2">No payment records for this trip.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm hdmc-table print-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th className="text-right">Net Amount</th>
                    <th className="text-right">Paid</th>
                    <th className="text-right">Remaining</th>
                    <th className="text-right">Balance</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {paymentsWithBalance.map((p) => (
                    <tr key={p.id}>
                      <td>{formatDate(p.payment_date)}</td>
                      <td className="text-right font-mono">{formatCurrency(p.net_amount)}</td>
                      <td className="text-right font-mono text-emerald-700">{formatCurrency(p.paid)}</td>
                      <td className="text-right font-mono">{formatCurrency(p.remaining_amount)}</td>
                      <td className="text-right font-mono font-semibold">{formatCurrency(p.balance)}</td>
                      <td><StatusBadge status={p.status} type="payment" /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
        )}

        {/* Audit trail */}
        {trip.audit_trail !== undefined && (
        <div className="bg-white rounded-xl border border-gray-200 overflow-hidden no-print">
          <button
            type="button"
            onClick={() => setAuditOpen((o) => !o)}
            className="w-full flex items-center justify-between px-4 py-2.5 border-b border-gray-100 bg-gray-50 hover:bg-gray-100 transition-colors"
          >
            <div className="flex items-center gap-2">
              <History className="w-4 h-4 text-brand-600" />
              <h3 className="text-sm font-semibold text-gray-900">Audit Trail</h3>
              <span className="text-xs text-gray-500">({auditLogs.length} entries)</span>
            </div>
            {auditOpen ? <ChevronUp className="w-4 h-4 text-gray-500" /> : <ChevronDown className="w-4 h-4 text-gray-500" />}
          </button>
          {auditOpen && (
            <div className="px-5 py-3">
              {auditLogs.length === 0 ? (
                <p className="text-sm text-gray-500 py-2">No audit entries for this trip.</p>
              ) : (
                <ul className="divide-y divide-gray-50">
                  {auditLogs.map((log) => (
                    <li key={log.id} className="py-3 text-sm">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium text-gray-900">{log.action}</span>
                        <span className="text-xs text-gray-400">{formatDate(log.created_at)}</span>
                      </div>
                      <p className="text-xs text-gray-500 mt-0.5">
                        {log.user_name ?? "System"}
                        {log.old_value != null && log.new_value != null && (
                          <> · {JSON.stringify(log.old_value)} → {JSON.stringify(log.new_value)}</>
                        )}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
        )}

        {trip.notes && (
          <div className="bg-white rounded-xl border border-gray-200 p-4">
            <h3 className="text-sm font-semibold text-gray-900 mb-2">Notes</h3>
            <p className="text-sm text-gray-600">{trip.notes}</p>
          </div>
        )}
      </div>
    </div>
  );
}
