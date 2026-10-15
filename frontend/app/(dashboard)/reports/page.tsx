"use client";

import { useEffect, useState } from "react";
import {
  FileSpreadsheet,
  Download,
  BarChart3,
  Filter,
  Eye,
  Loader2,
} from "lucide-react";
import { toast } from "sonner";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import {
  reportsApi,
  contractorsApi,
  addasApi,
} from "@/lib/api";
import type { ReportType, Contractor, Adda } from "@/types";
import { formatCurrency } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";
import { useExportJobs } from "@/contexts/ExportJobsContext";

const REPORT_TYPES: {
  id: ReportType;
  label: string;
  description: string;
  icon: string;
}[] = [
  { id: "daily-trips", label: "Daily Trips", description: "Trip activity by day", icon: "📅" },
  { id: "monthly-trips", label: "Monthly Trips", description: "Aggregated monthly trip summary", icon: "📆" },
  { id: "contractor", label: "Contractor Report", description: "Totals per contractor", icon: "🏗️" },
  { id: "adda", label: "Adda Report", description: "Activity per adda / loading point", icon: "📍" },
  { id: "dumper-owner-statement", label: "Dumper Owner Statement", description: "Owner earnings and payments", icon: "👤" },
  { id: "dumper-performance", label: "Dumper Performance", description: "Vehicle utilization and earnings", icon: "🚛" },
  { id: "royalty", label: "Royalty Report", description: "Royalty charges by trip", icon: "🏛️" },
  { id: "fuel", label: "Fuel Report", description: "Fuel deductions per trip", icon: "⛽" },
  { id: "commission", label: "Commission Report", description: "Commission breakdown", icon: "💼" },
  { id: "payment", label: "Payment Report", description: "All payment disbursements", icon: "💰" },
  { id: "outstanding-payments", label: "Outstanding Payments", description: "Unpaid and partial balances", icon: "⚠️" },
  { id: "material-wise", label: "Material-wise", description: "Trips grouped by material", icon: "🪨" },
  { id: "project-wise", label: "Project-wise", description: "Trips grouped by project / contract", icon: "📋" },
  { id: "complete-financial", label: "Complete Financial", description: "Full financial overview", icon: "📊" },
];

interface PreviewData {
  report_type?: string;
  row_count?: number;
  rows?: Record<string, unknown>[];
  totals?: Record<string, number>;
  generated_at?: string;
}

export default function ReportsPage() {
  const { user } = useAuth();
  const { queueExport } = useExportJobs();
  const canFilterByOrg = user?.role === "SUPER_ADMIN" || user?.role === "ADDA_MANAGER";

  const [reportType, setReportType] = useState<ReportType>("daily-trips");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [contractorId, setContractorId] = useState("");
  const [addaId, setAddaId] = useState("");
  const [contractors, setContractors] = useState<Contractor[]>([]);
  const [addas, setAddas] = useState<Adda[]>([]);
  const [preview, setPreview] = useState<PreviewData | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    if (canFilterByOrg) {
      Promise.all([
        contractorsApi.list({ page: 1, page_size: 100 }),
        addasApi.list({ page: 1, page_size: 100 }),
      ]).then(([c, a]) => {
        setContractors(c.items ?? []);
        setAddas(a.items ?? []);
      }).catch(() => {});
    }
  }, [canFilterByOrg]);

  const filterParams = {
    date_from: dateFrom || undefined,
    date_to: dateTo || undefined,
    contractor_id: contractorId || undefined,
    adda_id: addaId || undefined,
  };

  async function handlePreview() {
    setPreviewing(true);
    setPreview(null);
    try {
      const data = await reportsApi.preview(reportType, filterParams);
      setPreview(data as PreviewData);
      toast.success("Preview loaded");
    } catch {
      toast.error("Preview failed");
    } finally {
      setPreviewing(false);
    }
  }

  async function handleExport() {
    setExporting(true);
    try {
      await queueExport(reportType, filterParams);
      toast.info("Generating report… it will download automatically when ready.");
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : "Failed to queue export");
    } finally {
      setExporting(false);
    }
  }

  if (!user) {
    return (
      <div className="flex-1">
        <Header title="Reports" subtitle="Generate and export Excel reports" />
        <div className="flex flex-col items-center justify-center py-24 text-center">
          <BarChart3 className="w-12 h-12 text-gray-300 mb-4" />
          <h2 className="text-lg font-semibold text-gray-700">Access Restricted</h2>
          <p className="text-sm text-gray-500 mt-1">Sign in to access reports.</p>
        </div>
      </div>
    );
  }

  const previewRows = preview?.rows ?? [];
  const previewColumns =
    previewRows.length > 0 ? Object.keys(previewRows[0]) : [];

  return (
    <div className="flex-1">
      <Header
        title="Reports"
        subtitle="14 report types — preview and export to Excel"
      />

      {/* Filter toolbar — a second navbar row directly under the header */}
      <div className="no-print bg-white border-b border-gray-200 px-6 py-3 flex flex-wrap items-center gap-2.5">
        <Filter className="w-4 h-4 text-gray-400 flex-shrink-0" />
        <input
          type="date"
          value={dateFrom}
          onChange={(e) => setDateFrom(e.target.value)}
          title="Date from"
          className="px-3 py-1.5 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white"
        />
        <span className="text-gray-300 text-sm">–</span>
        <input
          type="date"
          value={dateTo}
          onChange={(e) => setDateTo(e.target.value)}
          title="Date to"
          className="px-3 py-1.5 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white"
        />
        {canFilterByOrg && (
          <>
            <select
              value={contractorId}
              onChange={(e) => setContractorId(e.target.value)}
              className="px-3 py-1.5 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white"
            >
              <option value="">All Contractors</option>
              {contractors.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
            <select
              value={addaId}
              onChange={(e) => setAddaId(e.target.value)}
              className="px-3 py-1.5 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white"
            >
              <option value="">All Addas</option>
              {addas.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
          </>
        )}

        <div className="flex-1" />

        <Button
          variant="outline"
          size="sm"
          icon={<Eye className="w-4 h-4" />}
          loading={previewing}
          onClick={handlePreview}
        >
          Preview
        </Button>
        <Button
          size="sm"
          icon={<Download className="w-4 h-4" />}
          loading={exporting}
          onClick={handleExport}
        >
          Export Excel
        </Button>
      </div>

      <div className="p-6 space-y-6">

        {/* Report type selector + preview — side by side */}
        <div className="grid grid-cols-1 lg:grid-cols-5 gap-6 items-start">
          {/* Selector */}
          <div className="lg:col-span-2 bg-white rounded-xl border border-gray-200 p-4">
            <h2 className="text-sm font-semibold text-gray-800 mb-4 flex items-center gap-2">
              <FileSpreadsheet className="w-4 h-4 text-brand-600" />
              Report Type
              <span className="ml-auto text-xs font-normal text-gray-400">
                {REPORT_TYPES.length} available
              </span>
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 max-h-[520px] overflow-y-auto pr-1">
              {REPORT_TYPES.map((rt) => (
                <button
                  key={rt.id}
                  type="button"
                  onClick={() => {
                    setReportType(rt.id);
                    setPreview(null);
                  }}
                  className={`p-3 rounded-lg border text-left transition-all ${
                    reportType === rt.id
                      ? "border-brand-700 bg-brand-700 shadow-card"
                      : "border-gray-200 hover:border-gray-300 bg-white"
                  }`}
                >
                  <div className="text-xl mb-1.5">{rt.icon}</div>
                  <div
                    className={`font-semibold text-xs ${reportType === rt.id ? "text-white" : "text-gray-800"}`}
                  >
                    {rt.label}
                  </div>
                  <div className={`text-[11px] mt-0.5 ${reportType === rt.id ? "text-brand-100" : "text-gray-500"}`}>
                    {rt.description}
                  </div>
                </button>
              ))}
            </div>
          </div>

          {/* Preview */}
          <div className="lg:col-span-3 space-y-4">
            {preview?.totals && (
              <div className="bg-brand-950 rounded-xl p-4 text-white border border-white/10 shadow-card">
                <p className="text-brand-300 text-xs uppercase tracking-wide mb-2">
                  Preview Totals — {REPORT_TYPES.find((r) => r.id === reportType)?.label}
                </p>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  {Object.entries(preview.totals).map(([key, val]) => (
                    <div key={key}>
                      <p className="text-brand-300 text-[11px] capitalize truncate">{key.replace(/_/g, " ")}</p>
                      <p className="text-white text-sm font-bold mt-0.5">
                        {isMoneyKey(key) ? formatCurrency(val) : val.toLocaleString()}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
              {!preview ? (
                <div className="flex flex-col items-center justify-center py-16 px-6 text-center">
                  <Eye className="w-8 h-8 text-gray-300 mb-3" />
                  <p className="text-sm font-medium text-gray-600">No preview yet</p>
                  <p className="text-xs text-gray-400 mt-1">
                    Pick a report type and filters, then click Preview.
                  </p>
                </div>
              ) : (
                <>
                  <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between">
                    <div>
                      <h3 className="font-semibold text-gray-800">Preview</h3>
                      <p className="text-xs text-gray-500 mt-0.5">
                        {preview.row_count ?? previewRows.length} rows
                        {preview.generated_at ? ` · ${preview.generated_at}` : ""}
                      </p>
                    </div>
                    {previewing && <Loader2 className="w-5 h-5 animate-spin text-brand-600" />}
                  </div>
                  {previewRows.length === 0 ? (
                    <p className="px-6 py-12 text-center text-gray-500 text-sm">No data for selected filters</p>
                  ) : (
                    <div className="overflow-x-auto max-h-[460px] overflow-y-auto">
                      <table className="w-full text-sm hdmc-table min-w-[500px]">
                        <thead>
                          <tr>
                            {previewColumns.map((col) => (
                              <th key={col} className="capitalize">
                                {col.replace("_", " ")}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {previewRows.slice(0, 50).map((row, i) => (
                            <tr key={i}>
                              {previewColumns.map((col) => {
                                const val = row[col];
                                const display =
                                  typeof val === "number" && isMoneyKey(col)
                                    ? formatCurrency(val)
                                    : String(val ?? "—");
                                return <td key={col}>{display}</td>;
                              })}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                      {previewRows.length > 50 && (
                        <p className="px-6 py-3 text-xs text-gray-400 border-t border-gray-100">
                          Showing first 50 of {previewRows.length} rows. Export for full data.
                        </p>
                      )}
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function isMoneyKey(key: string): boolean {
  const k = key.toLowerCase();
  return (
    (k.includes("fare") ||
      k.includes("payment") ||
      k.includes("commission") ||
      k.includes("fuel") ||
      k.includes("royalty") ||
      k.includes("net") ||
      k.includes("gross") ||
      k.includes("amount")) &&
    !k.includes("count")
  );
}
