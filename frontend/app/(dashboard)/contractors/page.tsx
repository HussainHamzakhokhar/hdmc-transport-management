"use client";

import { Plus, Edit, Trash2, Building2 } from "lucide-react";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import Modal from "@/components/shared/Modal";
import EmptyState from "@/components/shared/EmptyState";
import Input from "@/components/ui/Input";
import { Select } from "@/components/ui/Input";
import DataTable from "@/components/ui/DataTable";
import { contractorsApi } from "@/lib/api";
import type { Contractor } from "@/types";
import { useAuth } from "@/contexts/AuthContext";
import { usePaginatedList } from "@/hooks/usePaginatedList";
import { useState } from "react";
import { NAME_PROPS, PHONE_PROPS } from "@/lib/validation";

export default function ContractorsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "SUPER_ADMIN";
  const {
    items: contractors,
    total,
    page,
    pageSize,
    setPage,
    search,
    setSearch,
    loading,
    reload,
  } = usePaginatedList<Contractor>(contractorsApi.list);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Contractor | null>(null);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    name: "", contact_person: "", phone: "", email: "",
    address: "", ntn: "", status: "ACTIVE", notes: "",
  });

  function openCreate() {
    setEditing(null);
    setForm({ name: "", contact_person: "", phone: "", email: "", address: "", ntn: "", status: "ACTIVE", notes: "" });
    setModalOpen(true);
  }

  function openEdit(c: Contractor) {
    setEditing(c);
    setForm({
      name: c.name, contact_person: c.contact_person ?? "",
      phone: c.phone ?? "", email: c.email ?? "",
      address: c.address ?? "", ntn: c.ntn ?? "",
      status: c.status, notes: c.notes ?? "",
    });
    setModalOpen(true);
  }

  async function handleSave() {
    setSaving(true);
    try {
      if (editing) await contractorsApi.update(editing.id, form as Partial<import("@/types").Contractor>);
      else await contractorsApi.create(form as Partial<import("@/types").Contractor>);
      setModalOpen(false);
      reload();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(c: Contractor) {
    if (!confirm(`Delete contractor "${c.name}"? This cannot be undone.`)) return;
    try {
      await contractorsApi.delete(c.id);
      reload();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : "Delete failed");
    }
  }

  return (
    <div className="flex-1">
      <Header
        title="Contractors"
        subtitle={`${total} total`}
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search contractors…"
        actions={
          isAdmin && (
            <Button icon={<Plus className="w-4 h-4" />} onClick={openCreate}>
              Add Contractor
            </Button>
          )
        }
      />

      <div className="p-6">
        {!loading && contractors.length === 0 && !search ? (
          <EmptyState
            title="No contractors found"
            description="Add your first contractor to get started."
            icon={<Building2 className="w-12 h-12" />}
            action={isAdmin && <Button onClick={openCreate} icon={<Plus className="w-4 h-4" />}>Add Contractor</Button>}
          />
        ) : (
          <DataTable
            columns={[
              { key: "name", header: "Name", render: (c) => <span className="font-semibold">{c.name}</span> },
              { key: "contact", header: "Contact", hideOnMobile: true, render: (c) => c.contact_person ?? "—" },
              { key: "phone", header: "Phone", render: (c) => c.phone ?? "—" },
              { key: "email", header: "Email", hideOnMobile: true, render: (c) => c.email ?? "—" },
              { key: "ntn", header: "NTN", hideOnMobile: true, render: (c) => <span className="font-mono text-xs">{c.ntn ?? "—"}</span> },
              {
                key: "status",
                header: "Status",
                render: (c) => (
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${c.status === "ACTIVE" ? "bg-green-100 text-green-700" : "bg-gray-100 text-gray-600"}`}>
                    {c.status}
                  </span>
                ),
              },
              ...(isAdmin
                ? [{
                    key: "actions",
                    header: "Actions",
                    render: (c: Contractor) => (
                      <div className="flex gap-2">
                        <button type="button" onClick={(e) => { e.stopPropagation(); openEdit(c); }} className="p-1.5 text-gray-400 hover:text-brand-600 rounded">
                          <Edit className="w-3.5 h-3.5" />
                        </button>
                        <button type="button" onClick={(e) => { e.stopPropagation(); handleDelete(c); }} className="p-1.5 text-gray-400 hover:text-red-600 rounded">
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    ),
                  }]
                : []),
            ]}
            data={contractors}
            total={total}
            page={page}
            pageSize={pageSize}
            onPageChange={setPage}
            loading={loading}
            rowKey={(c) => c.id}
          />
        )}
      </div>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? "Edit Contractor" : "New Contractor"}
        size="lg"
        footer={
          <>
            <Button variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button onClick={handleSave} loading={saving}>
              {editing ? "Update" : "Create"} Contractor
            </Button>
          </>
        }
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Input label="Company Name" required {...NAME_PROPS} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Contact Person" value={form.contact_person} onChange={(e) => setForm({ ...form, contact_person: e.target.value })} />
          <Input label="Phone" {...PHONE_PROPS} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          <Input label="Email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <Input label="NTN Number" value={form.ntn} onChange={(e) => setForm({ ...form, ntn: e.target.value })} />
          <Select label="Status" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })} options={[{ value: "ACTIVE", label: "Active" }, { value: "INACTIVE", label: "Inactive" }]} />
          <div className="sm:col-span-2">
            <Input label="Address" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-sm font-medium text-gray-700 mb-1">Notes</label>
            <textarea value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} rows={2} className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 resize-none" />
          </div>
        </div>
      </Modal>
    </div>
  );
}
