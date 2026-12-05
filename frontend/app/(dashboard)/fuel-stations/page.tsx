"use client";

import { useState } from "react";
import { toast } from "sonner";
import { Plus, Edit, Fuel } from "lucide-react";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import Modal from "@/components/shared/Modal";
import DataTable from "@/components/ui/DataTable";
import Pill from "@/components/shared/Pill";
import { fuelStationsApi } from "@/lib/api";
import type { FuelStation } from "@/types";
import { usePaginatedList } from "@/hooks/usePaginatedList";
import { NAME_PROPS, PHONE_PROPS } from "@/lib/validation";

const BLANK = { name: "", location: "", contact_person: "", phone: "", email: "", notes: "", is_active: true };

/** Diesel / petrol pumps Jeevay Rana Brothers sends dumpers to (admin). */
export default function FuelStationsPage() {
  const { items, total, page, pageSize, setPage, search, setSearch, loading, reload } =
    usePaginatedList<FuelStation>(fuelStationsApi.list);
  const [editing, setEditing] = useState<FuelStation | null>(null);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(BLANK);
  const [saving, setSaving] = useState(false);

  function openForm(s?: FuelStation) {
    setEditing(s ?? null);
    setForm(s ? {
      name: s.name, location: s.location ?? "", contact_person: s.contact_person ?? "", phone: s.phone ?? "",
      email: s.email ?? "", notes: s.notes ?? "", is_active: s.is_active,
    } : BLANK);
    setOpen(true);
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = { ...form, email: form.email || undefined };
      if (editing) await fuelStationsApi.update(editing.id, payload);
      else await fuelStationsApi.create(payload);
      toast.success(editing ? "Station updated" : "Station added");
      setOpen(false);
      reload();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  const set = (k: keyof typeof BLANK) => (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [k]: e.target.value }));

  return (
    <div className="flex-1">
      <Header title="Fuel Stations" subtitle={`${total} pump(s)`} search={search} onSearchChange={setSearch}
        actions={<Button icon={<Plus className="w-4 h-4" />} onClick={() => openForm()}>Add Station</Button>} />
      <div className="p-4 sm:p-6">
        <DataTable
          columns={[
            { key: "name", header: "Station", render: (s) => <div className="flex items-center gap-2"><Fuel className="w-4 h-4 text-orange-500" /><span className="font-medium">{s.name}</span></div> },
            { key: "location", header: "Location", hideOnMobile: true, render: (s) => s.location ?? "—" },
            { key: "contact", header: "Contact", hideOnMobile: true, render: (s) => `${s.contact_person ?? ""}${s.phone ? ` · ${s.phone}` : ""}` || "—" },
            { key: "login", header: "Login", render: (s) => (s.user_id ? <Pill status="ACTIVE" label="Linked" /> : <span className="text-xs text-gray-400">Not linked</span>) },
            { key: "status", header: "Status", render: (s) => <Pill status={s.is_active ? "ACTIVE" : "SUSPENDED"} label={s.is_active ? "Active" : "Inactive"} /> },
            { key: "edit", header: "", render: (s) => <button type="button" onClick={(e) => { e.stopPropagation(); openForm(s); }} className="p-1 text-gray-400 hover:text-brand-600"><Edit className="w-4 h-4" /></button> },
          ]}
          data={items}
          total={total}
          page={page}
          pageSize={pageSize}
          onPageChange={setPage}
          loading={loading}
          rowKey={(s) => s.id}
          emptyMessage="No fuel stations yet"
        />
        <p className="text-xs text-gray-500 mt-3">A pump owner who signs up as &quot;Fuel Provider&quot; is linked to a station from Access Requests.</p>
      </div>
      <Modal open={open} onClose={() => setOpen(false)} title={editing ? `Edit ${editing.name}` : "Add Fuel Station"}>
        <form onSubmit={save} className="space-y-3">
          <Input label="Name" required {...NAME_PROPS} value={form.name} onChange={set("name")} />
          <Input label="Location" value={form.location} onChange={set("location")} />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Contact person" value={form.contact_person} onChange={set("contact_person")} />
            <Input label="Phone" {...PHONE_PROPS} value={form.phone} onChange={set("phone")} />
          </div>
          <Input label="Email" type="email" value={form.email} onChange={set("email")} />
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.is_active} onChange={(e) => setForm((f) => ({ ...f, is_active: e.target.checked }))} /> Active
          </label>
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="outline" type="button" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>Save</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
