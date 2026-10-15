"use client";

import { useEffect, useState } from "react";
import { Plus, Edit, Truck } from "lucide-react";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import Modal from "@/components/shared/Modal";
import EmptyState from "@/components/shared/EmptyState";
import Input from "@/components/ui/Input";
import { Select } from "@/components/ui/Input";
import DataTable from "@/components/ui/DataTable";
import { dumpersApi, dumperOwnersApi, addasApi, driversApi } from "@/lib/api";
import type { Dumper, DumperOwner, Adda, Driver } from "@/types";
import { dumperStatusColor } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";
import { usePaginatedList } from "@/hooks/usePaginatedList";

const STATUS_OPTIONS = [
  { value: "AVAILABLE", label: "Available" },
  { value: "ASSIGNED", label: "Assigned" },
  { value: "LOADING", label: "Loading" },
  { value: "ON_ROUTE", label: "On Route" },
  { value: "DELIVERED", label: "Delivered" },
  { value: "MAINTENANCE", label: "Maintenance" },
  { value: "INACTIVE", label: "Inactive" },
];

export default function DumpersPage() {
  const { user } = useAuth();
  // Admin, the adda manager (for their adda) and the dumper owner (own dumpers) can add/edit.
  const isAdmin = user?.role === "SUPER_ADMIN" || user?.role === "ADDA_MANAGER" || user?.role === "DUMPER_OWNER";
  const isOwner = user?.role === "DUMPER_OWNER";
  const isAddaManager = user?.role === "ADDA_MANAGER";

  const {
    items: dumpers,
    total,
    page,
    pageSize,
    setPage,
    search,
    setSearch,
    loading,
    reload,
  } = usePaginatedList<Dumper>(dumpersApi.list);

  const [owners, setOwners] = useState<DumperOwner[]>([]);
  const [addas, setAddas] = useState<Adda[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Dumper | null>(null);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    vehicle_number: "", owner_id: "", driver_id: "", adda_id: "",
    capacity_tons: "", vehicle_type: "", model: "",
    registration_number: "", status: "AVAILABLE", current_location: "", notes: "",
  });

  useEffect(() => {
    const empty = { items: [], total: 0, page: 1, page_size: 100 };
    Promise.all([
      dumperOwnersApi.list({ page: 1, page_size: 100 }).catch(() => empty),
      addasApi.list({ page: 1, page_size: 100 }).catch(() => empty),
      driversApi.list({ page: 1, page_size: 100 }).catch(() => empty),
    ]).then(([o, a, d]) => {
      setOwners(o.items);
      setAddas(a.items);
      setDrivers(d.items);
    });
  }, []);

  function openCreate() {
    setEditing(null);
    setForm({ vehicle_number: "", owner_id: "", driver_id: "", adda_id: "", capacity_tons: "", vehicle_type: "", model: "", registration_number: "", status: "AVAILABLE", current_location: "", notes: "" });
    setModalOpen(true);
  }

  function openEdit(d: Dumper) {
    setEditing(d);
    setForm({
      vehicle_number: d.vehicle_number,
      owner_id: d.owner_id,
      driver_id: d.driver_id ?? "",
      adda_id: d.adda_id ?? "",
      capacity_tons: d.capacity_tons?.toString() ?? "",
      vehicle_type: d.vehicle_type ?? "",
      model: d.model ?? "",
      registration_number: d.registration_number ?? "",
      status: d.status,
      current_location: d.current_location ?? "",
      notes: d.notes ?? "",
    });
    setModalOpen(true);
  }

  async function handleSave() {
    setSaving(true);
    try {
      const payload = {
        ...form,
        capacity_tons: form.capacity_tons ? parseFloat(form.capacity_tons) : undefined,
        owner_id: (isOwner ? user?.profile?.id : form.owner_id) || undefined,
        driver_id: form.driver_id || undefined,
        adda_id: form.adda_id || undefined,
      };
      if (editing) await dumpersApi.update(editing.id, payload as Partial<Dumper>);
      else await dumpersApi.create(payload as Partial<Dumper>);
      setModalOpen(false);
      reload();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex-1">
      <Header
        title="Dumpers"
        subtitle={`${total} vehicles`}
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search by vehicle number…"
        actions={isAdmin && <Button icon={<Plus className="w-4 h-4" />} onClick={openCreate}>Add Dumper</Button>}
      />
      <div className="p-6">
        {!loading && dumpers.length === 0 && !search ? (
          <EmptyState title="No dumpers found" icon={<Truck className="w-12 h-12" />} action={isAdmin && <Button onClick={openCreate} icon={<Plus className="w-4 h-4" />}>Add Dumper</Button>} />
        ) : (
          <DataTable
            columns={[
              { key: "vehicle", header: "Vehicle #", render: (d) => <span className="font-mono font-bold text-brand-700">{d.vehicle_number}</span> },
              { key: "owner", header: "Owner", hideOnMobile: true, render: (d) => d.owner_name ?? owners.find((o) => o.id === d.owner_id)?.name ?? "—" },
              { key: "adda", header: "Adda", hideOnMobile: true, render: (d) => addas.find((a) => a.id === d.adda_id)?.name ?? "—" },
              { key: "type", header: "Type / Model", hideOnMobile: true, render: (d) => [d.vehicle_type, d.model].filter(Boolean).join(" / ") || "—" },
              { key: "capacity", header: "Capacity", render: (d) => (d.capacity_tons ? `${d.capacity_tons}t` : "—") },
              { key: "status", header: "Status", render: (d) => <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${dumperStatusColor(d.status)}`}>{d.status}</span> },
              ...(isAdmin ? [{
                key: "actions",
                header: "Actions",
                render: (d: Dumper) => (
                  <button type="button" onClick={(e) => { e.stopPropagation(); openEdit(d); }} className="p-1.5 text-gray-400 hover:text-brand-600 rounded">
                    <Edit className="w-3.5 h-3.5" />
                  </button>
                ),
              }] : []),
            ]}
            data={dumpers}
            total={total}
            page={page}
            pageSize={pageSize}
            onPageChange={setPage}
            loading={loading}
            rowKey={(d) => d.id}
          />
        )}
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? "Edit Dumper" : "Add Dumper"} size="lg"
        footer={<><Button variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button><Button onClick={handleSave} loading={saving}>{editing ? "Update" : "Add"} Dumper</Button></>}>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Input label="Vehicle Number" required maxLength={20} pattern="[A-Za-z0-9][A-Za-z0-9 \-]{1,19}" title="Letters, numbers and dashes, like LES-1234" value={form.vehicle_number} onChange={(e) => setForm({ ...form, vehicle_number: e.target.value })} hint="e.g. 611 TAA" />
          {!isOwner && (
            <Select label="Owner" required value={form.owner_id} onChange={(e) => setForm({ ...form, owner_id: e.target.value })} placeholder="Select owner" options={owners.map((o) => ({ value: o.id, label: o.name }))} />
          )}
          {!isAddaManager && (
            <Select label="Adda" value={form.adda_id} onChange={(e) => setForm({ ...form, adda_id: e.target.value })} placeholder="Select adda" options={addas.map((a) => ({ value: a.id, label: a.name }))} />
          )}
          <Select label="Driver" value={form.driver_id} onChange={(e) => setForm({ ...form, driver_id: e.target.value })} placeholder="No driver assigned"
            options={drivers.filter((d) => !(isOwner ? user?.profile?.id : form.owner_id) || d.owner_id === (isOwner ? user?.profile?.id : form.owner_id)).map((d) => ({ value: d.id, label: d.name }))} />
          <Input label="Vehicle Type" value={form.vehicle_type} onChange={(e) => setForm({ ...form, vehicle_type: e.target.value })} />
          <Input label="Model" value={form.model} onChange={(e) => setForm({ ...form, model: e.target.value })} />
          <Input label="Capacity (tons)" type="number" value={form.capacity_tons} onChange={(e) => setForm({ ...form, capacity_tons: e.target.value })} />
          <Input label="Registration Number" value={form.registration_number} onChange={(e) => setForm({ ...form, registration_number: e.target.value })} />
          <Select label="Status" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })} options={STATUS_OPTIONS} />
          <Input label="Current Location" value={form.current_location} onChange={(e) => setForm({ ...form, current_location: e.target.value })} />
        </div>
      </Modal>
    </div>
  );
}
