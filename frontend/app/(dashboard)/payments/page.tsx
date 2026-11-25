"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Plus, Wallet } from "lucide-react";
import { toast } from "sonner";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import Input, { Select, CurrencyInput } from "@/components/ui/Input";
import Modal from "@/components/shared/Modal";
import DataTable from "@/components/ui/DataTable";
import StatusBadge from "@/components/trips/TripStatusBadge";
import {
  paymentsApi,
  tripsApi,
  contractorsApi,
  dumperOwnersApi,
} from "@/lib/api";
import type { Payment, Trip, Contractor, DumperOwner } from "@/types";
import { formatCurrency, formatDate } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";
import { useLiveRefresh } from "@/hooks/useLiveRefresh";

const PARTY_COLORS: Record<string, string> = {
  DUMPER_OWNER: "bg-blue-100 text-blue-700",
  CONTRACTOR: "bg-purple-100 text-purple-700",
  OTHER: "bg-gray-100 text-gray-600",
};

const BLANK_FORM = {
  trip_id: "",
  party_type: "DUMPER_OWNER",
  party_id: "",
  party_name: "",
  gross_amount: "",
  deductions: "0",
  paid_amount: "",
  payment_method: "CASH",
  payment_date: new Date().toISOString().split("T")[0],
  reference_number: "",
  notes: "",
};

function computeRunningBalances(payments: Payment[]): Map<string, number> {
  const sorted = [...payments].sort((a, b) => {
    const da = a.payment_date ?? "";
    const db = b.payment_date ?? "";
    if (da !== db) return da.localeCompare(db);
    return a.id.localeCompare(b.id);
  });
  const map = new Map<string, number>();
  let balance = 0;
  for (const p of sorted) {
    const remaining =
      p.remaining_amount ??
      (p.net_amount ?? 0) - (p.paid_amount ?? p.amount ?? 0);
    balance += remaining;
    map.set(p.id, balance);
  }
  return map;
}

export default function PaymentsPage() {
  const { user } = useAuth();
  const isAdmin =
    user?.role === "SUPER_ADMIN" || user?.role === "ADDA_MANAGER";

  const [payments, setPayments] = useState<Payment[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [partyType, setPartyType] = useState("");
  const [partyId, setPartyId] = useState("");
  const [trips, setTrips] = useState<Trip[]>([]);
  const [contractors, setContractors] = useState<Contractor[]>([]);
  const [dumperOwners, setDumperOwners] = useState<DumperOwner[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Payment | null>(null);
  const [form, setForm] = useState(BLANK_FORM);
  const [saving, setSaving] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  function validateField(field: string, value: string): string | undefined {
    if (field === "trip_id" && !value) return "Select a trip";
    if (field === "gross_amount" && (!value || parseFloat(value) <= 0)) return "Enter an amount greater than 0";
    if (field === "paid_amount" && (!value || parseFloat(value) < 0)) return "Enter a valid amount";
    return undefined;
  }

  function handleBlur(field: string, value: string) {
    const error = validateField(field, value);
    setFieldErrors((prev) => ({ ...prev, [field]: error ?? "" }));
  }

  const pageSize = 20;

  const loadPayments = useCallback((quiet = false) => {
    if (!quiet) setLoading(true);
    paymentsApi
      .list({
        page,
        page_size: pageSize,
        party_type: partyType || undefined,
        party_id: partyId || undefined,
      })
      .then((r) => {
        setPayments(r.items ?? []);
        setTotal(r.total ?? 0);
      })
      .catch(() => { if (!quiet) toast.error("Failed to load payments"); })
      .finally(() => { if (!quiet) setLoading(false); });
  }, [page, partyType, partyId]);
  useLiveRefresh(() => loadPayments(true));

  useEffect(() => {
    loadPayments();
  }, [loadPayments]);

  useEffect(() => {
    setPage(1);
  }, [partyType, partyId]);

  useEffect(() => {
    Promise.all([
      tripsApi.list({ page: 1, page_size: 100 }),
      contractorsApi.list({ page: 1, page_size: 100 }),
      dumperOwnersApi.list({ page: 1, page_size: 100 }),
    ]).then(([t, c, o]) => {
      setTrips(t.items ?? []);
      setContractors(c.items ?? []);
      setDumperOwners(o.items ?? []);
    }).catch(() => {});
  }, []);

  const runningBalances = useMemo(
    () => computeRunningBalances(payments),
    [payments]
  );

  const netAmount =
    (parseFloat(form.gross_amount) || 0) - (parseFloat(form.deductions) || 0);
  const remainingAmount =
    netAmount - (parseFloat(form.paid_amount) || 0);

  function openCreate() {
    setEditing(null);
    setForm(BLANK_FORM);
    setFieldErrors({});
    setModalOpen(true);
  }

  function openEdit(payment: Payment) {
    setEditing(payment);
    setFieldErrors({});
    setForm({
      trip_id: payment.trip_id,
      party_type: payment.party_type,
      party_id: payment.party_id ?? "",
      party_name: payment.party_name ?? "",
      gross_amount: String(payment.gross_amount ?? payment.amount ?? 0),
      deductions: String(payment.deductions ?? 0),
      paid_amount: String(payment.paid_amount ?? payment.amount ?? 0),
      payment_method: payment.payment_method ?? "CASH",
      payment_date:
        payment.payment_date?.split("T")[0] ??
        new Date().toISOString().split("T")[0],
      reference_number: payment.reference_number ?? payment.reference ?? "",
      notes: payment.notes ?? "",
    });
    setModalOpen(true);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const errors: Record<string, string> = {};
    if (!editing) {
      const tripError = validateField("trip_id", form.trip_id);
      if (tripError) errors.trip_id = tripError;
    }
    const grossError = validateField("gross_amount", form.gross_amount);
    if (grossError) errors.gross_amount = grossError;
    const paidError = validateField("paid_amount", form.paid_amount);
    if (paidError) errors.paid_amount = paidError;
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      toast.error("Please fix the highlighted fields");
      return;
    }
    setSaving(true);
    try {
      const payload = {
        trip_id: form.trip_id,
        party_type: form.party_type,
        party_id: form.party_id || undefined,
        party_name: form.party_name || undefined,
        gross_amount: parseFloat(form.gross_amount) || 0,
        deductions: parseFloat(form.deductions) || 0,
        net_amount: netAmount,
        paid_amount: parseFloat(form.paid_amount) || 0,
        remaining_amount: remainingAmount,
        payment_date: form.payment_date,
        payment_method: form.payment_method,
        reference_number: form.reference_number || undefined,
        notes: form.notes || undefined,
      };

      if (editing) {
        await paymentsApi.update(editing.id, {
          paid_amount: payload.paid_amount,
          payment_date: payload.payment_date,
          payment_method: payload.payment_method,
          reference_number: payload.reference_number,
          notes: payload.notes,
        });
        toast.success("Payment updated");
      } else {
        await paymentsApi.create(form.trip_id, payload);
        toast.success("Payment recorded");
      }
      setModalOpen(false);
      loadPayments();
    } catch {
      toast.error("Save failed");
    } finally {
      setSaving(false);
    }
  }

  const partyOptions =
    form.party_type === "CONTRACTOR"
      ? contractors.map((c) => ({ value: c.id, label: c.name }))
      : form.party_type === "DUMPER_OWNER"
        ? dumperOwners.map((o) => ({ value: o.id, label: o.name }))
        : [];

  return (
    <div className="flex-1">
      <Header
        title="Payments"
        subtitle={`${total} payment records`}
        actions={
          isAdmin && (
            <Button icon={<Plus className="w-4 h-4" />} size="sm" onClick={openCreate}>
              Record Payment
            </Button>
          )
        }
      />

      <div className="p-6 space-y-4">
        <div className="bg-white rounded-xl border border-gray-200 p-4 flex flex-wrap gap-3 items-end">
          <div className="flex items-center gap-3 min-w-[200px]">
            <Wallet className="w-5 h-5 text-brand-600 shrink-0" />
            <div>
              <p className="text-xs text-gray-500">Statement filters</p>
              <p className="text-sm font-medium text-gray-700">
                Filter by party to view running balance
              </p>
            </div>
          </div>
          <select
            value={partyType}
            onChange={(e) => {
              setPartyType(e.target.value);
              setPartyId("");
            }}
            className="px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white"
          >
            <option value="">All Party Types</option>
            <option value="DUMPER_OWNER">Dumper Owner</option>
            <option value="CONTRACTOR">Contractor</option>
            <option value="OTHER">Other</option>
          </select>
          {partyType && partyType !== "OTHER" && (
            <select
              value={partyId}
              onChange={(e) => setPartyId(e.target.value)}
              className="px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white min-w-[180px]"
            >
              <option value="">All {partyType === "CONTRACTOR" ? "Contractors" : "Owners"}</option>
              {(partyType === "CONTRACTOR" ? contractors : dumperOwners).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          )}
        </div>

        <DataTable
          columns={[
            {
              key: "trip",
              header: "Trip",
              render: (p) => (
                <Link
                  href={`/trips/${p.trip_id}`}
                  onClick={(e) => e.stopPropagation()}
                  className="font-mono text-xs font-semibold text-brand-700 hover:underline"
                >
                  {p.trip_number ?? p.trip_id.slice(0, 8)}
                </Link>
              ),
            },
            {
              key: "party",
              header: "Party",
              render: (p) => (
                <div>
                  <span
                    className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${PARTY_COLORS[p.party_type] ?? "bg-gray-100 text-gray-600"}`}
                  >
                    {p.party_type.replace("_", " ")}
                  </span>
                  {p.party_name && (
                    <p className="text-xs text-gray-500 mt-0.5">{p.party_name}</p>
                  )}
                </div>
              ),
            },
            {
              key: "net_amount",
              header: "Net",
              className: "text-right",
              hideOnMobile: true,
              render: (p) => formatCurrency(p.net_amount ?? p.amount ?? 0),
            },
            {
              key: "paid_amount",
              header: "Paid",
              className: "text-right",
              render: (p) => (
                <span className="font-semibold text-green-700">
                  {formatCurrency(p.paid_amount ?? p.amount ?? 0)}
                </span>
              ),
            },
            {
              key: "remaining",
              header: "Remaining",
              className: "text-right",
              hideOnMobile: true,
              render: (p) => {
                const rem =
                  p.remaining_amount ??
                  (p.net_amount ?? 0) - (p.paid_amount ?? p.amount ?? 0);
                return (
                  <span className={rem > 0 ? "text-amber-700 font-medium" : "text-gray-500"}>
                    {formatCurrency(rem)}
                  </span>
                );
              },
            },
            {
              key: "running_balance",
              header: "Running Balance",
              className: "text-right font-semibold",
              render: (p) => (
                <span className="text-brand-800">
                  {formatCurrency(runningBalances.get(p.id) ?? 0)}
                </span>
              ),
            },
            {
              key: "payment_date",
              header: "Date",
              render: (p) => formatDate(p.payment_date),
            },
            {
              key: "status",
              header: "Status",
              hideOnMobile: true,
              render: (p) => <StatusBadge status={p.status} type="payment" />,
            },
            ...(isAdmin
              ? [{
                  key: "actions",
                  header: "",
                  render: (p: Payment) => (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        openEdit(p);
                      }}
                      className="text-xs text-brand-600 hover:underline font-medium"
                    >
                      Edit
                    </button>
                  ),
                }]
              : []),
          ]}
          data={payments}
          total={total}
          page={page}
          pageSize={pageSize}
          onPageChange={setPage}
          loading={loading}
          rowKey={(p) => p.id}
          emptyMessage="No payment records found"
        />
      </div>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? "Edit Payment" : "Record Payment"}
        size="lg"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {!editing && (
            <Select
              label="Trip *"
              value={form.trip_id}
              onChange={(e) => setForm((f) => ({ ...f, trip_id: e.target.value }))}
              onBlur={(e) => handleBlur("trip_id", e.target.value)}
              error={fieldErrors.trip_id}
              options={[
                { value: "", label: "Select trip…" },
                ...trips.map((t) => ({
                  value: t.id,
                  label: `${t.trip_number} — ${t.contractor_name ?? t.vehicle_number ?? ""}`,
                })),
              ]}
              required
            />
          )}
          {!editing && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Select
                label="Party Type *"
                value={form.party_type}
                onChange={(e) =>
                  setForm((f) => ({
                    ...f,
                    party_type: e.target.value,
                    party_id: "",
                  }))
                }
                options={[
                  { value: "DUMPER_OWNER", label: "Dumper Owner" },
                  { value: "CONTRACTOR", label: "Contractor" },
                  { value: "OTHER", label: "Other" },
                ]}
              />
              {partyOptions.length > 0 && (
                <Select
                  label="Party"
                  value={form.party_id}
                  onChange={(e) => setForm((f) => ({ ...f, party_id: e.target.value }))}
                  options={[{ value: "", label: "Select…" }, ...partyOptions]}
                />
              )}
            </div>
          )}
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
            <CurrencyInput
              label="Gross Amount"
              required
              value={form.gross_amount}
              onChange={(v) => setForm((f) => ({ ...f, gross_amount: v }))}
              onBlur={() => handleBlur("gross_amount", form.gross_amount)}
              error={fieldErrors.gross_amount}
              disabled={!!editing}
            />
            <CurrencyInput
              label="Deductions"
              value={form.deductions}
              onChange={(v) => setForm((f) => ({ ...f, deductions: v }))}
              disabled={!!editing}
            />
            <CurrencyInput
              label="Paid Amount"
              required
              value={form.paid_amount}
              onChange={(v) => setForm((f) => ({ ...f, paid_amount: v }))}
              onBlur={() => handleBlur("paid_amount", form.paid_amount)}
              error={fieldErrors.paid_amount}
            />
          </div>
          <div className="grid grid-cols-2 gap-4 text-sm bg-gray-50 rounded-lg p-3">
            <div>
              <span className="text-gray-500">Net Amount</span>
              <p className="font-semibold">{formatCurrency(netAmount)}</p>
            </div>
            <div>
              <span className="text-gray-500">Remaining</span>
              <p className="font-semibold text-amber-700">{formatCurrency(remainingAmount)}</p>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <Select
              label="Payment Method"
              value={form.payment_method}
              onChange={(e) => setForm((f) => ({ ...f, payment_method: e.target.value }))}
              options={[
                { value: "CASH", label: "Cash" },
                { value: "BANK_TRANSFER", label: "Bank Transfer" },
                { value: "CHEQUE", label: "Cheque" },
                { value: "OTHER", label: "Other" },
              ]}
            />
            <Input
              label="Payment Date *"
              type="date"
              value={form.payment_date}
              onChange={(e) => setForm((f) => ({ ...f, payment_date: e.target.value }))}
              required
            />
          </div>
          <Input
            label="Reference / Voucher #"
            value={form.reference_number}
            onChange={(e) => setForm((f) => ({ ...f, reference_number: e.target.value }))}
          />
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Notes</label>
            <textarea
              value={form.notes}
              onChange={(e) => setForm((f) => ({ ...f, notes: e.target.value }))}
              rows={2}
              className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="outline" type="button" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              {editing ? "Update" : "Save Payment"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
