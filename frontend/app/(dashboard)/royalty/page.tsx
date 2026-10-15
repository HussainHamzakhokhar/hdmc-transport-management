"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import Header from "@/components/layout/Header";
import DataTable from "@/components/ui/DataTable";
import { tripsApi } from "@/lib/api";
import type { Trip } from "@/types";
import { formatCurrency, formatDate } from "@/lib/utils";
import { usePaginatedList } from "@/hooks/usePaginatedList";

export default function RoyaltyPage() {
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
      <Header
        title="Royalty"
        subtitle={`${total} trips with royalty records`}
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
              key: "material_name",
              header: "Material",
              render: (r) => r.material_name ?? "—",
            },
            {
              key: "royalty_amount",
              header: "Amount",
              className: "text-right",
              render: (r) => (
                <span className="font-semibold text-amber-700">
                  {r.royalty_amount ? formatCurrency(r.royalty_amount) : "—"}
                </span>
              ),
            },
            {
              key: "royalty_paid_by",
              header: "Paid By",
              hideOnMobile: true,
              render: (r) => r.royalty_paid_by?.replace("_", " ") ?? "—",
            },
            {
              key: "royalty_status",
              header: "Status",
              render: (r) => {
                const colors: Record<string, string> = {
                  PENDING: "bg-yellow-100 text-yellow-800",
                  PAID: "bg-green-100 text-green-700",
                  NOT_APPLICABLE: "bg-gray-100 text-gray-600",
                };
                return (
                  <span
                    className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${colors[r.royalty_status] ?? "bg-gray-100 text-gray-600"}`}
                  >
                    {r.royalty_status.replace("_", " ")}
                  </span>
                );
              },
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
          emptyMessage="No royalty records found"
        />
      </div>
    </div>
  );
}
