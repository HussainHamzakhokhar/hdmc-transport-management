"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { FileText, ExternalLink } from "lucide-react";
import Header from "@/components/layout/Header";
import DataTable from "@/components/ui/DataTable";
import { documentsApi, fileUrl } from "@/lib/api";
import type { DocumentType, TripDocument } from "@/types";
import { formatDate, humanize } from "@/lib/utils";
import { usePaginatedList } from "@/hooks/usePaginatedList";

const TYPES: DocumentType[] = [
  "BUILTY", "WEIGHBRIDGE", "ROYALTY_RECEIPT", "FUEL_RECEIPT", "MATERIAL_RECEIPT", "REACHING_RECEIPT", "PAYMENT_RECEIPT", "OTHER",
];

/** Every receipt the signed-in user is allowed to see, across their trips. */
export default function ReceiptsPage() {
  const [type, setType] = useState("");
  const params = useMemo(() => ({ document_type: type || undefined }), [type]);
  const { items, total, page, pageSize, setPage, loading } = usePaginatedList<TripDocument>(documentsApi.listAll, params);

  return (
    <div className="flex-1">
      <Header title="Receipts & Documents" subtitle={`${total} document(s)`} />
      <div className="p-4 sm:p-6">
        <DataTable
          toolbar={
            <select value={type} onChange={(e) => setType(e.target.value)} className="px-3 py-2 text-sm border border-gray-300 rounded-lg bg-white">
              <option value="">All types</option>
              {TYPES.map((t) => <option key={t} value={t}>{humanize(t)}</option>)}
            </select>
          }
          columns={[
            { key: "type", header: "Type", render: (d) => <span className="inline-flex items-center gap-1.5"><FileText className="w-4 h-4 text-gray-400" />{humanize(d.document_type)}</span> },
            { key: "trip", header: "Trip", render: (d) => <Link href={`/trips/${d.trip_id}`} onClick={(e) => e.stopPropagation()} className="font-semibold text-brand-700 hover:underline">{d.trip_number ?? "Trip"}</Link> },
            { key: "file", header: "File", hideOnMobile: true, render: (d) => <span className="text-sm text-gray-700">{d.original_filename ?? d.file_name}</span> },
            { key: "date", header: "Uploaded", hideOnMobile: true, render: (d) => formatDate(d.created_at) },
            {
              key: "open", header: "",
              render: (d) => d.download_url ? (
                <a href={fileUrl(d.download_url)} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()} className="text-brand-700 text-xs inline-flex items-center gap-1 hover:underline">
                  Open <ExternalLink className="w-3 h-3" />
                </a>
              ) : null,
            },
          ]}
          data={items}
          total={total}
          page={page}
          pageSize={pageSize}
          onPageChange={setPage}
          loading={loading}
          rowKey={(d) => d.id}
          emptyMessage="No receipts yet"
        />
      </div>
    </div>
  );
}
