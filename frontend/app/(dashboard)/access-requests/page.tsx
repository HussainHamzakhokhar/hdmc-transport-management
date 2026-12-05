"use client";

import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { UserPlus, Check, X, Link2 } from "lucide-react";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import Input, { Select } from "@/components/ui/Input";
import Modal from "@/components/shared/Modal";
import DataTable from "@/components/ui/DataTable";
import Pill from "@/components/shared/Pill";
import {
  addasApi, contractorsApi, driversApi, dumperOwnersApi, fuelStationsApi, suppliersApi, usersApi,
  type ApproveUserInput,
} from "@/lib/api";
import type { Adda, Contractor, Driver, DumperOwner, FuelStation, MaterialSupplier, User, UserRole } from "@/types";
import { ROLE_LABELS } from "@/types";
import { formatDate } from "@/lib/utils";
import { usePaginatedList } from "@/hooks/usePaginatedList";
import { useAuth } from "@/contexts/AuthContext";
import { NAME_PROPS } from "@/lib/validation";

const ALL = { page: 1, page_size: 100 };
const ROLES = Object.keys(ROLE_LABELS) as UserRole[];
type Tab = "PENDING" | "REJECTED" | "ALL";

const SUPPLIER_TYPES = [
  { value: "CRUSH_PLANT", label: "Crush plant" },
  { value: "SAND_SUPPLIER", label: "Sand supplier / sand tuck" },
  { value: "BOULDER_SUPPLIER", label: "Boulder / stone" },
  { value: "BRICK_PLANT", label: "Brick plant" },
  { value: "SOIL_SUPPLIER", label: "Soil" },
  { value: "OTHER", label: "Other" },
];

export default function AccessRequestsPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState<Tab>("PENDING");
  const params = useMemo(() => ({ approval_status: tab === "ALL" ? undefined : tab }), [tab]);
  const { items, total, page, pageSize, setPage, search, setSearch, loading, reload } =
    usePaginatedList<User>(usersApi.list, params);

  const [target, setTarget] = useState<User | null>(null);
  const [form, setForm] = useState<{ role: UserRole; mode: "existing" | "new"; entity: string; owner: string; new_name: string; new_location: string; supplier_type: string }>({
    role: "CONTRACTOR", mode: "new", entity: "", owner: "", new_name: "", new_location: "", supplier_type: "CRUSH_PLANT",
  });
  const [saving, setSaving] = useState(false);
  const [lists, setLists] = useState<{
    addas: Adda[]; owners: DumperOwner[]; drivers: Driver[]; suppliers: MaterialSupplier[]; stations: FuelStation[]; contractors: Contractor[];
  }>({ addas: [], owners: [], drivers: [], suppliers: [], stations: [], contractors: [] });

  useEffect(() => {
    Promise.all([
      addasApi.list(ALL), dumperOwnersApi.list(ALL), driversApi.list(ALL), suppliersApi.list(ALL),
      fuelStationsApi.list(ALL), contractorsApi.list(ALL),
    ]).then(([a, o, d, s, f, c]) => setLists({
      addas: a.items, owners: o.items, drivers: d.items, suppliers: s.items, stations: f.items, contractors: c.items,
    })).catch(() => {});
  }, []);

  function openApprove(u: User) {
    const role = (u.requested_role ?? u.role) as UserRole;
    setTarget(u);
    setForm({
      role, mode: role === "ADDA_MANAGER" && lists.addas.length ? "existing" : "new", entity: "", owner: "",
      new_name: u.organization_name ?? u.full_name, new_location: "", supplier_type: "CRUSH_PLANT",
    });
  }

  const existingOptions = (() => {
    switch (form.role) {
      case "CONTRACTOR": return lists.contractors.map((x) => ({ value: x.id, label: x.name + (x.user_id ? " (linked)" : "") }));
      case "ADDA_MANAGER": return lists.addas.map((x) => ({ value: x.id, label: `${x.name}${x.location ? ` · ${x.location}` : ""}` }));
      case "DUMPER_OWNER": return lists.owners.map((x) => ({ value: x.id, label: x.name + (x.user_id ? " (linked)" : "") }));
      case "DRIVER": return lists.drivers.map((x) => ({ value: x.id, label: `${x.name} · ${x.owner_name ?? ""}` }));
      case "MATERIAL_PROVIDER": return lists.suppliers.map((x) => ({ value: x.id, label: x.name + (x.user_id ? " (linked)" : "") }));
      case "FUEL_PROVIDER": return lists.stations.map((x) => ({ value: x.id, label: x.name + (x.user_id ? " (linked)" : "") }));
      default: return [];
    }
  })();

  const entityWord: Record<UserRole, string> = {
    SUPER_ADMIN: "", CONTRACTOR: "contractor record", ADDA_MANAGER: "Adda", DUMPER_OWNER: "dumper owner record",
    DRIVER: "driver record", MATERIAL_PROVIDER: "material source", FUEL_PROVIDER: "fuel station",
  };

  async function approve() {
    if (!target) return;
    const body: ApproveUserInput = { role: form.role };
    if (form.role !== "SUPER_ADMIN") {
      if (form.mode === "existing") {
        if (!form.entity) { toast.error(`Choose the ${entityWord[form.role]}`); return; }
        const key = ({
          CONTRACTOR: "contractor_id", ADDA_MANAGER: "adda_id", DUMPER_OWNER: "dumper_owner_id", DRIVER: "driver_id",
          MATERIAL_PROVIDER: "supplier_id", FUEL_PROVIDER: "fuel_station_id",
        } as const)[form.role as Exclude<UserRole, "SUPER_ADMIN">];
        (body as Record<string, unknown>)[key] = form.entity;
      } else {
        body.create_new = true;
        body.new_name = form.new_name || undefined;
        body.new_location = form.new_location || undefined;
        if (form.role === "MATERIAL_PROVIDER") body.supplier_type = form.supplier_type;
        if (form.role === "DRIVER") {
          if (!form.owner) { toast.error("Choose the dumper owner this driver works for"); return; }
          body.dumper_owner_id = form.owner;
        }
      }
    } else if (!confirm(`Give ${target.full_name} full Jeevay Rana Brothers administrator access?`)) {
      return;
    }
    setSaving(true);
    try {
      await usersApi.approve(target.id, body);
      toast.success(`${target.full_name} approved as ${ROLE_LABELS[form.role]}`);
      setTarget(null);
      reload();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Approval failed");
    } finally {
      setSaving(false);
    }
  }

  async function reject(u: User) {
    const reason = prompt(`Reason for rejecting ${u.full_name}?`);
    if (!reason) return;
    try {
      await usersApi.reject(u.id, reason);
      toast.success("Request rejected");
      reload();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Reject failed");
    }
  }

  async function toggleActive(u: User) {
    try {
      await usersApi.update(u.id, { is_active: !u.is_active });
      toast.success(u.is_active ? "Account deactivated" : "Account activated");
      reload();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Update failed");
    }
  }

  return (
    <div className="flex-1">
      <Header title="Access Requests & Users" subtitle={`${total} ${tab === "ALL" ? "user(s)" : "request(s)"}`} search={search} onSearchChange={setSearch} searchPlaceholder="Search name, email, organisation…" />
      <div className="p-4 sm:p-6 space-y-4">
        <div className="flex gap-2">
          {(["PENDING", "REJECTED", "ALL"] as Tab[]).map((t) => (
            <button key={t} type="button" onClick={() => { setTab(t); setPage(1); }}
              className={`px-3 py-1.5 text-sm rounded-lg border ${tab === t ? "bg-brand-700 text-white border-brand-700" : "bg-white text-gray-700 border-gray-300"}`}>
              {t === "PENDING" ? "Pending" : t === "REJECTED" ? "Rejected" : "All users"}
            </button>
          ))}
        </div>
        <p className="text-xs text-gray-500">
          Signing up (with email or Google) never grants access by itself. Approving confirms the role and links the login to the
          Adda, owner, pump or material source it acts for.
        </p>

        <DataTable
          columns={[
            {
              key: "name", header: "Person",
              render: (u) => (
                <div>
                  <p className="font-medium text-gray-900">{u.full_name}</p>
                  <p className="text-xs text-gray-500">{u.email}{u.phone ? ` · ${u.phone}` : ""}</p>
                  <p className={`text-xs font-medium ${u.email_verified_at ? "text-emerald-700" : "text-amber-600"}`}>
                    {u.email_verified_at ? "✓ Email verified" : "Email not verified yet"}
                  </p>
                </div>
              ),
            },
            {
              key: "role", header: tab === "ALL" ? "Role" : "Requested",
              render: (u) => <span className="text-sm">{ROLE_LABELS[(tab === "ALL" ? u.role : u.requested_role ?? u.role) as UserRole]}</span>,
            },
            {
              key: "org", header: tab === "ALL" ? "Linked to" : "Organisation / details", hideOnMobile: true,
              render: (u) => tab === "ALL"
                ? <span className="text-sm">{u.profile?.name ?? (u.role === "SUPER_ADMIN" ? "Jeevay Rana Brothers" : <span className="text-amber-700">Not linked</span>)}</span>
                : (
                  <div className="text-xs text-gray-600">
                    <p className="font-medium text-gray-800">{u.organization_name ?? "—"}</p>
                    {u.request_details && <p>{u.request_details}</p>}
                    {u.rejection_reason && <p className="text-red-600">Rejected: {u.rejection_reason}</p>}
                  </div>
                ),
            },
            { key: "date", header: "Since", hideOnMobile: true, render: (u) => formatDate(u.created_at) },
            {
              key: "status", header: "Status",
              render: (u) => <Pill status={u.approval_status === "APPROVED" ? (u.is_active ? "ACTIVE" : "SUSPENDED") : (u.approval_status ?? "PENDING")}
                label={u.approval_status === "APPROVED" ? (u.is_active ? "Active" : "Deactivated") : undefined} />,
            },
            {
              key: "actions", header: "",
              render: (u) => (
                <div className="flex flex-wrap gap-1" onClick={(e) => e.stopPropagation()}>
                  {u.approval_status !== "APPROVED" ? (
                    <>
                      <Button size="sm" icon={<Check className="w-4 h-4" />} onClick={() => openApprove(u)}>Approve</Button>
                      {u.approval_status === "PENDING" && (
                        <Button size="sm" variant="outline" icon={<X className="w-4 h-4" />} onClick={() => reject(u)}>Reject</Button>
                      )}
                    </>
                  ) : (
                    <>
                      <Button size="sm" variant="outline" icon={<Link2 className="w-4 h-4" />} onClick={() => openApprove(u)}>Role / Link</Button>
                      {u.id !== user?.id && (
                        <Button size="sm" variant="ghost" onClick={() => toggleActive(u)}>{u.is_active ? "Deactivate" : "Activate"}</Button>
                      )}
                    </>
                  )}
                </div>
              ),
            },
          ]}
          data={items}
          total={total}
          page={page}
          pageSize={pageSize}
          onPageChange={setPage}
          loading={loading}
          rowKey={(u) => u.id}
          emptyMessage={tab === "PENDING" ? "No pending requests" : "Nothing here"}
        />
      </div>

      <Modal open={!!target} onClose={() => setTarget(null)} title={target ? `Approve ${target.full_name}` : ""} size="lg">
        {target && (
          <div className="space-y-4">
            <div className="bg-gray-50 rounded-lg p-3 text-sm">
              <p>{target.email}{target.phone ? ` · ${target.phone}` : ""}</p>
              {target.requested_role && <p className="text-gray-600">Asked to join as <strong>{ROLE_LABELS[target.requested_role]}</strong>{target.organization_name ? ` — ${target.organization_name}` : ""}</p>}
              {target.request_details && <p className="text-gray-600">{target.request_details}</p>}
            </div>
            <Select label="Role" value={form.role} onChange={(e) => setForm((f) => ({ ...f, role: e.target.value as UserRole, entity: "" }))}
              options={ROLES.map((r) => ({ value: r, label: ROLE_LABELS[r] }))} />
            {form.role === "SUPER_ADMIN" ? (
              <p className="text-sm text-red-700 bg-red-50 rounded-lg p-3">This gives full access to every contract, payment and user. Only grant it to Jeevay Rana Brothers staff.</p>
            ) : (
              <>
                <div className="flex gap-4 text-sm">
                  <label className="flex items-center gap-2"><input type="radio" checked={form.mode === "existing"} onChange={() => setForm((f) => ({ ...f, mode: "existing" }))} /> Link to an existing {entityWord[form.role]}</label>
                  <label className="flex items-center gap-2"><input type="radio" checked={form.mode === "new"} onChange={() => setForm((f) => ({ ...f, mode: "new" }))} /> Create a new one</label>
                </div>
                {form.mode === "existing" ? (
                  <Select label={`Existing ${entityWord[form.role]}`} value={form.entity} onChange={(e) => setForm((f) => ({ ...f, entity: e.target.value }))}
                    options={[{ value: "", label: "Select…" }, ...existingOptions]} />
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {form.role !== "DRIVER" && (
                      <Input label="Name" {...NAME_PROPS} value={form.new_name} onChange={(e) => setForm((f) => ({ ...f, new_name: e.target.value }))} />
                    )}
                    {(form.role === "ADDA_MANAGER" || form.role === "MATERIAL_PROVIDER" || form.role === "FUEL_PROVIDER") && (
                      <Input label="Location / city" value={form.new_location} onChange={(e) => setForm((f) => ({ ...f, new_location: e.target.value }))} />
                    )}
                    {form.role === "MATERIAL_PROVIDER" && (
                      <Select label="Source type" value={form.supplier_type} onChange={(e) => setForm((f) => ({ ...f, supplier_type: e.target.value }))} options={SUPPLIER_TYPES} />
                    )}
                    {form.role === "DRIVER" && (
                      <Select label="Works for (dumper owner)" value={form.owner} onChange={(e) => setForm((f) => ({ ...f, owner: e.target.value }))}
                        options={[{ value: "", label: "Select owner…" }, ...lists.owners.map((o) => ({ value: o.id, label: o.name }))]} />
                    )}
                  </div>
                )}
              </>
            )}
            <div className="flex justify-end gap-3">
              <Button variant="outline" onClick={() => setTarget(null)}>Cancel</Button>
              <Button loading={saving} icon={<UserPlus className="w-4 h-4" />} onClick={approve}>
                {target.approval_status === "APPROVED" ? "Save" : "Approve & Activate"}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
