'use client';

import { useMemo, useState } from 'react';
import { useAuth } from '@/contexts/AuthContext';
import { dumperOwnersApi } from '@/lib/api';
import { DumperOwner, UserRole } from '@/types';
import { formatDate } from '@/lib/utils';
import Header from '@/components/layout/Header';
import Button from '@/components/ui/Button';
import Input, { Select } from '@/components/ui/Input';
import Modal from '@/components/shared/Modal';
import EmptyState from '@/components/shared/EmptyState';
import DataTable from '@/components/ui/DataTable';
import { Plus, Edit, Trash2, User, Phone, CreditCard, Truck } from 'lucide-react';
import { toast } from 'sonner';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { CNIC_PROPS, NAME_PROPS, PHONE_PROPS } from "@/lib/validation";

const STATUS_OPTIONS = [
  { value: '', label: 'All Status' },
  { value: 'ACTIVE', label: 'Active' },
  { value: 'INACTIVE', label: 'Inactive' },
  { value: 'SUSPENDED', label: 'Suspended' },
];

const BLANK_FORM = {
  name: '',
  cnic: '',
  phone: '',
  address: '',
  status: 'ACTIVE',
  notes: '',
};

export default function DumperOwnersPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === UserRole.SUPER_ADMIN;

  const [statusFilter, setStatusFilter] = useState('');
  const extraParams = useMemo(
    () => ({ status: statusFilter || undefined }),
    [statusFilter]
  );
  const {
    items: owners,
    total,
    page,
    pageSize,
    setPage,
    search,
    setSearch,
    loading,
    reload,
  } = usePaginatedList<DumperOwner>(dumperOwnersApi.list, extraParams);

  const [showModal, setShowModal] = useState(false);
  const [editing, setEditing] = useState<DumperOwner | null>(null);
  const [form, setForm] = useState(BLANK_FORM);
  const [saving, setSaving] = useState(false);

  const openCreate = () => {
    setEditing(null);
    setForm(BLANK_FORM);
    setShowModal(true);
  };

  const openEdit = (owner: DumperOwner) => {
    setEditing(owner);
    setForm({
      name: owner.name,
      cnic: owner.cnic || '',
      phone: owner.phone || '',
      address: owner.address || '',
      status: owner.status,
      notes: owner.notes || '',
    });
    setShowModal(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (editing) {
        await dumperOwnersApi.update(editing.id, form as Partial<DumperOwner>);
        toast.success('Dumper owner updated');
      } else {
        await dumperOwnersApi.create(form as Partial<DumperOwner>);
        toast.success('Dumper owner created');
      }
      setShowModal(false);
      reload();
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Save failed';
      toast.error(message);
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (owner: DumperOwner) => {
    if (!confirm(`Delete "${owner.name}"? This cannot be undone.`)) return;
    try {
      await dumperOwnersApi.delete(owner.id);
      toast.success('Dumper owner deleted');
      reload();
    } catch {
      toast.error('Delete failed');
    }
  };

  const statusBadge = (status: string) => {
    const colors: Record<string, string> = {
      ACTIVE: 'bg-green-100 text-green-800',
      INACTIVE: 'bg-gray-100 text-gray-600',
      SUSPENDED: 'bg-red-100 text-red-800',
    };
    return (
      <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${colors[status] || 'bg-gray-100 text-gray-600'}`}>
        {status}
      </span>
    );
  };

  return (
    <div className="flex-1">
      <Header
        title="Dumper Owners"
        subtitle={`${total} total`}
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search by name, CNIC, phone..."
        actions={
          isAdmin && (
            <Button onClick={openCreate} icon={<Plus className="w-4 h-4" />}>
              Add Owner
            </Button>
          )
        }
      />

      <div className="p-6">
        {!loading && owners.length === 0 && !search && !statusFilter ? (
          <EmptyState title="No dumper owners found" description="Add an owner to get started" icon={<User className="w-8 h-8" />} />
        ) : (
          <DataTable
            columns={[
              {
                key: 'owner',
                header: 'Owner',
                render: (owner) => (
                  <div className="flex items-center gap-2">
                    <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center">
                      <User className="w-4 h-4 text-brand-700" />
                    </div>
                    <div>
                      <div className="font-medium text-gray-900">{owner.name}</div>
                      {owner.address && <div className="text-xs text-gray-500 truncate max-w-[160px]">{owner.address}</div>}
                    </div>
                  </div>
                ),
              },
              { key: 'cnic', header: 'CNIC', hideOnMobile: true, render: (owner) => <span className="font-mono text-xs">{owner.cnic || '—'}</span> },
              { key: 'phone', header: 'Phone', render: (owner) => owner.phone ?? '—' },
              { key: 'status', header: 'Status', render: (owner) => statusBadge(owner.status) },
              ...(isAdmin
                ? [{
                    key: 'actions',
                    header: 'Actions',
                    render: (owner: DumperOwner) => (
                      <div className="flex items-center gap-2">
                        <button type="button" onClick={(e) => { e.stopPropagation(); openEdit(owner); }} className="p-1 text-gray-400 hover:text-brand-600 rounded">
                          <Edit className="w-4 h-4" />
                        </button>
                        <button type="button" onClick={(e) => { e.stopPropagation(); handleDelete(owner); }} className="p-1 text-gray-400 hover:text-red-600 rounded">
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    ),
                  }]
                : []),
            ]}
            data={owners}
            total={total}
            page={page}
            pageSize={pageSize}
            onPageChange={setPage}
            loading={loading}
            rowKey={(owner) => owner.id}
            toolbar={
              <select
                value={statusFilter}
                onChange={e => setStatusFilter(e.target.value)}
                className="px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                {STATUS_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select>
            }
          />
        )}
      </div>

      <Modal
        open={showModal}
        onClose={() => setShowModal(false)}
        title={editing ? 'Edit Dumper Owner' : 'Add Dumper Owner'}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <Input
            label="Full Name *"
            {...NAME_PROPS}
            value={form.name}
            onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
            required
            placeholder="e.g. Muhammad Akram"
          />
          <div className="grid grid-cols-2 gap-4">
            <Input
              label="CNIC"
              value={form.cnic}
              onChange={e => setForm(f => ({ ...f, cnic: e.target.value }))}
              {...CNIC_PROPS}
            />
            <Input
              label="Phone"
              value={form.phone}
              onChange={e => setForm(f => ({ ...f, phone: e.target.value }))}
              {...PHONE_PROPS}
            />
          </div>
          <Input
            label="Address"
            value={form.address}
            onChange={e => setForm(f => ({ ...f, address: e.target.value }))}
            placeholder="City / Area"
          />
          <Select
            label="Status"
            value={form.status}
            onChange={e => setForm(f => ({ ...f, status: e.target.value }))}
            options={[
              { value: 'ACTIVE', label: 'Active' },
              { value: 'INACTIVE', label: 'Inactive' },
              { value: 'SUSPENDED', label: 'Suspended' },
            ]}
          />
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Notes</label>
            <textarea
              value={form.notes}
              onChange={e => setForm(f => ({ ...f, notes: e.target.value }))}
              rows={2}
              className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
              placeholder="Optional internal notes"
            />
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="outline" type="button" onClick={() => setShowModal(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>{editing ? 'Update' : 'Create'}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
