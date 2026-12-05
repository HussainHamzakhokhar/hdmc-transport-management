"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Plus, BarChart3, FileText } from "lucide-react";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import DataTable from "@/components/ui/DataTable";
import StatusBadge from "@/components/trips/TripStatusBadge";
import EmptyState from "@/components/shared/EmptyState";
import { tripsApi, contractorsApi, addasApi } from "@/lib/api";
import type { Trip, Contractor, Adda, TripStatus } from "@/types";
import { formatCurrency, formatDate, truncate } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";
import { usePaginatedList } from "@/hooks/usePaginatedList";
import { useQueryParam } from "@/hooks/useQueryParam";

const TRIP_STATUSES: { value: TripStatus; label: string }[] = [
  { value: "DRAFT", label: "Draft" },
  { value: "ASSIGNED", label: "Assigned" },
  { value: "BUILTY_ISSUED", label: "Builty Issued" },
  { value: "LOADING", label: "Loading" },
  { value: "LOADED", label: "Loaded" },
  { value: "ON_ROUTE", label: "On Route" },
  { value: "REACHED", label: "Reached" },
  { value: "MEASUREMENT_VERIFIED", label: "Meas. Verified" },
  { value: "PAYMENT_PENDING", label: "Payment Pending" },
  { value: "PAID", label: "Paid" },
  { value: "COMPLETED", label: "Completed" },
  { value: "CANCELLED", label: "Cancelled" },
];

export default function TripsPage() {
  const router = useRouter();
  const { user } = useAuth();
  const isAdmin = user?.role === "SUPER_ADMIN" || user?.role === "ADDA_MANAGER";
  const isSuper = user?.role === "SUPER_ADMIN";
  // Transporter money is visible to Jeevay Rana Brothers and the transporter only.
  const seesMoney = isAdmin || user?.role === "DUMPER_OWNER";
  const seesCode = user?.role !== "CONTRACTOR";
  const contractParam = useQueryParam("contract_id");

  const [contractors, setContractors] = useState<Contractor[]>([]);
  const [addas, setAddas] = useState<Adda[]>([]);
  const [statusFilter, setStatusFilter] = useState<TripStatus | "">("");
  const [contractorFilter, setContractorFilter] = useState("");
  const [addaFilter, setAddaFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const filterParams = useMemo(
    () => ({
      trip_status: statusFilter || undefined,
      contractor_id: contractorFilter || undefined,
      adda_id: addaFilter || undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
      contract_id: contractParam || undefined,
    }),
    [statusFilter, contractorFilter, addaFilter, dateFrom, dateTo, contractParam]
  );

  const {
    items: trips,
    total,
    page,
    pageSize,
    setPage,
    search,
    setSearch,
    loading,
  } = usePaginatedList<Trip>(tripsApi.list, filterParams);

  useEffect(() => {
    setPage(1);
  }, [statusFilter, contractorFilter, addaFilter, dateFrom, dateTo, setPage]);

  useEffect(() => {
    if (!isSuper) return; // contractor & adda filters are HDMC-only
    Promise.all([
      contractorsApi.list({ page: 1, page_size: 100 }),
      addasApi.list({ page: 1, page_size: 100 }),
    ]).then(([c, a]) => {
      setContractors(c.items);
      setAddas(a.items);
    }).catch(() => {});
  }, [isSuper]);

  const filterToolbar = (
    <div className="flex flex-wrap gap-2 items-center">
      <select
        value={statusFilter}
        onChange={(e) => setStatusFilter(e.target.value as TripStatus | "")}
        className="px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white"
      >
        <option value="">All Statuses</option>
        {TRIP_STATUSES.map((s) => (
          <option key={s.value} value={s.value}>{s.label}</option>
        ))}
      </select>

      {isSuper && (
        <>
          <select
            value={contractorFilter}
            onChange={(e) => setContractorFilter(e.target.value)}
            className="px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white"
          >
            <option value="">All Contractors</option>
            {contractors.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <select
            value={addaFilter}
            onChange={(e) => setAddaFilter(e.target.value)}
            className="px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white"
          >
            <option value="">All Addas</option>
            {addas.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
        </>
      )}

      <input
        type="date"
        value={dateFrom}
        onChange={(e) => setDateFrom(e.target.value)}
        className="px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
        aria-label="Date from"
      />
      <input
        type="date"
        value={dateTo}
        onChange={(e) => setDateTo(e.target.value)}
        className="px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
        aria-label="Date to"
      />
    </div>
  );

  return (
    <div className="flex-1">
      <Header
        title={user?.role === "DRIVER" ? "My Trips" : "Trips / Builty"}
        subtitle={`${total} trips${contractParam ? " · filtered by contract" : ""}`}
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search trip#, builty#, dispatch code…"
        actions={
          <div className="flex items-center gap-2">
            {seesMoney && (
              <Link href="/reports">
                <Button variant="outline" size="sm" icon={<BarChart3 className="w-4 h-4" />}>
                  Excel Export
                </Button>
              </Link>
            )}
            {isAdmin && (
              <Link href="/trips/new">
                <Button icon={<Plus className="w-4 h-4" />} size="sm">New Trip</Button>
              </Link>
            )}
          </div>
        }
      />

      <div className="p-6 space-y-4">
        {!loading && trips.length === 0 && !search && !statusFilter && !contractorFilter && !addaFilter && !dateFrom && !dateTo ? (
          <EmptyState
            title="No trips found"
            description="Create a new trip to start tracking transportation."
            icon={<FileText className="w-12 h-12" />}
            action={isAdmin && <Link href="/trips/new"><Button icon={<Plus className="w-4 h-4" />}>New Trip</Button></Link>}
          />
        ) : (
          <DataTable
            columns={[
              {
                key: "trip_number",
                header: "Trip #",
                render: (trip) => (
                  <Link href={`/trips/${trip.id}`} className="font-bold text-brand-700 hover:underline" onClick={(e) => e.stopPropagation()}>
                    {trip.trip_number}
                  </Link>
                ),
              },
              ...(seesCode ? [{
                key: "code",
                header: "Dispatch Code",
                render: (trip: Trip) => <span className="font-mono text-xs font-semibold text-orange-700">{trip.dispatch_code ?? "—"}</span>,
              }] : []),
              {
                key: "builty",
                header: "Builty",
                hideOnMobile: true,
                render: (trip) => <span className="font-mono text-xs">{trip.builty_number ?? "—"}</span>,
              },
              {
                key: "date",
                header: "Date",
                render: (trip) => formatDate(trip.trip_date),
              },
              {
                key: "vehicle",
                header: "Vehicle",
                render: (trip) => <span className="font-mono font-semibold text-xs">{trip.vehicle_number ?? "—"}</span>,
              },
              {
                key: "material",
                header: "Material",
                hideOnMobile: true,
                render: (trip) => trip.material_name ?? "—",
              },
              {
                key: "route",
                header: "From → To",
                hideOnMobile: true,
                render: (trip) => (
                  <span className="text-xs">
                    <span className="text-gray-500">{truncate(trip.loading_point, 12)}</span>
                    {" → "}
                    <span className="text-gray-700">{truncate(trip.destination, 12)}</span>
                  </span>
                ),
              },
              ...(seesMoney ? [
                {
                  key: "gross_fare",
                  header: "Gross Fare",
                  className: "text-right",
                  hideOnMobile: true,
                  render: (trip: Trip) => formatCurrency(trip.gross_fare),
                },
                {
                  key: "net_payment",
                  header: "Net Payment",
                  className: "text-right",
                  render: (trip: Trip) => (
                    <span className="font-bold text-emerald-700">{formatCurrency(trip.net_dumper_payment)}</span>
                  ),
                },
              ] : []),
              {
                key: "trip_status",
                header: "Trip Status",
                render: (trip) => <StatusBadge status={trip.trip_status} type="trip" />,
              },
              ...(seesMoney ? [{
                key: "payment_status",
                header: "Payment",
                hideOnMobile: true,
                render: (trip: Trip) => <StatusBadge status={trip.payment_status} type="payment" />,
              }] : []),
            ]}
            data={trips}
            total={total}
            page={page}
            pageSize={pageSize}
            onPageChange={setPage}
            loading={loading}
            rowKey={(trip) => trip.id}
            onRowClick={(trip) => router.push(`/trips/${trip.id}`)}
            toolbar={filterToolbar}
            emptyMessage="No trips match your filters"
          />
        )}

        {trips.length > 0 && seesMoney && (
          <div>
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
              {[
                {
                  label: "Total Gross Fare",
                  value: trips.reduce((s, t) => s + (t.gross_fare ?? 0), 0),
                  bg: "bg-blue-950",
                  border: "border-l-blue-400",
                  text: "text-blue-300",
                },
                {
                  label: "Total Commission",
                  value: trips.reduce((s, t) => s + (t.commission_amount ?? 0), 0),
                  bg: "bg-purple-950",
                  border: "border-l-purple-400",
                  text: "text-purple-300",
                },
                {
                  label: "Total Fuel",
                  value: trips.reduce((s, t) => s + (t.fuel_amount ?? 0), 0),
                  bg: "bg-orange-950",
                  border: "border-l-orange-400",
                  text: "text-orange-300",
                },
                {
                  label: "Total Royalty",
                  value: trips.reduce((s, t) => s + (t.royalty_amount ?? 0), 0),
                  bg: "bg-amber-950",
                  border: "border-l-amber-400",
                  text: "text-amber-300",
                },
                {
                  label: "Net Dumper Total",
                  value: trips.reduce((s, t) => s + (t.net_dumper_payment ?? 0), 0),
                  bg: "bg-emerald-950",
                  border: "border-l-emerald-400",
                  text: "text-emerald-300",
                },
              ].map(({ label, value, bg, border, text }) => (
                <div
                  key={label}
                  className={`${bg} ${border} rounded-lg border-l-4 border-y border-r border-white/10 p-3 shadow-card`}
                >
                  <p className={`${text} text-[11px] font-medium truncate`}>{label}</p>
                  <p className="text-white text-sm font-bold mt-0.5">{formatCurrency(value)}</p>
                </div>
              ))}
            </div>
            <p className="text-gray-400 text-[11px] text-center mt-2">Totals for current page only</p>
          </div>
        )}
      </div>
    </div>
  );
}
