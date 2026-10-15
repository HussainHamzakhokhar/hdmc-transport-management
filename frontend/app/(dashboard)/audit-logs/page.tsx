"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { History } from "lucide-react";
import Header from "@/components/layout/Header";
import DataTable from "@/components/ui/DataTable";
import EmptyState from "@/components/shared/EmptyState";
import { auditApi } from "@/lib/api";
import type { AuditLogEntry } from "@/types";
import { formatDate } from "@/lib/utils";
import { usePaginatedList } from "@/hooks/usePaginatedList";

const ENTITY_OPTIONS = [
  "trip", "builty", "measurement", "royalty", "fuel", "commission", "reaching",
  "payment", "contractor", "adda", "adda_manager", "dumper_owner", "dumper", "driver",
  "material", "material_supplier",
];

function valueLabel(v: unknown): string {
  if (v === null || v === undefined) return "—";
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
}

export default function AuditLogsPage() {
  const [entityFilter, setEntityFilter] = useState("");
  const [entityIdFilter, setEntityIdFilter] = useState("");

  const filterParams = useMemo(
    () => ({ entity: entityFilter || undefined, entity_id: entityIdFilter || undefined }),
    [entityFilter, entityIdFilter]
  );

  const { items, total, page, pageSize, setPage, loading } =
    usePaginatedList<AuditLogEntry>(auditApi.list, filterParams);

  const filterToolbar = (
    <div className="flex flex-wrap gap-2 items-center">
      <select
        value={entityFilter}
        onChange={(e) => setEntityFilter(e.target.value)}
        className="px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white"
      >
        <option value="">All Entities</option>
        {ENTITY_OPTIONS.map((e) => (
          <option key={e} value={e}>{e.replace(/_/g, " ")}</option>
        ))}
      </select>
      <input
        type="text"
        value={entityIdFilter}
        onChange={(e) => setEntityIdFilter(e.target.value)}
        placeholder="Entity ID…"
        className="px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
      />
    </div>
  );

  return (
    <div className="flex-1">
      <Header title="Audit Log" subtitle="Every financial and status change, system-wide" />

      <div className="p-6">
        {!loading && items.length === 0 && !entityFilter && !entityIdFilter ? (
          <EmptyState
            title="No audit entries yet"
            description="Financial and status changes across the system will appear here."
            icon={<History className="w-12 h-12" />}
          />
        ) : (
          <DataTable
            columns={[
              { key: "created_at", header: "When", render: (l) => formatDate(l.created_at) },
              { key: "user_name", header: "User", render: (l) => l.user_name ?? "System" },
              { key: "action", header: "Action", render: (l) => <span className="font-semibold">{l.action}</span> },
              { key: "entity", header: "Entity", hideOnMobile: true, render: (l) => l.entity.replace(/_/g, " ") },
              {
                key: "entity_id",
                header: "Entity ID",
                hideOnMobile: true,
                render: (l) =>
                  l.entity === "trip" && l.entity_id ? (
                    <Link href={`/trips/${l.entity_id}`} className="text-brand-700 hover:underline font-mono text-xs" onClick={(e) => e.stopPropagation()}>
                      {l.entity_id.slice(0, 8)}…
                    </Link>
                  ) : (
                    <span className="font-mono text-xs text-gray-500">{l.entity_id?.slice(0, 8) ?? "—"}</span>
                  ),
              },
              {
                key: "change",
                header: "Change",
                render: (l) =>
                  l.old_value != null || l.new_value != null ? (
                    <span className="text-xs text-gray-600">
                      {valueLabel(l.old_value)} → {valueLabel(l.new_value)}
                    </span>
                  ) : (
                    <span className="text-xs text-gray-400">—</span>
                  ),
              },
            ]}
            data={items}
            total={total}
            page={page}
            pageSize={pageSize}
            onPageChange={setPage}
            loading={loading}
            toolbar={filterToolbar}
            rowKey={(l) => l.id}
            emptyMessage="No audit entries match your filters"
          />
        )}
      </div>
    </div>
  );
}
