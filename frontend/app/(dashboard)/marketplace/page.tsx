"use client";

import { useEffect, useMemo, useState } from "react";
import { Plus, ShoppingCart, Check, X as XIcon, Loader2 } from "lucide-react";
import { toast } from "sonner";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import { Select } from "@/components/ui/Input";
import DataTable from "@/components/ui/DataTable";
import Modal from "@/components/shared/Modal";
import EmptyState from "@/components/shared/EmptyState";
import { marketplaceApi, materialsApi } from "@/lib/api";
import type { Material, MaterialRate, MarketplaceRequest, MarketplaceTimelineEntry } from "@/types";
import { formatCurrency, formatDate } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";
import { usePaginatedList } from "@/hooks/usePaginatedList";

const STATUS_STYLE: Record<string, string> = {
  PENDING_ADMIN: "bg-yellow-100 text-yellow-800",
  ADMIN_APPROVED: "bg-blue-100 text-blue-700",
  ADMIN_REJECTED: "bg-red-100 text-red-700",
  LOCKED: "bg-purple-100 text-purple-700",
  FULFILLED: "bg-green-100 text-green-800",
  CANCELLED: "bg-gray-100 text-gray-600",
};

const STATUS_LABEL: Record<string, string> = {
  PENDING_ADMIN: "Pending Admin",
  ADMIN_APPROVED: "Approved — Open",
  ADMIN_REJECTED: "Rejected",
  LOCKED: "Locked",
  FULFILLED: "Fulfilled",
  CANCELLED: "Cancelled",
};

function StatusPill({ status }: { status: string }) {
  return (
    <span className={`inline-flex px-2.5 py-1 rounded-full text-xs font-semibold ${STATUS_STYLE[status] ?? "bg-gray-100 text-gray-600"}`}>
      {STATUS_LABEL[status] ?? status}
    </span>
  );
}

export default function MarketplacePage() {
  const { user } = useAuth();
  const role = user?.role;
  const isAdmin = role === "SUPER_ADMIN";
  const isContractor = role === "CONTRACTOR";
  const isPartner = role === "ADDA_MANAGER" || role === "DUMPER_OWNER";

  const [partnerTab, setPartnerTab] = useState<"available" | "mine">("available");
  const [statusFilter, setStatusFilter] = useState("");

  const extraParams = useMemo(() => {
    if (isPartner && partnerTab === "available") return { status: "ADMIN_APPROVED" };
    if (isAdmin && statusFilter) return { status: statusFilter };
    return {};
  }, [isPartner, partnerTab, isAdmin, statusFilter]);

  const {
    items: requests, total, page, pageSize, setPage, loading, reload,
  } = usePaginatedList<MarketplaceRequest>(marketplaceApi.requests.list, extraParams);

  const visibleRequests = isPartner && partnerTab === "mine"
    ? requests.filter((r) => r.status !== "ADMIN_APPROVED")
    : requests;

  // New request form (contractor)
  const [showNewModal, setShowNewModal] = useState(false);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [rates, setRates] = useState<MaterialRate[]>([]);
  const [form, setForm] = useState({ material_id: "", zone_id: "", quantity: "", notes: "" });
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (isContractor) {
      materialsApi.list({ page: 1, page_size: 100 }).then((r) => setMaterials(r.items ?? [])).catch(() => {});
      marketplaceApi.rates.list().then(setRates).catch(() => {});
    }
  }, [isContractor]);

  const zonesForMaterial = rates.filter((r) => r.material_id === form.material_id);
  const selectedRate = zonesForMaterial.find((r) => r.zone_id === form.zone_id);
  const previewTotal = selectedRate && form.quantity ? selectedRate.rate * parseFloat(form.quantity || "0") : 0;

  const openNewRequest = () => {
    setForm({ material_id: "", zone_id: "", quantity: "", notes: "" });
    setShowNewModal(true);
  };

  const handleCreateRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.material_id || !form.zone_id || !form.quantity) return;
    setSubmitting(true);
    try {
      await marketplaceApi.requests.create({
        material_id: form.material_id,
        zone_id: form.zone_id,
        quantity: parseFloat(form.quantity),
        notes: form.notes || undefined,
      });
      toast.success("Request submitted for admin approval");
      setShowNewModal(false);
      reload();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to submit request");
    } finally {
      setSubmitting(false);
    }
  };

  // Detail modal
  const [selected, setSelected] = useState<MarketplaceRequest | null>(null);
  const [timeline, setTimeline] = useState<MarketplaceTimelineEntry[]>([]);
  const [timelineLoading, setTimelineLoading] = useState(false);
  const [acting, setActing] = useState(false);
  const [rejectReason, setRejectReason] = useState("");

  const openDetail = (req: MarketplaceRequest) => {
    setSelected(req);
    setRejectReason("");
    setTimelineLoading(true);
    marketplaceApi.requests.timeline(req.id)
      .then(setTimeline)
      .catch(() => setTimeline([]))
      .finally(() => setTimelineLoading(false));
  };

  const refreshSelected = async () => {
    if (!selected) return;
    try {
      const fresh = await marketplaceApi.requests.get(selected.id);
      setSelected(fresh);
      marketplaceApi.requests.timeline(selected.id).then(setTimeline).catch(() => {});
    } catch {
      /* request may no longer be visible (e.g. lost the accept race) */
      setSelected(null);
    }
    reload();
  };

  const runAction = async (fn: () => Promise<unknown>, successMsg: string) => {
    setActing(true);
    try {
      await fn();
      toast.success(successMsg);
      await refreshSelected();
    } catch (err) {
      const message = err instanceof Error ? err.message : "Action failed";
      if (message.toLowerCase().includes("already been accepted")) {
        toast.error("Too late — another party already accepted this request.");
        setSelected(null);
        reload();
      } else {
        toast.error(message);
      }
    } finally {
      setActing(false);
    }
  };

  if (!user) return null;

  return (
    <div className="flex-1">
      <Header
        title="Marketplace"
        subtitle={
          isContractor ? "Request materials at admin-configured rates"
            : isPartner ? "Accept open contractor requests"
            : "All marketplace activity"
        }
        actions={
          isContractor && (
            <Button icon={<Plus className="w-4 h-4" />} onClick={openNewRequest}>New Request</Button>
          )
        }
      />

      <div className="p-6 space-y-4">
        {isPartner && (
          <div className="flex border-b border-gray-200">
            <button
              onClick={() => setPartnerTab("available")}
              className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${partnerTab === "available" ? "border-brand-600 text-brand-700" : "border-transparent text-gray-500 hover:text-gray-700"}`}
            >
              Available
            </button>
            <button
              onClick={() => setPartnerTab("mine")}
              className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${partnerTab === "mine" ? "border-brand-600 text-brand-700" : "border-transparent text-gray-500 hover:text-gray-700"}`}
            >
              My Accepted
            </button>
          </div>
        )}

        {isAdmin && (
          <div className="max-w-xs">
            <Select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              options={[
                { value: "", label: "All Statuses" },
                ...Object.entries(STATUS_LABEL).map(([value, label]) => ({ value, label })),
              ]}
            />
          </div>
        )}

        {!loading && visibleRequests.length === 0 ? (
          <EmptyState
            title="No requests found"
            description={isContractor ? "Submit a new request to buy material at the configured rate." : "Nothing here yet."}
            icon={<ShoppingCart className="w-12 h-12" />}
            action={isContractor && <Button icon={<Plus className="w-4 h-4" />} onClick={openNewRequest}>New Request</Button>}
          />
        ) : (
          <DataTable
            columns={[
              { key: "request_number", header: "Request #", render: (r) => <span className="font-bold text-brand-700">{r.request_number}</span> },
              { key: "material", header: "Material", render: (r) => r.material_name ?? "—" },
              { key: "zone", header: "Zone", hideOnMobile: true, render: (r) => r.zone_name ?? "—" },
              { key: "quantity", header: "Qty", hideOnMobile: true, render: (r) => `${r.quantity} ${r.unit}` },
              { key: "total", header: "Total", className: "text-right", render: (r) => <span className="font-semibold">{formatCurrency(r.total_amount)}</span> },
              ...(isAdmin || isPartner
                ? [{ key: "contractor", header: "Contractor", hideOnMobile: true, render: (r: MarketplaceRequest) => r.contractor_name ?? "—" }]
                : []),
              { key: "status", header: "Status", render: (r) => <StatusPill status={r.status} /> },
              { key: "date", header: "Date", hideOnMobile: true, render: (r) => formatDate(r.created_at) },
            ]}
            data={visibleRequests}
            total={isPartner ? visibleRequests.length : total}
            page={page}
            pageSize={pageSize}
            onPageChange={setPage}
            loading={loading}
            rowKey={(r) => r.id}
            onRowClick={openDetail}
          />
        )}
      </div>

      {/* New request modal */}
      <Modal open={showNewModal} onClose={() => setShowNewModal(false)} title="New Marketplace Request">
        <form onSubmit={handleCreateRequest} className="space-y-4">
          <Select
            label="Material *"
            value={form.material_id}
            onChange={(e) => setForm((f) => ({ ...f, material_id: e.target.value, zone_id: "" }))}
            options={[{ value: "", label: "Select material…" }, ...materials.map((m) => ({ value: m.id, label: m.name }))]}
            required
          />
          <Select
            label="Zone / Pull *"
            value={form.zone_id}
            onChange={(e) => setForm((f) => ({ ...f, zone_id: e.target.value }))}
            options={[
              { value: "", label: form.material_id ? "Select zone…" : "Pick a material first" },
              ...zonesForMaterial.map((r) => ({ value: r.zone_id, label: `${r.zone_name} — ${formatCurrency(r.rate)}/${r.unit}` })),
            ]}
            required
          />
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Quantity *</label>
            <input
              type="number"
              step="0.01"
              min="0"
              required
              value={form.quantity}
              onChange={(e) => setForm((f) => ({ ...f, quantity: e.target.value }))}
              placeholder={selectedRate ? `In ${selectedRate.unit}` : "Quantity"}
              className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>
          {selectedRate && form.quantity && (
            <div className="bg-brand-50 border border-brand-100 rounded-lg p-3 flex items-center justify-between text-sm">
              <span className="text-gray-600">
                {form.quantity} {selectedRate.unit} × {formatCurrency(selectedRate.rate)}
              </span>
              <span className="font-bold text-brand-800">{formatCurrency(previewTotal)}</span>
            </div>
          )}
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
            <Button variant="outline" type="button" onClick={() => setShowNewModal(false)}>Cancel</Button>
            <Button type="submit" loading={submitting} disabled={!selectedRate}>Submit Request</Button>
          </div>
        </form>
      </Modal>

      {/* Detail modal */}
      <Modal open={!!selected} onClose={() => setSelected(null)} title={selected?.request_number ?? ""} size="lg">
        {selected && (
          <div className="space-y-5">
            <div className="flex items-center justify-between">
              <StatusPill status={selected.status} />
              <span className="text-xl font-bold text-gray-900">{formatCurrency(selected.total_amount)}</span>
            </div>

            <div className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm">
              <div><span className="text-gray-500">Contractor</span><p className="font-medium text-gray-900">{selected.contractor_name ?? "—"}</p></div>
              <div><span className="text-gray-500">Material</span><p className="font-medium text-gray-900">{selected.material_name ?? "—"}</p></div>
              <div><span className="text-gray-500">Zone</span><p className="font-medium text-gray-900">{selected.zone_name ?? "—"}</p></div>
              <div><span className="text-gray-500">Quantity</span><p className="font-medium text-gray-900">{selected.quantity} {selected.unit}</p></div>
              <div><span className="text-gray-500">Rate</span><p className="font-medium text-gray-900">{formatCurrency(selected.rate_snapshot)}/{selected.unit}</p></div>
              <div><span className="text-gray-500">Submitted</span><p className="font-medium text-gray-900">{formatDate(selected.created_at)}</p></div>
              {selected.reviewed_by_name && (
                <div><span className="text-gray-500">Reviewed by</span><p className="font-medium text-gray-900">{selected.reviewed_by_name}</p></div>
              )}
              {selected.locked_by_name && (
                <div><span className="text-gray-500">Locked by</span><p className="font-medium text-gray-900">{selected.locked_by_name} ({selected.locked_by_type})</p></div>
              )}
              {selected.notes && (
                <div className="col-span-2"><span className="text-gray-500">Notes</span><p className="font-medium text-gray-900">{selected.notes}</p></div>
              )}
              {selected.rejection_reason && (
                <div className="col-span-2"><span className="text-red-500">Rejection reason</span><p className="font-medium text-red-700">{selected.rejection_reason}</p></div>
              )}
            </div>

            {/* Actions */}
            <div className="flex flex-wrap gap-3 pt-1">
              {isAdmin && selected.status === "PENDING_ADMIN" && (
                <>
                  <Button size="sm" loading={acting} icon={<Check className="w-4 h-4" />}
                    onClick={() => runAction(() => marketplaceApi.requests.approve(selected.id), "Request approved")}>
                    Approve
                  </Button>
                  <div className="flex items-center gap-2 flex-1 min-w-[220px]">
                    <input
                      type="text"
                      value={rejectReason}
                      onChange={(e) => setRejectReason(e.target.value)}
                      placeholder="Rejection reason…"
                      className="flex-1 px-3 py-1.5 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-red-400"
                    />
                    <Button size="sm" variant="danger" loading={acting} disabled={!rejectReason.trim()} icon={<XIcon className="w-4 h-4" />}
                      onClick={() => runAction(() => marketplaceApi.requests.reject(selected.id, rejectReason.trim()), "Request rejected")}>
                      Reject
                    </Button>
                  </div>
                </>
              )}
              {isPartner && selected.status === "ADMIN_APPROVED" && (
                <Button size="sm" loading={acting} icon={<Check className="w-4 h-4" />}
                  onClick={() => runAction(() => marketplaceApi.requests.accept(selected.id), "Request accepted and locked to you")}>
                  Accept
                </Button>
              )}
              {selected.status === "LOCKED" && (isAdmin || isPartner) && (
                <Button size="sm" loading={acting} icon={<Check className="w-4 h-4" />}
                  onClick={() => runAction(() => marketplaceApi.requests.fulfill(selected.id), "Marked fulfilled")}>
                  Mark Fulfilled
                </Button>
              )}
              {(isAdmin || (isContractor && selected.status === "PENDING_ADMIN")) &&
                !["FULFILLED", "CANCELLED", "ADMIN_REJECTED"].includes(selected.status) && (
                <Button size="sm" variant="outline" loading={acting}
                  onClick={() => runAction(() => marketplaceApi.requests.cancel(selected.id), "Request cancelled")}>
                  Cancel
                </Button>
              )}
            </div>

            {/* Timeline */}
            <div className="border-t border-gray-100 pt-4">
              <h3 className="text-sm font-semibold text-gray-900 mb-3">Timeline</h3>
              {timelineLoading ? (
                <div className="flex items-center gap-2 text-sm text-gray-400"><Loader2 className="w-4 h-4 animate-spin" /> Loading…</div>
              ) : timeline.length === 0 ? (
                <p className="text-sm text-gray-400">No activity yet.</p>
              ) : (
                <ul className="space-y-3">
                  {timeline.map((entry) => (
                    <li key={entry.id} className="flex gap-3 text-sm">
                      <div className="w-2 h-2 rounded-full bg-brand-500 mt-1.5 flex-shrink-0" />
                      <div>
                        <p className="text-gray-800">
                          <span className="font-medium">{entry.user_name ?? "System"}</span>
                          {" — "}
                          {entry.old_value && entry.new_value
                            ? <>{String(entry.old_value)} → <span className="font-semibold">{String(entry.new_value)}</span></>
                            : entry.action}
                        </p>
                        {entry.description && <p className="text-xs text-gray-500 mt-0.5">{entry.description}</p>}
                        <p className="text-xs text-gray-400 mt-0.5">{formatDate(entry.created_at)}</p>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
