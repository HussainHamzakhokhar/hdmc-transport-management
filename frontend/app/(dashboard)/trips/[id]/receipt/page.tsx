"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Printer } from "lucide-react";
import BrandLogo from "@/components/brand/BrandLogo";
import Button from "@/components/ui/Button";
import { tripsApi } from "@/lib/api";
import type { TripAggregate } from "@/types";
import { formatCurrency, formatDate, tripStatusLabel } from "@/lib/utils";

type Line = { label: string; detail?: string; amount: number; minus?: boolean };

/** Dumper settlement receipt: the fare, every deduction Jeevay Rana Brothers recovers
 * (commission, fuel, royalty, material) and the net amount payable to the
 * adda manager / dumper owner. Printable / save as PDF. */
export default function TripReceiptPage() {
  const { id } = useParams<{ id: string }>();
  const [trip, setTrip] = useState<TripAggregate | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (id) tripsApi.get(id).then(setTrip).catch((e) => setError(e instanceof Error ? e.message : "Not found"));
  }, [id]);

  if (error) return <p className="p-6 text-sm text-red-600">{error}</p>;
  if (!trip) {
    return (
      <div className="flex-1 flex items-center justify-center p-10">
        <div className="w-8 h-8 border-4 border-brand-600 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  const fuel = (trip.fuel_records ?? []).filter((f) => f.deduct_from_fare);
  const royalties = (trip.royalties ?? []).filter((r) => r.deduct_from_fare !== false && r.paid_by !== "CONTRACTOR" && r.status !== "NOT_APPLICABLE");
  const loads = (trip.material_loadings ?? []).filter((m) => m.deduct_from_fare !== false && m.amount != null);
  const lines: Line[] = [
    {
      label: "Transport fare",
      detail: trip.fare_rate_unit === "PER_TON" && trip.fare_rate ? `${formatCurrency(trip.fare_rate)} per ton × ${trip.net_tons ?? "—"} t` : undefined,
      amount: trip.gross_fare ?? 0,
    },
  ];
  if ((trip.commission_amount ?? 0) > 0) lines.push({ label: "Jeevay Rana Brothers commission", amount: trip.commission_amount ?? 0, minus: true });
  fuel.forEach((f) => lines.push({
    label: "Fuel",
    detail: [f.fuel_liters ? `${f.fuel_liters} L` : null, f.receipt_number ? `receipt ${f.receipt_number}` : null,
      f.confirmed ? "pump confirmed" : "not yet confirmed by pump"].filter(Boolean).join(" · "),
    amount: f.fuel_amount, minus: true,
  }));
  royalties.forEach((r) => lines.push({
    label: "Royalty",
    detail: r.receipt_number ? `receipt ${r.receipt_number}` : undefined,
    amount: r.amount, minus: true,
  }));
  loads.forEach((m) => lines.push({
    label: "Material",
    detail: [m.quantity != null ? `${m.quantity} ${m.quantity_unit ?? ""}`.trim() : null, m.supplier_name,
      m.receipt_number ? `receipt ${m.receipt_number}` : null, m.confirmed ? "source confirmed" : "not yet confirmed by source"]
      .filter(Boolean).join(" · "),
    amount: m.amount ?? 0, minus: true,
  }));

  const transporterPayments = (trip.payments ?? []).filter((p) => p.party_type === "DUMPER_OWNER" || p.party_type === "ADDA_MANAGER");
  const paid = transporterPayments.reduce((s, p) => s + (p.paid_amount ?? 0), 0);
  const net = trip.net_dumper_payment ?? 0;
  const payee = trip.dumper_owner_name ?? trip.adda_name ?? "—";
  const delivery = trip.checks?.find((c) => c.key === "delivery");

  return (
    <div className="flex-1 bg-gray-50 min-h-screen">
      <div className="max-w-3xl mx-auto p-4 sm:p-6">
        <div className="flex items-center justify-between gap-2 mb-4 no-print">
          <Link href={`/trips/${trip.id}`} className="inline-flex items-center gap-1 text-sm text-brand-700 hover:underline">
            <ArrowLeft className="w-4 h-4" /> Back to trip
          </Link>
          <Button size="sm" icon={<Printer className="w-4 h-4" />} onClick={() => window.print()}>Print / Save PDF</Button>
        </div>

        <div className="bg-white rounded-xl border border-gray-200 p-5 sm:p-8 print-document">
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-gray-200 pb-4">
            <div className="flex items-center gap-3">
              <BrandLogo size="lg" />
              <div>
                <p className="text-base font-bold text-brand-950">Jeevay Rana Brothers Stone Suppliers</p>
                <p className="text-sm text-gray-500">Dumper Settlement Receipt</p>
              </div>
            </div>
            <div className="text-right text-sm">
              <p className="font-mono font-bold text-lg">{trip.trip_number}</p>
              <p className="text-gray-500">Trip date {formatDate(trip.trip_date)}</p>
              <p className="text-gray-500">Printed {formatDate(new Date().toISOString())}</p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-1 text-sm py-4 border-b border-gray-100">
            <p><span className="text-gray-500">Pay to: </span><span className="font-semibold">{payee}</span></p>
            <p><span className="text-gray-500">Vehicle: </span><span className="font-mono font-semibold">{trip.vehicle_number ?? "—"}</span></p>
            <p><span className="text-gray-500">Driver: </span>{trip.driver_name ?? "—"}</p>
            <p><span className="text-gray-500">Material: </span>{trip.material_name ?? "—"}</p>
            <p><span className="text-gray-500">Route: </span>{trip.loading_point ?? "—"} → {trip.destination ?? "—"}</p>
            <p><span className="text-gray-500">Dispatch code: </span><span className="font-mono">{trip.dispatch_code ?? "—"}</span></p>
            <p><span className="text-gray-500">Trip status: </span>{tripStatusLabel(trip.trip_status)}</p>
            <p><span className="text-gray-500">Delivery: </span>{delivery?.state === "ok" ? "Confirmed by contractor" : "Not confirmed yet"}</p>
          </div>

          <table className="w-full text-sm mt-4">
            <thead>
              <tr className="text-left text-xs text-gray-500 border-b border-gray-200">
                <th className="py-2">Item</th>
                <th className="py-2 text-right">Amount (PKR)</th>
              </tr>
            </thead>
            <tbody>
              {lines.map((l, i) => (
                <tr key={i} className="border-b border-gray-50 align-top">
                  <td className="py-2">
                    <p className={l.minus ? "text-red-700" : "font-semibold"}>{l.minus ? "Less: " : ""}{l.label}</p>
                    {l.detail && <p className="text-xs text-gray-500">{l.detail}</p>}
                  </td>
                  <td className={`py-2 text-right font-mono ${l.minus ? "text-red-700" : "font-semibold"}`}>
                    {l.minus ? "− " : ""}{formatCurrency(l.amount)}
                  </td>
                </tr>
              ))}
              <tr className="border-t-2 border-gray-300">
                <td className="py-3 font-black text-base">Net payable to {payee}</td>
                <td className="py-3 text-right font-mono font-black text-base text-emerald-700">{formatCurrency(net)}</td>
              </tr>
              <tr>
                <td className="py-1 text-gray-600">Paid so far</td>
                <td className="py-1 text-right font-mono">{formatCurrency(paid)}</td>
              </tr>
              <tr>
                <td className="py-1 font-semibold">Balance</td>
                <td className="py-1 text-right font-mono font-semibold">{formatCurrency(Math.max(net - paid, 0))}</td>
              </tr>
            </tbody>
          </table>

          {transporterPayments.length > 0 && (
            <div className="mt-4 text-xs text-gray-600">
              <p className="font-semibold text-gray-800 mb-1">Payments</p>
              {transporterPayments.map((p) => (
                <p key={p.id}>{formatDate(p.payment_date)} · {formatCurrency(p.paid_amount ?? 0)}{p.reference_number ? ` · ref ${p.reference_number}` : ""}</p>
              ))}
            </div>
          )}

          <div className="grid grid-cols-2 gap-8 mt-12 text-xs text-gray-500">
            <div className="border-t border-gray-300 pt-1">For Jeevay Rana Brothers (signature)</div>
            <div className="border-t border-gray-300 pt-1">Received by {payee} (signature)</div>
          </div>
        </div>
      </div>
    </div>
  );
}
