"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { toast } from "sonner";
import {
  Megaphone, MapPin, Truck, CalendarClock, CheckCircle, XCircle, Users, ClipboardList, Hash, Timer,
} from "lucide-react";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import Modal from "@/components/shared/Modal";
import EmptyState from "@/components/shared/EmptyState";
import Pill from "@/components/shared/Pill";
import { dumpersApi, driversApi, offersApi } from "@/lib/api";
import type { Driver, Dumper, OfferRecipient, OfferTrip, TransportOffer } from "@/types";
import { formatCurrency, formatDate, humanize } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";
import { useQueryParam } from "@/hooks/useQueryParam";
import { useLiveRefresh } from "@/hooks/useLiveRefresh";

const ALL = { page: 1, page_size: 100 };

function rateText(o: TransportOffer) {
  return `${formatCurrency(o.rate)} ${o.rate_unit === "PER_TON" ? "per ton" : "per dumper"}`;
}

function commissionText(o: TransportOffer) {
  if (!o.commission_type) return "None";
  return o.commission_type === "PERCENTAGE"
    ? `${((o.commission_rate ?? 0) * 100).toFixed(1).replace(/\.0$/, "")}% of fare`
    : `${formatCurrency(o.commission_amount ?? 0)} per trip`;
}

function OfferFacts({ o }: { o: TransportOffer }) {
  const facts: [React.ElementType, string, React.ReactNode][] = [
    [MapPin, "Route", `${o.loading_point || "—"} → ${o.destination || "—"}`],
    [Truck, "Dumpers", `${o.required_dumpers} needed · ${o.remaining_dumpers} still open`],
    [ClipboardList, "Material", o.material_name ? `${o.material_name}${o.quantity ? ` · ${o.quantity} ${o.quantity_unit ?? ""}` : ""}` : "—"],
    [CalendarClock, "Loading date", formatDate(o.expected_loading_date)],
    [Hash, "Rate", <span key="r" className="font-semibold text-gray-900">{rateText(o)}</span>],
    [Hash, "Jeevay Rana Brothers commission", commissionText(o)],
  ];
  if (o.supplier_name) facts.push([MapPin, "Load at", o.supplier_name]);
  if (o.fuel_station_name) facts.push([MapPin, "Fuel at", `${o.fuel_station_name}${o.fuel_limit_liters ? ` · up to ${o.fuel_limit_liters} L/trip` : ""}`]);
  if (o.expires_at) facts.push([Timer, "Offer expires", new Date(o.expires_at).toLocaleString("en-PK")]);
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-x-4 gap-y-2 text-sm">
      {facts.map(([Icon, label, value]) => (
        <div key={label} className="flex items-start gap-2">
          <Icon className="w-4 h-4 text-gray-400 mt-0.5 shrink-0" />
          <div>
            <p className="text-xs text-gray-500">{label}</p>
            <p className="text-gray-800">{value}</p>
          </div>
        </div>
      ))}
      {o.terms && (
        <div className="sm:col-span-2 lg:col-span-3 text-xs text-gray-600 bg-gray-50 rounded-lg p-2">
          <span className="font-medium">Terms:</span> {o.terms}
        </div>
      )}
    </div>
  );
}

function TripList({ trips }: { trips: OfferTrip[] }) {
  if (trips.length === 0) return null;
  return (
    <div className="mt-3">
      <p className="text-xs font-semibold text-gray-500 mb-1">Trips & dispatch codes</p>
      <ul className="divide-y divide-gray-100 border border-gray-100 rounded-lg">
        {trips.map((t) => (
          <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
            <Link href={`/trips/${t.id}`} className="font-semibold text-brand-700 hover:underline">{t.trip_number}</Link>
            <span className="font-mono font-bold text-orange-700 tracking-wide">{t.dispatch_code}</span>
            <span className="text-gray-600">{t.vehicle_number}{t.driver_name ? ` · ${t.driver_name}` : ""}</span>
            <Pill status={t.trip_status} />
          </li>
        ))}
      </ul>
    </div>
  );
}

// ── Admin card ───────────────────────────────────────────────────────────────

function AdminOfferCard({ o, onChange }: { o: TransportOffer; onChange: () => void }) {
  const [counts, setCounts] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [trips, setTrips] = useState<OfferTrip[]>([]);
  const [showTrips, setShowTrips] = useState(false);

  async function run(fn: () => Promise<unknown>, ok: string) {
    setBusy(true);
    try {
      await fn();
      toast.success(ok);
      onChange();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Action failed");
    } finally {
      setBusy(false);
    }
  }

  function defaultCount(r: OfferRecipient) {
    if (r.status === "CONFIRMED") return String(r.dumpers_confirmed);
    return String(Math.min(r.dumpers_offered ?? o.remaining_dumpers, o.remaining_dumpers) || "");
  }

  const live = o.status === "OPEN" || o.status === "PARTIALLY_ALLOCATED";

  return (
    <div className="bg-white rounded-xl border border-gray-200 p-4 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono font-bold text-brand-700">{o.offer_number}</span>
            <Pill status={o.status} />
            {o.is_expired && live && <Pill status="CANCELLED" label="Expired" />}
          </div>
          <p className="text-sm text-gray-600 mt-1">
            Contract <span className="font-mono">{o.contract_number}</span> · {o.contractor_name} · {o.project_name}
            {o.contract_fare_per_trip != null && <> · quoted {formatCurrency(o.contract_fare_per_trip)}/dumper</>}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={async () => {
            if (!showTrips) setTrips(await offersApi.trips(o.id).catch(() => []));
            setShowTrips((s) => !s);
          }}>{showTrips ? "Hide" : "Trips"} ({o.assigned_trips})</Button>
          {live && <Button size="sm" variant="outline" loading={busy} onClick={() => confirm(`Close ${o.offer_number}? Pending recipients will be marked not selected.`) && run(() => offersApi.close(o.id), "Offer closed")}>Close</Button>}
          {live && o.assigned_trips === 0 && <Button size="sm" variant="danger" loading={busy} onClick={() => confirm(`Cancel ${o.offer_number}?`) && run(() => offersApi.cancel(o.id), "Offer cancelled")}>Cancel</Button>}
        </div>
      </div>

      <OfferFacts o={o} />

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs text-gray-500 border-b">
              <th className="py-2 pr-3">Recipient</th>
              <th className="py-2 pr-3">Response</th>
              <th className="py-2 pr-3 text-right">Can supply</th>
              <th className="py-2 pr-3 text-right">Confirmed</th>
              <th className="py-2 pr-3 text-right">Trips</th>
              <th className="py-2">Allocation</th>
            </tr>
          </thead>
          <tbody>
            {(o.recipients ?? []).map((r) => (
              <tr key={r.id} className="border-b border-gray-50 align-top">
                <td className="py-2 pr-3">
                  <p className="font-medium text-gray-900">{r.name}</p>
                  <p className="text-xs text-gray-500">{r.recipient_type === "ADDA" ? "Adda" : "Dumper owner"}</p>
                  {r.response_note && <p className="text-xs text-gray-500 italic mt-0.5">“{r.response_note}”</p>}
                </td>
                <td className="py-2 pr-3">
                  <Pill status={r.status} />
                  {r.responded_at && <p className="text-[11px] text-gray-400 mt-0.5">{new Date(r.responded_at).toLocaleString("en-PK")}{r.responded_by_name ? ` · ${r.responded_by_name}` : ""}</p>}
                </td>
                <td className="py-2 pr-3 text-right">{r.dumpers_offered ?? "—"}</td>
                <td className="py-2 pr-3 text-right font-semibold">{r.dumpers_confirmed}</td>
                <td className="py-2 pr-3 text-right">{r.assigned_trips}</td>
                <td className="py-2">
                  {(r.status === "ACCEPTED" || r.status === "CONFIRMED") && o.status !== "CLOSED" && o.status !== "CANCELLED" ? (
                    <div className="flex flex-wrap items-center gap-2">
                      <input type="number" min={1} className="w-20 px-2 py-1 text-sm border border-gray-300 rounded-lg"
                        value={counts[r.id] ?? defaultCount(r)} onChange={(e) => setCounts((c) => ({ ...c, [r.id]: e.target.value }))} />
                      <Button size="sm" loading={busy} onClick={() => run(() => offersApi.confirm(o.id, r.id, parseInt(counts[r.id] ?? defaultCount(r), 10)), `Allocated to ${r.name}`)}>
                        {r.status === "CONFIRMED" ? "Update" : "Confirm"}
                      </Button>
                      {r.assigned_trips === 0 && (
                        <Button size="sm" variant="ghost" loading={busy} onClick={() => run(() => offersApi.release(o.id, r.id), `${r.name} released`)}>Release</Button>
                      )}
                    </div>
                  ) : (
                    <span className="text-xs text-gray-400">{r.status === "PENDING" ? "Waiting for reply" : "—"}</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-gray-500">
        Allocated {o.confirmed_dumpers} of {o.required_dumpers} dumper(s). Recipients assign their own dumpers once confirmed.
      </p>
      {showTrips && <TripList trips={trips} />}
    </div>
  );
}

// ── Recipient card (Adda Manager / Dumper Owner) ─────────────────────────────

function RecipientOfferCard({
  o, fleet, drivers, onChange,
}: { o: TransportOffer; fleet: Dumper[]; drivers: Driver[]; onChange: () => void }) {
  const me = o.my_response;
  const [busy, setBusy] = useState(false);
  const [dumpersOffered, setDumpersOffered] = useState(String(Math.min(o.remaining_dumpers || 1, fleet.length || 1)));
  const [note, setNote] = useState("");
  const [assignOpen, setAssignOpen] = useState(false);
  const [picked, setPicked] = useState<Record<string, string>>({}); // dumper_id -> driver_id ("" = default)
  const [trips, setTrips] = useState<OfferTrip[]>([]);

  const loadTrips = useCallback(() => {
    if (me && me.assigned_trips > 0) offersApi.trips(o.id).then(setTrips).catch(() => setTrips([]));
  }, [me, o.id]);
  useEffect(loadTrips, [loadTrips]);
  useLiveRefresh(loadTrips);

  const open = (o.status === "OPEN" || o.status === "PARTIALLY_ALLOCATED") && !o.is_expired;
  const canRespond = open && me && (me.status === "PENDING" || me.status === "ACCEPTED" || me.status === "DECLINED");
  const slotsLeft = me ? me.dumpers_confirmed - me.assigned_trips : 0;

  async function respond(action: "ACCEPT" | "DECLINE") {
    setBusy(true);
    try {
      await offersApi.respond(o.id, {
        action,
        dumpers_offered: action === "ACCEPT" ? parseInt(dumpersOffered, 10) : undefined,
        note: note || undefined,
      });
      toast.success(action === "ACCEPT" ? "Accepted — Jeevay Rana Brothers will confirm your allocation" : "Offer declined");
      onChange();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Could not respond");
    } finally {
      setBusy(false);
    }
  }

  async function assign() {
    if (!me) return;
    const assignments = Object.entries(picked).map(([dumper_id, driver_id]) => ({ dumper_id, driver_id: driver_id || undefined }));
    if (assignments.length === 0) {
      toast.error("Select at least one dumper");
      return;
    }
    setBusy(true);
    try {
      const res = await offersApi.assign(o.id, me.id, assignments);
      toast.success(`${res.trips.length} trip(s) created — dispatch codes: ${res.trips.map((t) => t.dispatch_code).join(", ")}`);
      setAssignOpen(false);
      setPicked({});
      onChange();
      setTrips(await offersApi.trips(o.id).catch(() => []));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Assignment failed");
    } finally {
      setBusy(false);
    }
  }

  const available = fleet.filter((d) => d.is_active && d.status !== "MAINTENANCE" && d.status !== "INACTIVE");

  return (
    <div className="bg-white rounded-xl border border-gray-200 p-4 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Megaphone className="w-4 h-4 text-brand-600" />
          <span className="font-mono font-bold text-brand-700">{o.offer_number}</span>
          {me && <Pill status={me.status} label={me.status === "CONFIRMED" ? `Confirmed: ${me.dumpers_confirmed} dumper(s)` : humanize(me.status)} />}
          {!open && <Pill status={o.status} />}
          {o.is_expired && <Pill status="CANCELLED" label="Expired" />}
        </div>
        <p className="text-lg font-bold text-gray-900">{rateText(o)}</p>
      </div>

      <OfferFacts o={o} />

      {canRespond && (
        <div className="border-t border-gray-100 pt-3 flex flex-wrap items-end gap-3">
          <Input label="Dumpers I can supply" type="number" min={1} max={o.remaining_dumpers} className="w-28"
            value={dumpersOffered} onChange={(e) => setDumpersOffered(e.target.value)} />
          <Input label="Note to Jeevay Rana Brothers (optional)" className="w-64" value={note} onChange={(e) => setNote(e.target.value)} />
          <Button loading={busy} icon={<CheckCircle className="w-4 h-4" />} onClick={() => respond("ACCEPT")}>
            {me?.status === "ACCEPTED" ? "Update" : "Accept"}
          </Button>
          {me?.status !== "DECLINED" && (
            <Button variant="outline" loading={busy} icon={<XCircle className="w-4 h-4" />} onClick={() => respond("DECLINE")}>Decline</Button>
          )}
        </div>
      )}
      {me?.status === "ACCEPTED" && (
        <p className="text-sm text-teal-700 bg-teal-50 rounded-lg p-2">You offered {me.dumpers_offered} dumper(s). Jeevay Rana Brothers will call / confirm how many to send.</p>
      )}

      {me?.status === "CONFIRMED" && (
        <div className="border-t border-gray-100 pt-3 space-y-2">
          <p className="text-sm text-emerald-800 bg-emerald-50 rounded-lg p-2">
            Jeevay Rana Brothers confirmed {me.dumpers_confirmed} dumper(s). {me.assigned_trips} assigned{slotsLeft > 0 ? ` — assign ${slotsLeft} more to receive dispatch codes for the pump and loading point.` : "."}
          </p>
          {slotsLeft > 0 && o.status !== "CANCELLED" && (
            <Button icon={<Truck className="w-4 h-4" />} onClick={() => setAssignOpen(true)}>Assign Dumpers & Drivers</Button>
          )}
        </div>
      )}
      <TripList trips={trips} />

      <Modal open={assignOpen} onClose={() => setAssignOpen(false)} title={`Assign dumpers — ${o.offer_number}`} size="lg">
        <p className="text-sm text-gray-600 mb-3">Select up to {slotsLeft} dumper(s). Each gets a trip and a dispatch code.</p>
        {available.length === 0 && <p className="text-sm text-gray-500">No active dumpers registered. Add dumpers first.</p>}
        <ul className="divide-y divide-gray-100 border border-gray-200 rounded-lg max-h-80 overflow-y-auto">
          {available.map((d) => {
            const checked = d.id in picked;
            const ownDrivers = drivers.filter((dr) => dr.owner_id === d.owner_id);
            return (
              <li key={d.id} className="flex flex-wrap items-center gap-3 px-3 py-2">
                <label className="flex items-center gap-2 cursor-pointer min-w-[10rem]">
                  <input type="checkbox" checked={checked}
                    disabled={!checked && Object.keys(picked).length >= slotsLeft}
                    onChange={() => setPicked((p) => {
                      const next = { ...p };
                      if (checked) delete next[d.id]; else next[d.id] = d.driver_id ?? "";
                      return next;
                    })} />
                  <span className="font-mono font-semibold">{d.vehicle_number}</span>
                </label>
                <span className="text-xs text-gray-500">{d.owner_name} · {humanize(d.status)}</span>
                {checked && (
                  <select value={picked[d.id]} onChange={(e) => setPicked((p) => ({ ...p, [d.id]: e.target.value }))}
                    className="ml-auto px-2 py-1 text-sm border border-gray-300 rounded-lg">
                    <option value="">Default driver</option>
                    {ownDrivers.map((dr) => <option key={dr.id} value={dr.id}>{dr.name}</option>)}
                  </select>
                )}
              </li>
            );
          })}
        </ul>
        <div className="flex justify-end gap-3 mt-4">
          <Button variant="outline" onClick={() => setAssignOpen(false)}>Cancel</Button>
          <Button loading={busy} onClick={assign}>Create {Object.keys(picked).length} Trip(s)</Button>
        </div>
      </Modal>
    </div>
  );
}

// ── Page ─────────────────────────────────────────────────────────────────────

export default function OffersPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "SUPER_ADMIN";
  const contractId = useQueryParam("contract_id");
  const [statusFilter, setStatusFilter] = useState("");
  const [offers, setOffers] = useState<TransportOffer[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [fleet, setFleet] = useState<Dumper[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);

  const params = useMemo(() => ({
    page, page_size: 10, status: statusFilter || undefined, contract_id: contractId || undefined,
  }), [page, statusFilter, contractId]);

  const load = useCallback((quiet = false) => {
    if (!quiet) setLoading(true);
    offersApi.list(params)
      .then((r) => { setOffers(r.items); setTotal(r.total); })
      .catch((e) => { if (!quiet) toast.error(e.message); })
      .finally(() => { if (!quiet) setLoading(false); });
  }, [params]);

  useEffect(() => load(), [load]);
  useLiveRefresh(() => load(true));
  useEffect(() => {
    if (isAdmin || !user) return;
    dumpersApi.list(ALL).then((r) => setFleet(r.items)).catch(() => {});
    driversApi.list(ALL).then((r) => setDrivers(r.items)).catch(() => {});
  }, [isAdmin, user]);

  const pages = Math.max(1, Math.ceil(total / 10));

  return (
    <div className="flex-1">
      <Header
        title={isAdmin ? "Transportation Offers" : "Offers for You"}
        subtitle={`${total} offer(s)${contractId ? " · this contract" : ""}`}
        actions={isAdmin && contractId ? <Link href="/offers"><Button size="sm" variant="outline">All offers</Button></Link> : undefined}
      />
      <div className="p-4 sm:p-6 space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
            className="px-3 py-2 text-sm border border-gray-300 rounded-lg bg-white">
            <option value="">All statuses</option>
            {["OPEN", "PARTIALLY_ALLOCATED", "FULLY_ALLOCATED", "CLOSED", "CANCELLED"].map((s) => (
              <option key={s} value={s}>{humanize(s)}</option>
            ))}
          </select>
          {!isAdmin && (
            <p className="text-xs text-gray-500">Accept an offer to tell Jeevay Rana Brothers how many dumpers you can send. Jeevay Rana Brothers confirms the final allocation.</p>
          )}
        </div>

        {loading && <p className="text-sm text-gray-500">Loading…</p>}
        {!loading && offers.length === 0 && (
          <EmptyState
            title="No offers"
            description={isAdmin ? "Approve a contract and publish an offer from the Contracts page." : "New offers from Jeevay Rana Brothers will appear here and in your notifications."}
            icon={<Users className="w-8 h-8" />}
          />
        )}
        {offers.map((o) =>
          isAdmin ? (
            <AdminOfferCard key={o.id} o={o} onChange={load} />
          ) : (
            <RecipientOfferCard key={o.id} o={o} fleet={fleet} drivers={drivers} onChange={load} />
          )
        )}

        {pages > 1 && (
          <div className="flex items-center justify-center gap-2">
            <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
            <span className="text-sm text-gray-600">Page {page} of {pages}</span>
            <Button size="sm" variant="outline" disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>Next</Button>
          </div>
        )}
      </div>
    </div>
  );
}
