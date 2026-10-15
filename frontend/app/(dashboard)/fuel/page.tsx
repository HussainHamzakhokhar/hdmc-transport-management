"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import Header from "@/components/layout/Header";
import DataTable from "@/components/ui/DataTable";
import { tripsApi } from "@/lib/api";
import type { Trip } from "@/types";
import { formatCurrency, formatDate } from "@/lib/utils";
import { usePaginatedList } from "@/hooks/usePaginatedList";

export default function FuelPage() {
  const router = useRouter();
  const {
    items: trips,
    total,
    page,
    pageSize,
    setPage,
    loading,
  } = usePaginatedList<Trip>(tripsApi.list);

  return (
    <div className="flex-1">
      <Header title="Fuel" subtitle={`${total} trips with fuel deductions`} />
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
              key: "vehicle_number",
              header: "Vehicle",
              render: (r) => (
                <span className="font-mono text-xs font-semibold">
                  {r.vehicle_number ?? "—"}
                </span>
              ),
            },
            {
              key: "fuel_amount",
              header: "Fuel Amount",
              className: "text-right",
              render: (r) => (
                <span className="font-semibold text-red-600">
                  {r.fuel_amount ? `− ${formatCurrency(r.fuel_amount)}` : "—"}
                </span>
              ),
            },
            {
              key: "net_dumper_payment",
              header: "Net Payment",
              className: "text-right",
              hideOnMobile: true,
              render: (r) => (
                <span className="font-bold text-emerald-700">
                  {formatCurrency(r.net_dumper_payment ?? 0)}
                </span>
              ),
            },
            {
              key: "trip_date",
              header: "Date",
              render: (r) => formatDate(r.trip_date),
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
          emptyMessage="No fuel records found"
        />
      </div>
    </div>
  );
}
