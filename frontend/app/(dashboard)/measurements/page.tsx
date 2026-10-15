"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import Header from "@/components/layout/Header";
import DataTable from "@/components/ui/DataTable";
import StatusBadge from "@/components/trips/TripStatusBadge";
import { tripsApi } from "@/lib/api";
import type { Trip } from "@/types";
import { formatDate, formatWeight } from "@/lib/utils";
import { usePaginatedList } from "@/hooks/usePaginatedList";

export default function MeasurementsPage() {
  const router = useRouter();
  const {
    items: trips,
    total,
    page,
    pageSize,
    setPage,
    loading,
  } = usePaginatedList<Trip>(tripsApi.list, { trip_status: "REACHED" });

  return (
    <div className="flex-1">
      <Header
        title="Measurements"
        subtitle={`${total} trips pending weighbridge verification`}
      />
      <div className="p-6">
        <DataTable
          columns={[
            {
              key: "trip_number",
              header: "Trip #",
              render: (r) => (
                <Link
                  href={`/trips/${r.id}`}
                  onClick={(e) => e.stopPropagation()}
                  className="font-bold text-brand-700 hover:underline"
                >
                  {r.trip_number}
                </Link>
              ),
            },
            {
              key: "builty_number",
              header: "Builty",
              render: (r) => (
                <span className="font-mono text-xs">{r.builty_number ?? "—"}</span>
              ),
            },
            {
              key: "trip_date",
              header: "Date",
              render: (r) => formatDate(r.trip_date),
            },
            {
              key: "vehicle_number",
              header: "Vehicle",
              hideOnMobile: true,
              render: (r) => (
                <span className="font-mono text-xs">{r.vehicle_number ?? "—"}</span>
              ),
            },
            {
              key: "gross_weight_kg",
              header: "Gross Wt",
              className: "text-right",
              hideOnMobile: true,
              render: (r) => (
                <span className="font-mono text-xs">
                  {r.gross_weight_kg ? formatWeight(r.gross_weight_kg) : "—"}
                </span>
              ),
            },
            {
              key: "tare_weight_kg",
              header: "Tare Wt",
              className: "text-right",
              hideOnMobile: true,
              render: (r) => (
                <span className="font-mono text-xs">
                  {r.tare_weight_kg ? formatWeight(r.tare_weight_kg) : "—"}
                </span>
              ),
            },
            {
              key: "net_tons",
              header: "Net Tons",
              className: "text-right",
              render: (r) => (
                <span className="font-mono text-xs font-semibold">
                  {r.net_tons != null ? `${r.net_tons.toFixed(3)} t` : "—"}
                </span>
              ),
            },
            {
              key: "trip_status",
              header: "Status",
              render: (r) => <StatusBadge status={r.trip_status} type="trip" />,
            },
          ]}
          data={trips}
          total={total}
          page={page}
          pageSize={pageSize}
          onPageChange={setPage}
          loading={loading}
          onRowClick={(r) => router.push(`/trips/${r.id}`)}
          rowKey={(r) => r.id}
          emptyMessage="No trips awaiting measurement verification"
        />
      </div>
    </div>
  );
}
