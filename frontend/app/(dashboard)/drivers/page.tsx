'use client';

import { useEffect, useMemo, useState } from 'react';
import { useAuth } from '@/contexts/AuthContext';
import { driversApi, dumperOwnersApi } from '@/lib/api';
import { Driver, DumperOwner, UserRole, DriverStatus } from '@/types';
import { formatDate } from '@/lib/utils';
import Header from '@/components/layout/Header';
import Button from '@/components/ui/Button';
import Input, { Select } from '@/components/ui/Input';
import Modal from '@/components/shared/Modal';
import EmptyState from '@/components/shared/EmptyState';
import DataTable from '@/components/ui/DataTable';
import { Plus, Edit, Trash2, UserCheck, Phone, CreditCard } from 'lucide-react';
import { toast } from 'sonner';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { CNIC_PROPS, NAME_PROPS, PHONE_PROPS } from "@/lib/validation";

const BLANK_FORM = {
  name: '',
  cnic: '',
  phone: '',
  license_number: '',
  license_expiry: '',
  owner_id: '',
  status: 'AVAILABLE' as DriverStatus,
  notes: '',
};

export default function DriversPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === UserRole.SUPER_ADMIN;
  const isOwner = user?.role === UserRole.DUMPER_OWNER;
  // Admin, adda managers and dumper owners (for their own drivers) can add/edit.
  const canManage = isAdmin || isOwner || user?.role === UserRole.ADDA_MANAGER;

  const [owners, setOwners] = useState<DumperOwner[]>([]);
  const [ownerFilter, setOwnerFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const extraParams = useMemo(
    () => ({
      owner_id: ownerFilter || undefined,
      status: statusFilter || undefined,
    }),
    [ownerFilter, statusFilter]
  );
  const {
    items: drivers,
    total,
    page,
    pageSize,
    setPage,
    search,
    setSearch,
    loading,
    reload,
  } = usePaginatedList<Driver>(driversApi.list, extraParams);

  const [showModal, setShowModal] = useState(false);
  const [editing, setEditing] = useState<Driver | null>(null);
  const [form, setForm] = useState(BLANK_FORM);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    dumperOwnersApi.list({ status: 'ACTIVE', page: 1, page_size: 100 })
      .then((r) => setOwners(r.items ?? []))
      .catch(() => {});
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm(BLANK_FORM);
    setShowModal(true);
  };

  const openEdit = (driver: Driver) => {
    setEditing(driver);
    setForm({
      name: driver.name,
      cnic: driver.cnic || '',
      phone: driver.phone || '',
      license_number: driver.license_number || '',
      license_expiry: driver.license_expiry?.split('T')[0] || '',
      owner_id: driver.owner_id || '',
      status: driver.status,
      notes: driver.notes || '',
    });
    setShowModal(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload: Partial<Driver> = {
        ...form,
        owner_id: (isOwner ? user?.profile?.id : form.owner_id) || undefined,
        license_expiry: form.license_expiry || undefined,
      };
      if (editing) {
        await driversApi.update(editing.id, payload);
        toast.success('Driver updated');
      } else {
        await driversApi.create(payload);
        toast.success('Driver created');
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

  const handleDelete = async (driver: Driver) => {
    if (!confirm(`Delete driver "${driver.name}"?`)) return;
    try {
      await driversApi.delete(driver.id);
      toast.success('Driver deleted');
      reload();
    } catch {
      toast.error('Delete failed');
    }
  };

  const statusBadge = (status: string) => {
    const colors: Record<string, string> = {
      AVAILABLE: 'bg-green-100 text-green-800',
      ON_TRIP: 'bg-blue-100 text-blue-800',
      INACTIVE: 'bg-gray-100 text-gray-600',
    };
    return (
      <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${colors[status] || 'bg-gray-100 text-gray-600'}`}>
        {status}
      </span>
    );
  };

  return (
    <div className="flex-1">
      <Header
        title="Drivers"
        subtitle={`${total} total`}
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search name, CNIC, license..."
        actions={
          canManage && (
            <Button onClick={openCreate} icon={<Plus className="w-4 h-4" />}>Add Driver</Button>
          )
        }
      />

      <div className="p-6">
        {!loading && drivers.length === 0 && !search && !ownerFilter && !statusFilter ? (
          <EmptyState title="No drivers found" description="Add a driver to get started" icon={<UserCheck className="w-8 h-8" />} />
        ) : (
          <DataTable
            columns={[
              {
                key: 'driver',
                header: 'Driver',
                render: (driver) => (
                  <div className="flex items-center gap-2">
                    <div className="w-8 h-8 rounded-full bg-accent-100 flex items-center justify-center">
                      <UserCheck className="w-4 h-4 text-accent-700" />
                    </div>
                    <span className="font-medium text-gray-900">{driver.name}</span>
                  </div>
                ),
              },
              { key: 'cnic', header: 'CNIC', hideOnMobile: true, render: (driver) => <span className="font-mono text-xs">{driver.cnic || '—'}</span> },
              { key: 'phone', header: 'Phone', render: (driver) => driver.phone ?? '—' },
              {
                key: 'license',
                header: 'License',
                hideOnMobile: true,
                render: (driver) => (
                  <div className="text-xs">
                    <div>{driver.license_number || '—'}</div>
                    {driver.license_expiry && (
                      <div className="text-gray-400">Exp: {formatDate(driver.license_expiry)}</div>
                    )}
                  </div>
                ),
              },
              { key: 'owner', header: 'Owner', hideOnMobile: true, render: (driver) => driver.owner_name || '—' },
              { key: 'status', header: 'Status', render: (driver) => statusBadge(driver.status) },
              ...(canManage
                ? [{
                    key: 'actions',
                    header: 'Actions',
                    render: (driver: Driver) => (
                      <div className="flex items-center gap-2">
                        <button type="button" onClick={(e) => { e.stopPropagation(); openEdit(driver); }} className="p-1 text-gray-400 hover:text-brand-600 rounded">
                          <Edit className="w-4 h-4" />
                        </button>
                        {isAdmin && (
                        <button type="button" onClick={(e) => { e.stopPropagation(); handleDelete(driver); }} className="p-1 text-gray-400 hover:text-red-600 rounded">
                          <Trash2 className="w-4 h-4" />
                        </button>
                        )}
                      </div>
                    ),
                  }]
                : []),
            ]}
            data={drivers}
            total={total}
            page={page}
            pageSize={pageSize}
            onPageChange={setPage}
            loading={loading}
            rowKey={(driver) => driver.id}
            toolbar={
              <>
                <select
                  value={ownerFilter}
                  onChange={e => setOwnerFilter(e.target.value)}
                  className="px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
                >
                  <option value="">All Owners</option>
                  {owners.map(o => <option key={o.id} value={o.id}>{o.name}</option>)}
                </select>
                <select
                  value={statusFilter}
                  onChange={e => setStatusFilter(e.target.value)}
                  className="px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
                >
                  <option value="">All Status</option>
                  <option value="AVAILABLE">Available</option>
                  <option value="ON_TRIP">On trip</option>
                  <option value="INACTIVE">Inactive</option>
                </select>
              </>
            }
          />
        )}
      </div>

      <Modal open={showModal} onClose={() => setShowModal(false)} title={editing ? 'Edit Driver' : 'Add Driver'}>
        <form onSubmit={handleSubmit} className="space-y-4">
          <Input label="Full Name *" {...NAME_PROPS} value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} required placeholder="e.g. Ghulam Fareed" />
          <div className="grid grid-cols-2 gap-4">
            <Input label="CNIC" {...CNIC_PROPS} value={form.cnic} onChange={e => setForm(f => ({ ...f, cnic: e.target.value }))} />
            <Input label="Phone" {...PHONE_PROPS} value={form.phone} onChange={e => setForm(f => ({ ...f, phone: e.target.value }))} />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <Input label="License Number" value={form.license_number} onChange={e => setForm(f => ({ ...f, license_number: e.target.value }))} placeholder="LIC-XXXXX" />
            <Input label="License Expiry" type="date" value={form.license_expiry} onChange={e => setForm(f => ({ ...f, license_expiry: e.target.value }))} />
          </div>
          {!isOwner && (
            <Select
              label="Dumper owner (employer)"
              required
              value={form.owner_id}
              onChange={e => setForm(f => ({ ...f, owner_id: e.target.value }))}
              options={[{ value: '', label: 'Select owner…' }, ...owners.map(o => ({ value: o.id, label: o.name }))]}
            />
          )}
          <Select
            label="Status"
            value={form.status}
              onChange={e => setForm(f => ({ ...f, status: e.target.value as DriverStatus }))}
            options={[{ value: 'AVAILABLE', label: 'Available' }, { value: 'ON_TRIP', label: 'On trip' }, { value: 'INACTIVE', label: 'Inactive' }]}
          />
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="outline" type="button" onClick={() => setShowModal(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>{editing ? 'Update' : 'Create'}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
