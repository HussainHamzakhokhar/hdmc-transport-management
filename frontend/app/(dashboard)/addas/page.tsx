"use client";

import { useState } from "react";
import { Plus, Edit, MapPin } from "lucide-react";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import Modal from "@/components/shared/Modal";
import EmptyState from "@/components/shared/EmptyState";
import Input from "@/components/ui/Input";
import { Select } from "@/components/ui/Input";
import DataTable from "@/components/ui/DataTable";
import { addasApi } from "@/lib/api";
import type { Adda } from "@/types";
import { useAuth } from "@/contexts/AuthContext";
import { usePaginatedList } from "@/hooks/usePaginatedList";
import { NAME_PROPS, PHONE_PROPS } from "@/lib/validation";

export default function AddasPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "SUPER_ADMIN";

  const {
    items: addas,
    total,
    page,
    pageSize,
    setPage,
    search,
    setSearch,
    loading,
    reload,
  } = usePaginatedList<Adda>(addasApi.list);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Adda | null>(null);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    name: "", location: "", contact_person: "", phone: "", email: "", status: "ACTIVE", notes: "",
  });

  function openCreate() {
    setEditing(null);
    setForm({ name: "", location: "", contact_person: "", phone: "", email: "", status: "ACTIVE", notes: "" });
    setModalOpen(true);
  }

  function openEdit(a: Adda) {
    setEditing(a);
    setForm({
      name: a.name,
      location: a.location ?? "",
      contact_person: a.contact_person ?? "",
      phone: a.phone ?? "",
      email: a.email ?? "",
      status: a.status,
      notes: a.notes ?? "",
    });
    setModalOpen(true);
  }

  async function handleSave() {
    setSaving(true);
    try {
      if (editing) await addasApi.update(editing.id, form as Partial<Adda>);
      else await addasApi.create(form as Partial<Adda>);
      setModalOpen(false);
      reload();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  async function handleDeactivate(a: Adda) {
    if (!confirm(`Deactivate adda "${a.name}"?`)) return;
    try {
      await addasApi.update(a.id, { status: "INACTIVE" });
      reload();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Update failed");
    }
  }

  return (
    <div className="flex-1">
      <Header
        title="Addas"
        subtitle={`${total} dispatch stations`}
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search addas…"
        actions={
          isAdmin && (
            <Button icon={<Plus className="w-4 h-4" />} onClick={openCreate}>Add Adda</Button>
          )
        }
      />
      <div className="p-6">
        {!loading && addas.length === 0 && !search ? (
          <EmptyState
            title="No addas found"
            icon={<MapPin className="w-12 h-12" />}
            action={isAdmin && <Button onClick={openCreate} icon={<Plus className="w-4 h-4" />}>Add Adda</Button>}
          />
        ) : (
          <DataTable
            columns={[
              { key: "name", header: "Name", render: (a) => <span className="font-semibold">{a.name}</span> },
              { key: "location", header: "Location", hideOnMobile: true, render: (a) => a.location ?? "—" },
              { key: "contact", header: "Contact", hideOnMobile: true, render: (a) => a.contact_person ?? "—" },
              { key: "phone", header: "Phone", render: (a) => a.phone ?? "—" },
              {
                key: "status",
                header: "Status",
                render: (a) => (
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${a.status === "ACTIVE" ? "bg-green-100 text-green-700" : "bg-gray-100 text-gray-600"}`}>
                    {a.status}
                  </span>
                ),
              },
              ...(isAdmin
                ? [{
                    key: "actions",
                    header: "Actions",
                    render: (a: Adda) => (
                      <div className="flex gap-2">
                        <button type="button" onClick={(e) => { e.stopPropagation(); openEdit(a); }} className="p-1.5 text-gray-400 hover:text-brand-600 rounded">
                          <Edit className="w-3.5 h-3.5" />
                        </button>
                        {a.status === "ACTIVE" && (
                          <button type="button" onClick={(e) => { e.stopPropagation(); handleDeactivate(a); }} className="p-1.5 text-xs text-red-600 hover:bg-red-50 rounded">
                            Deactivate
                          </button>
                        )}
                      </div>
                    ),
                  }]
                : []),
            ]}
            data={addas}
            total={total}
            page={page}
            pageSize={pageSize}
            onPageChange={setPage}
            loading={loading}
            rowKey={(a) => a.id}
          />
        )}
      </div>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? "Edit Adda" : "New Adda"}
        size="lg"
        footer={
          <>
            <Button variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button onClick={handleSave} loading={saving}>{editing ? "Update" : "Create"} Adda</Button>
          </>
        }
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Input label="Name" required {...NAME_PROPS} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Location" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} />
          <Input label="Contact Person" value={form.contact_person} onChange={(e) => setForm({ ...form, contact_person: e.target.value })} />
          <Input label="Phone" {...PHONE_PROPS} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          <Input label="Email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <Select label="Status" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })} options={[{ value: "ACTIVE", label: "Active" }, { value: "INACTIVE", label: "Inactive" }]} />
          <div className="sm:col-span-2">
            <label className="block text-sm font-medium text-gray-700 mb-1">Notes</label>
            <textarea value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} rows={2} className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 resize-none" />
          </div>
        </div>
      </Modal>
    </div>
  );
}
