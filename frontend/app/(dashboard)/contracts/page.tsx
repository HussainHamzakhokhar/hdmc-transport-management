'use client';

import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { useQueryParam } from '@/hooks/useQueryParam';
import { toast } from 'sonner';
import {
  Plus, Edit, FileText, Calendar, Eye, Send, XCircle, Megaphone, ClipboardCheck, Truck, FileSpreadsheet,
} from 'lucide-react';
import { useAuth } from '@/contexts/AuthContext';
import {
  contractsApi, contractorsApi, materialsApi, addasApi, suppliersApi, type ContractReviewAction,
} from '@/lib/api';
import type { Contract, Contractor, Material, Adda, ContractStatus, MaterialSupplier, RoyaltyPaidBy } from '@/types';
import { formatCurrency, formatDate, contractStatusLabel, humanize } from '@/lib/utils';
import Header from '@/components/layout/Header';
import Button from '@/components/ui/Button';
import Input, { Select } from '@/components/ui/Input';
import Modal from '@/components/shared/Modal';
import EmptyState from '@/components/shared/EmptyState';
import DataTable from '@/components/ui/DataTable';
import Pill from '@/components/shared/Pill';
import PublishOfferModal from '@/components/offers/PublishOfferModal';
import { usePaginatedList } from '@/hooks/usePaginatedList';

const DROPDOWN_PARAMS = { page: 1, page_size: 100 };

const ADMIN_STATUSES: ContractStatus[] = [
  'SUBMITTED', 'UNDER_REVIEW', 'CLARIFICATION_REQUESTED', 'APPROVED', 'REJECTED', 'PUBLISHED',
  'ASSIGNED', 'IN_PROGRESS', 'ACTIVE', 'COMPLETED', 'SUSPENDED', 'CANCELLED', 'DRAFT',
];
const CONTRACTOR_EDITABLE: ContractStatus[] = ['DRAFT', 'SUBMITTED', 'CLARIFICATION_REQUESTED'];
const OFFERABLE: ContractStatus[] = ['APPROVED', 'PUBLISHED', 'ASSIGNED', 'IN_PROGRESS', 'ACTIVE'];
const REVIEWABLE: ContractStatus[] = ['SUBMITTED', 'UNDER_REVIEW', 'CLARIFICATION_REQUESTED', 'DRAFT'];

const BLANK_REQUEST = {
  project_name: '', material_id: '', loading_point: '', destination: '', quantity: '', quantity_unit: 'tons',
  required_dumpers: '', royalty_payer: 'HDMC' as RoyaltyPaidBy, start_date: '', end_date: '', notes: '',
};

const BLANK_ADMIN = {
  contractor_id: '', adda_id: '', material_id: '', project_name: '', loading_point: '', destination: '',
  fare_per_trip: '', required_dumpers: '', start_date: '', end_date: '', status: 'ACTIVE' as ContractStatus,
  royalty_payer: '' as RoyaltyPaidBy | '', notes: '',
};

const textareaClass =
  'w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500';

function RoyaltyChoice({ value, onChange }: { value: RoyaltyPaidBy; onChange: (v: RoyaltyPaidBy) => void }) {
  return (
    <fieldset className="space-y-2">
      <legend className="text-sm font-medium text-gray-700 mb-1">Royalty to the material source</legend>
      {([
        ['HDMC', 'Jeevay Rana Brothers pays the royalty', 'Jeevay Rana Brothers quotes you the complete fare including royalty.'],
        ['CONTRACTOR', 'I pay the royalty directly', 'Jeevay Rana Brothers quotes the fare without royalty; upload the royalty receipt for billing.'],
      ] as const).map(([v, title, hint]) => (
        <label key={v} className={`flex gap-3 p-3 border rounded-lg cursor-pointer ${value === v ? 'border-brand-500 bg-brand-50' : 'border-gray-200'}`}>
          <input type="radio" name="royalty_payer" checked={value === v} onChange={() => onChange(v)} className="mt-1" />
          <span>
            <span className="block text-sm font-medium text-gray-900">{title}</span>
            <span className="block text-xs text-gray-500">{hint}</span>
          </span>
        </label>
      ))}
    </fieldset>
  );
}

export default function ContractsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'SUPER_ADMIN';
  const isContractor = user?.role === 'CONTRACTOR';
  const statusParam = useQueryParam('status');

  const [statusFilter, setStatusFilter] = useState('');
  useEffect(() => {
    if (statusParam) setStatusFilter(statusParam);
  }, [statusParam]);
  const extraParams = useMemo(() => ({ status: statusFilter || undefined }), [statusFilter]);
  const { items: contracts, total, page, pageSize, setPage, search, setSearch, loading, reload } =
    usePaginatedList<Contract>(contractsApi.list, extraParams);

  const [contractors, setContractors] = useState<Contractor[]>([]);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [addas, setAddas] = useState<Adda[]>([]);
  const [suppliers, setSuppliers] = useState<MaterialSupplier[]>([]);
  const [saving, setSaving] = useState(false);

  // contractor request form
  const [requestOpen, setRequestOpen] = useState(false);
  const [editingRequest, setEditingRequest] = useState<Contract | null>(null);
  const [requestForm, setRequestForm] = useState(BLANK_REQUEST);

  // admin legacy create/edit form
  const [adminOpen, setAdminOpen] = useState(false);
  const [editing, setEditing] = useState<Contract | null>(null);
  const [adminForm, setAdminForm] = useState(BLANK_ADMIN);

  // detail / review
  const [viewing, setViewing] = useState<Contract | null>(null);
  const [history, setHistory] = useState<{ id: string; action: string; new_value?: unknown; description?: string; user_name?: string; created_at: string }[]>([]);
  const [review, setReview] = useState({ note: '', fare_per_trip: '', royalty_payer: '', supplier_id: '', admin_notes: '' });
  const [offerFor, setOfferFor] = useState<Contract | null>(null);

  useEffect(() => {
    materialsApi.list(DROPDOWN_PARAMS).then((m) => setMaterials(m.items ?? [])).catch(() => {});
    if (isAdmin) {
      Promise.all([
        contractorsApi.list({ status: 'ACTIVE', ...DROPDOWN_PARAMS }),
        addasApi.list({ status: 'ACTIVE', ...DROPDOWN_PARAMS }),
        suppliersApi.list(DROPDOWN_PARAMS),
      ]).then(([c, a, s]) => {
        setContractors(c.items ?? []);
        setAddas(a.items ?? []);
        setSuppliers(s.items ?? []);
      }).catch(() => {});
    }
  }, [isAdmin]);

  function openView(c: Contract) {
    setViewing(c);
    setReview({
      note: '', fare_per_trip: c.fare_per_trip?.toString() ?? '', royalty_payer: c.royalty_payer ?? '',
      supplier_id: c.supplier_id ?? '', admin_notes: c.admin_notes ?? '',
    });
    setHistory([]);
    contractsApi.history(c.id).then(setHistory).catch(() => setHistory([]));
  }

  async function refreshViewing(id: string) {
    reload();
    const fresh = await contractsApi.get(id);
    openView(fresh);
  }

  // ── Contractor actions ────────────────────────────────────────────────────
  function openNewRequest() {
    setEditingRequest(null);
    setRequestForm(BLANK_REQUEST);
    setRequestOpen(true);
  }

  function openEditRequest(c: Contract) {
    setEditingRequest(c);
    setRequestForm({
      project_name: c.project_name ?? '', material_id: c.material_id ?? '', loading_point: c.loading_point ?? '',
      destination: c.destination ?? '', quantity: c.quantity?.toString() ?? '', quantity_unit: c.quantity_unit ?? 'tons',
      required_dumpers: c.required_dumpers?.toString() ?? '', royalty_payer: (c.royalty_payer ?? 'HDMC') as RoyaltyPaidBy,
      start_date: c.start_date?.slice(0, 10) ?? '', end_date: c.end_date?.slice(0, 10) ?? '', notes: c.notes ?? '',
    });
    setRequestOpen(true);
  }

  async function submitRequest(saveAsDraft: boolean) {
    const f = requestForm;
    if (!f.project_name || !f.destination || !f.required_dumpers) {
      toast.error('Project, destination and number of dumpers are required');
      return;
    }
    const payload = {
      project_name: f.project_name, material_id: f.material_id || undefined, loading_point: f.loading_point || undefined,
      destination: f.destination, quantity: f.quantity ? parseFloat(f.quantity) : undefined,
      quantity_unit: f.quantity ? f.quantity_unit : undefined, required_dumpers: parseInt(f.required_dumpers, 10),
      royalty_payer: f.royalty_payer, start_date: f.start_date || undefined, end_date: f.end_date || undefined,
      notes: f.notes || undefined,
    };
    setSaving(true);
    try {
      if (editingRequest) {
        await contractsApi.update(editingRequest.id, payload);
        if (!saveAsDraft && ['DRAFT', 'CLARIFICATION_REQUESTED'].includes(editingRequest.status)) {
          await contractsApi.submit(editingRequest.id);
        }
        toast.success(saveAsDraft ? 'Saved' : 'Sent to Jeevay Rana Brothers');
      } else {
        await contractsApi.submitRequest({ ...payload, save_as_draft: saveAsDraft });
        toast.success(saveAsDraft ? 'Draft saved' : 'Contract sent to Jeevay Rana Brothers for review');
      }
      setRequestOpen(false);
      reload();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Save failed');
    } finally {
      setSaving(false);
    }
  }

  async function cancelContract(c: Contract) {
    if (!confirm(`Cancel contract ${c.contract_number}?`)) return;
    try {
      await contractsApi.cancel(c.id);
      toast.success('Contract cancelled');
      setViewing(null);
      reload();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Cancel failed');
    }
  }

  // ── Admin actions ─────────────────────────────────────────────────────────
  async function doReview(action: ContractReviewAction) {
    if (!viewing) return;
    setSaving(true);
    try {
      await contractsApi.review(viewing.id, {
        action,
        note: review.note || undefined,
        fare_per_trip: review.fare_per_trip ? parseFloat(review.fare_per_trip) : undefined,
        royalty_payer: (review.royalty_payer || undefined) as RoyaltyPaidBy | undefined,
        supplier_id: review.supplier_id || undefined,
        admin_notes: review.admin_notes || undefined,
      });
      toast.success(`Contract ${humanize(action === 'START_REVIEW' ? 'UNDER_REVIEW' : action === 'APPROVE' ? 'APPROVED' : action === 'REJECT' ? 'REJECTED' : 'CLARIFICATION_REQUESTED').toLowerCase()}`);
      await refreshViewing(viewing.id);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Review failed');
    } finally {
      setSaving(false);
    }
  }

  function openAdminCreate() {
    setEditing(null);
    setAdminForm(BLANK_ADMIN);
    setAdminOpen(true);
  }

  function openAdminEdit(c: Contract) {
    setEditing(c);
    setAdminForm({
      contractor_id: c.contractor_id, adda_id: c.adda_id || '', material_id: c.material_id || '',
      project_name: c.project_name || '', loading_point: c.loading_point || '', destination: c.destination || '',
      fare_per_trip: c.fare_per_trip?.toString() || '', required_dumpers: c.required_dumpers?.toString() || '',
      start_date: c.start_date?.split('T')[0] || '', end_date: c.end_date?.split('T')[0] || '', status: c.status,
      royalty_payer: c.royalty_payer ?? '', notes: c.notes || '',
    });
    setAdminOpen(true);
  }

  async function submitAdmin(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const payload: Partial<Contract> = {
        ...adminForm,
        fare_per_trip: adminForm.fare_per_trip ? parseFloat(adminForm.fare_per_trip) : undefined,
        required_dumpers: adminForm.required_dumpers ? parseInt(adminForm.required_dumpers, 10) : undefined,
        adda_id: adminForm.adda_id || undefined,
        material_id: adminForm.material_id || undefined,
        royalty_payer: (adminForm.royalty_payer || undefined) as RoyaltyPaidBy | undefined,
        start_date: adminForm.start_date || undefined,
        end_date: adminForm.end_date || undefined,
      };
      if (editing) {
        const { contractor_id: _ignored, ...rest } = payload;
        void _ignored;
        await contractsApi.update(editing.id, rest);
        toast.success('Contract updated');
      } else {
        await contractsApi.create(payload);
        toast.success('Contract created');
      }
      setAdminOpen(false);
      reload();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Save failed');
    } finally {
      setSaving(false);
    }
  }

  const setReq = (k: keyof typeof BLANK_REQUEST) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setRequestForm((f) => ({ ...f, [k]: e.target.value }));
  const setAdm = (k: keyof typeof BLANK_ADMIN) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setAdminForm((f) => ({ ...f, [k]: e.target.value }));

  const statusOptions = isContractor
    ? ['DRAFT', 'SUBMITTED', 'UNDER_REVIEW', 'CLARIFICATION_REQUESTED', 'APPROVED', 'REJECTED', 'PUBLISHED', 'ASSIGNED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED']
    : ADMIN_STATUSES;

  return (
    <div className="flex-1">
      <Header
        title={isContractor ? 'My Contracts' : 'Contracts'}
        subtitle={`${total} total`}
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search project or contract #…"
        actions={
          <div className="flex flex-wrap gap-2">
            {(isContractor || isAdmin) && (
              <Button variant="outline" icon={<FileSpreadsheet className="w-4 h-4" />} onClick={() =>
                contractsApi.exportExcel().catch((e) => toast.error(e instanceof Error ? e.message : 'Export failed'))}>
                Excel
              </Button>
            )}
            {isContractor ? (
              <Button onClick={openNewRequest} icon={<Plus className="w-4 h-4" />}>New Contract</Button>
            ) : isAdmin ? (
              <Button variant="outline" onClick={openAdminCreate} icon={<Plus className="w-4 h-4" />}>Create Directly</Button>
            ) : null}
          </div>
        }
      />

      <div className="p-4 sm:p-6">
        {isContractor && (
          <p className="text-sm text-gray-500 mb-4">
            Your contracts are visible only to you and the Jeevay Rana Brothers administrator. Jeevay Rana Brothers arranges the dumpers and keeps you
            updated here.
          </p>
        )}
        {!loading && contracts.length === 0 && !search && !statusFilter ? (
          <EmptyState
            title="No contracts yet"
            description={isContractor ? 'Click "New Contract" to request dumpers from Jeevay Rana Brothers' : 'Contracts submitted by contractors appear here'}
            icon={<FileText className="w-8 h-8" />}
          />
        ) : (
          <DataTable
            columns={[
              { key: 'number', header: 'Contract #', render: (c) => <span className="font-mono text-xs font-semibold text-brand-700">{c.contract_number}</span> },
              {
                key: 'project', header: 'Project / Route',
                render: (c) => (
                  <div>
                    <div className="font-medium text-gray-900">{c.project_name || '—'}</div>
                    <div className="text-xs text-gray-500">{c.loading_point || '—'} → {c.destination || '—'}</div>
                  </div>
                ),
              },
              ...(isAdmin ? [{ key: 'contractor', header: 'Contractor', hideOnMobile: true, render: (c: Contract) => c.contractor_name || '—' }] : []),
              { key: 'material', header: 'Material', hideOnMobile: true, render: (c) => c.material_name || '—' },
              {
                key: 'dumpers', header: 'Dumpers', hideOnMobile: true,
                render: (c) => (
                  <div className="text-xs">
                    <div className="font-semibold text-gray-800">{c.required_dumpers ?? '—'} required</div>
                    {isAdmin && <div className="text-gray-500">{c.allocated_dumpers ?? 0} allocated</div>}
                    <div className="text-gray-500">{c.completed_trips ?? 0}/{c.trip_count ?? 0} trips done</div>
                  </div>
                ),
              },
              { key: 'fare', header: 'Fare / Dumper', hideOnMobile: true, render: (c) => (c.fare_per_trip != null ? formatCurrency(c.fare_per_trip) : <span className="text-gray-400 text-xs">{isContractor ? 'Awaiting quote' : '—'}</span>) },
              {
                key: 'money', header: 'Contractor payment', hideOnMobile: true,
                render: (c) => c.fare_per_trip == null ? <span className="text-gray-400 text-xs">—</span> : (
                  <div className="text-xs">
                    <div>Due {formatCurrency(c.amount_due ?? 0)}</div>
                    <div className="text-emerald-700">Received {formatCurrency(c.amount_received ?? 0)}</div>
                    <div className="mt-0.5">
                      <span className={c.contractor_paid_confirmed_at ? 'text-emerald-700' : 'text-gray-400'}>{c.contractor_paid_confirmed_at ? '✓' : '○'} Contractor</span>
                      {' · '}
                      <span className={c.admin_received_confirmed_at ? 'text-emerald-700' : 'text-gray-400'}>{c.admin_received_confirmed_at ? '✓' : '○'} Jeevay Rana Brothers</span>
                    </div>
                  </div>
                ),
              },
              {
                key: 'date', header: 'Loading', hideOnMobile: true,
                render: (c) => (
                  <div className="text-xs text-gray-500 flex items-center gap-1"><Calendar className="w-3 h-3" />{formatDate(c.start_date)}</div>
                ),
              },
              { key: 'status', header: 'Status', render: (c) => <Pill status={c.status} label={contractStatusLabel(c.status, isContractor)} /> },
              {
                key: 'actions', header: 'Actions',
                render: (c) => (
                  <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                    <button type="button" title="Details" onClick={() => openView(c)} className="p-1 text-gray-400 hover:text-brand-600 rounded"><Eye className="w-4 h-4" /></button>
                    {isContractor && CONTRACTOR_EDITABLE.includes(c.status) && (
                      <button type="button" title="Edit" onClick={() => openEditRequest(c)} className="p-1 text-gray-400 hover:text-brand-600 rounded"><Edit className="w-4 h-4" /></button>
                    )}
                    {isAdmin && OFFERABLE.includes(c.status) && (
                      <button type="button" title="Publish offer" onClick={() => setOfferFor(c)} className="p-1 text-gray-400 hover:text-brand-600 rounded"><Megaphone className="w-4 h-4" /></button>
                    )}
                    {isAdmin && (
                      <button type="button" title="Edit" onClick={() => openAdminEdit(c)} className="p-1 text-gray-400 hover:text-brand-600 rounded"><Edit className="w-4 h-4" /></button>
                    )}
                    {(c.trip_count ?? 0) > 0 && (
                      <Link href={`/trips?contract_id=${c.id}`} title="Trips" className="p-1 text-gray-400 hover:text-brand-600 rounded"><Truck className="w-4 h-4" /></Link>
                    )}
                  </div>
                ),
              },
            ]}
            data={contracts}
            total={total}
            page={page}
            pageSize={pageSize}
            onPageChange={setPage}
            loading={loading}
            onRowClick={openView}
            rowKey={(c) => c.id}
            toolbar={
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                <option value="">All statuses</option>
                {statusOptions.map((s) => <option key={s} value={s}>{contractStatusLabel(s, isContractor)}</option>)}
              </select>
            }
          />
        )}
      </div>

      {/* Contractor: new / edit request */}
      <Modal open={requestOpen} onClose={() => setRequestOpen(false)} title={editingRequest ? `Edit ${editingRequest.contract_number}` : 'New Contract Request'} size="lg">
        <div className="space-y-4">
          {editingRequest?.review_note && editingRequest.status === 'CLARIFICATION_REQUESTED' && (
            <div className="bg-orange-50 border border-orange-200 text-orange-800 text-sm rounded-lg p-3">
              <strong>Jeevay Rana Brothers asked:</strong> {editingRequest.review_note}
            </div>
          )}
          <Input label="Project / site name" required value={requestForm.project_name} onChange={setReq('project_name')} placeholder="e.g. Islamabad Highway Package 2" />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Select label="Material" value={requestForm.material_id} onChange={setReq('material_id')}
              options={[{ value: '', label: 'Select material…' }, ...materials.map((m) => ({ value: m.id, label: m.name }))]} />
            <Input label="Number of dumpers" type="number" min={1} required value={requestForm.required_dumpers} onChange={setReq('required_dumpers')} placeholder="e.g. 10" />
            <Input label="Loading point (from)" value={requestForm.loading_point} onChange={setReq('loading_point')} placeholder="e.g. Sargodha" />
            <Input label="Destination (to)" required value={requestForm.destination} onChange={setReq('destination')} placeholder="e.g. Islamabad" />
            <div className="grid grid-cols-2 gap-2">
              <Input label="Quantity" type="number" min={0} value={requestForm.quantity} onChange={setReq('quantity')} />
              <Select label="Unit" value={requestForm.quantity_unit} onChange={setReq('quantity_unit')}
                options={[{ value: 'tons', label: 'Tons' }, { value: 'ft', label: 'Cubic ft' }, { value: 'dumpers', label: 'Dumpers' }, { value: 'bricks', label: 'Bricks' }]} />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <Input label="Needed from" type="date" value={requestForm.start_date} onChange={setReq('start_date')} />
              <Input label="Until" type="date" value={requestForm.end_date} onChange={setReq('end_date')} />
            </div>
          </div>
          <RoyaltyChoice value={requestForm.royalty_payer} onChange={(v) => setRequestForm((f) => ({ ...f, royalty_payer: v }))} />
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Notes for Jeevay Rana Brothers</label>
            <textarea value={requestForm.notes} onChange={setReq('notes')} rows={2} className={textareaClass} />
          </div>
          <div className="flex flex-wrap justify-end gap-3 pt-2">
            <Button variant="outline" type="button" onClick={() => setRequestOpen(false)}>Close</Button>
            {(!editingRequest || editingRequest.status === 'DRAFT') && (
              <Button variant="secondary" type="button" loading={saving} onClick={() => submitRequest(true)}>Save Draft</Button>
            )}
            <Button type="button" loading={saving} icon={<Send className="w-4 h-4" />} onClick={() => submitRequest(false)}>
              {editingRequest && editingRequest.status === 'SUBMITTED' ? 'Save Changes' : 'Send to Jeevay Rana Brothers'}
            </Button>
          </div>
        </div>
      </Modal>

      {/* Details / review */}
      <Modal open={!!viewing} onClose={() => setViewing(null)} title={viewing ? `${viewing.contract_number} — ${viewing.project_name}` : ''} size="xl">
        {viewing && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <Pill status={viewing.status} label={contractStatusLabel(viewing.status, isContractor)} />
              {viewing.submitted_at && <span className="text-xs text-gray-500">Submitted {formatDate(viewing.submitted_at)}</span>}
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-sm">
              {isAdmin && <Info label="Contractor" value={viewing.contractor_name} />}
              <Info label="Material" value={viewing.material_name} />
              <Info label="Route" value={`${viewing.loading_point || '—'} → ${viewing.destination || '—'}`} />
              <Info label="Dumpers required" value={viewing.required_dumpers} />
              <Info label="Quantity" value={viewing.quantity != null ? `${viewing.quantity} ${viewing.quantity_unit ?? ''}` : undefined} />
              <Info label="Dates" value={`${formatDate(viewing.start_date)}${viewing.end_date ? ` → ${formatDate(viewing.end_date)}` : ''}`} />
              <Info label="Royalty paid by" value={viewing.royalty_payer === 'HDMC' ? 'Jeevay Rana Brothers (included in fare)' : viewing.royalty_payer === 'CONTRACTOR' ? 'Contractor directly' : humanize(viewing.royalty_payer)} />
              <Info label="Fare per dumper (quoted)" value={viewing.fare_per_trip != null ? formatCurrency(viewing.fare_per_trip) : 'Not quoted yet'} />
              <Info label="Trips" value={`${viewing.completed_trips ?? 0} completed of ${viewing.trip_count ?? 0}`} />
              {isAdmin && <Info label="Allocated dumpers" value={`${viewing.allocated_dumpers ?? 0} of ${viewing.required_dumpers ?? '—'}`} />}
              {isAdmin && <Info label="Offers" value={viewing.offer_count} />}
            </div>
            {viewing.fare_per_trip != null && (
              <div className="rounded-lg border border-gray-200 p-3 space-y-3">
                <p className="text-sm font-semibold text-gray-900">Payment between contractor and Jeevay Rana Brothers</p>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
                  <Info label="Deal value" value={viewing.deal_value != null ? formatCurrency(viewing.deal_value) : '—'} />
                  <Info label={`Due (${viewing.delivered_trips ?? 0} trips delivered)`} value={formatCurrency(viewing.amount_due ?? 0)} />
                  <Info label="Received by Jeevay Rana Brothers" value={formatCurrency(viewing.amount_received ?? 0)} />
                  <Info label="Outstanding" value={formatCurrency(viewing.outstanding ?? 0)} />
                </div>
                <div className="flex flex-col sm:flex-row gap-3">
                  {([
                    { side: 'contractor', label: 'Contractor: I have paid', at: viewing.contractor_paid_confirmed_at, mine: isContractor },
                    { side: 'admin', label: 'Jeevay Rana Brothers: payment received', at: viewing.admin_received_confirmed_at, mine: isAdmin },
                  ] as const).map((t) => (
                    <label key={t.side} className={`flex-1 flex items-center gap-2 rounded-lg border px-3 py-2 text-sm ${t.at ? 'border-emerald-300 bg-emerald-50' : 'border-gray-200'} ${t.mine ? 'cursor-pointer' : 'opacity-80'}`}>
                      <input type="checkbox" className="w-5 h-5" checked={!!t.at} disabled={!t.mine}
                        onChange={async (e) => {
                          try {
                            await contractsApi.confirmPayment(viewing.id, e.target.checked);
                            toast.success('Saved');
                            await refreshViewing(viewing.id);
                          } catch (err) { toast.error(err instanceof Error ? err.message : 'Could not save'); }
                        }} />
                      <span>
                        <span className="font-medium">{t.label}</span>
                        <span className="block text-xs text-gray-500">{t.at ? `Ticked ${formatDate(t.at)}` : 'Not ticked yet'}</span>
                      </span>
                    </label>
                  ))}
                </div>
              </div>
            )}
            {viewing.notes && <p className="text-sm text-gray-700 bg-gray-50 rounded-lg p-3"><span className="text-gray-500">Contractor notes:</span> {viewing.notes}</p>}
            {viewing.review_note && (
              <p className="text-sm bg-orange-50 border border-orange-200 text-orange-800 rounded-lg p-3"><strong>Jeevay Rana Brothers note:</strong> {viewing.review_note}</p>
            )}

            {isAdmin && REVIEWABLE.includes(viewing.status) && (
              <div className="border border-gray-200 rounded-xl p-4 space-y-3">
                <p className="text-sm font-semibold text-gray-900 flex items-center gap-2"><ClipboardCheck className="w-4 h-4 text-brand-600" /> Review</p>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <Input label="Fare per dumper to quote (PKR)" type="number" min={0} value={review.fare_per_trip} onChange={(e) => setReview((r) => ({ ...r, fare_per_trip: e.target.value }))}
                    hint={viewing.royalty_payer === 'CONTRACTOR' ? 'Excluding royalty' : 'Including royalty'} />
                  <Select label="Royalty paid by" value={review.royalty_payer} onChange={(e) => setReview((r) => ({ ...r, royalty_payer: e.target.value }))}
                    options={[{ value: '', label: 'As requested' }, { value: 'HDMC', label: 'Jeevay Rana Brothers' }, { value: 'CONTRACTOR', label: 'Contractor directly' }]} />
                  <Select label="Material source" value={review.supplier_id} onChange={(e) => setReview((r) => ({ ...r, supplier_id: e.target.value }))}
                    options={[{ value: '', label: '—' }, ...suppliers.map((s) => ({ value: s.id, label: s.name }))]} />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Message to contractor (required to reject / ask)</label>
                  <textarea rows={2} value={review.note} onChange={(e) => setReview((r) => ({ ...r, note: e.target.value }))} className={textareaClass} />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Internal Jeevay Rana Brothers notes (never shown to contractor)</label>
                  <textarea rows={2} value={review.admin_notes} onChange={(e) => setReview((r) => ({ ...r, admin_notes: e.target.value }))} className={textareaClass} />
                </div>
                <div className="flex flex-wrap gap-2 justify-end">
                  {viewing.status === 'SUBMITTED' && <Button variant="outline" size="sm" loading={saving} onClick={() => doReview('START_REVIEW')}>Mark Under Review</Button>}
                  {viewing.status !== 'DRAFT' && <Button variant="outline" size="sm" loading={saving} onClick={() => doReview('REQUEST_CLARIFICATION')}>Ask for Clarification</Button>}
                  {viewing.status !== 'DRAFT' && <Button variant="danger" size="sm" loading={saving} onClick={() => doReview('REJECT')}>Reject</Button>}
                  <Button size="sm" loading={saving} onClick={() => doReview('APPROVE')}>Approve</Button>
                </div>
              </div>
            )}

            {isAdmin && OFFERABLE.includes(viewing.status) && (
              <div className="flex flex-wrap gap-2">
                <Button icon={<Megaphone className="w-4 h-4" />} onClick={() => setOfferFor(viewing)}>Publish Offer to Addas / Owners</Button>
                <Link href={`/offers?contract_id=${viewing.id}`}><Button variant="outline">View Offers</Button></Link>
              </div>
            )}

            {history.length > 0 && (
              <div>
                <p className="text-sm font-semibold text-gray-900 mb-2">History</p>
                <ul className="space-y-1.5 text-xs text-gray-600">
                  {history.map((h) => (
                    <li key={h.id} className="flex flex-wrap gap-2">
                      <span className="text-gray-400 w-28 shrink-0">{formatDate(h.created_at)}</span>
                      <span className="font-medium">{h.action === 'CREATE' ? 'Created' : typeof h.new_value === 'string' ? contractStatusLabel(h.new_value, isContractor) : humanize(h.action)}</span>
                      {h.user_name && <span className="text-gray-400">by {h.user_name}</span>}
                      {h.description && <span className="text-gray-500">— {h.description}</span>}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="flex flex-wrap justify-end gap-2 pt-2 border-t border-gray-100">
              {isContractor && CONTRACTOR_EDITABLE.includes(viewing.status) && (
                <Button variant="outline" icon={<Edit className="w-4 h-4" />} onClick={() => { const v = viewing; setViewing(null); openEditRequest(v); }}>Edit</Button>
              )}
              {isContractor && ['DRAFT', 'CLARIFICATION_REQUESTED'].includes(viewing.status) && (
                <Button icon={<Send className="w-4 h-4" />} onClick={async () => {
                  try { await contractsApi.submit(viewing.id); toast.success('Sent to Jeevay Rana Brothers'); await refreshViewing(viewing.id); }
                  catch (err) { toast.error(err instanceof Error ? err.message : 'Failed'); }
                }}>Send to Jeevay Rana Brothers</Button>
              )}
              {((isContractor && [...CONTRACTOR_EDITABLE, 'UNDER_REVIEW', 'APPROVED'].includes(viewing.status)) ||
                (isAdmin && !['CANCELLED', 'COMPLETED', 'REJECTED'].includes(viewing.status))) && (
                <Button variant="danger" icon={<XCircle className="w-4 h-4" />} onClick={() => cancelContract(viewing)}>Cancel Contract</Button>
              )}
            </div>
          </div>
        )}
      </Modal>

      {/* Admin: legacy direct create / edit */}
      <Modal open={adminOpen} onClose={() => setAdminOpen(false)} title={editing ? `Edit ${editing.contract_number}` : 'Create Contract Directly'} size="lg">
        <form onSubmit={submitAdmin} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input label="Project Name" value={adminForm.project_name} onChange={setAdm('project_name')} required />
            <Select label="Contractor" value={adminForm.contractor_id} onChange={setAdm('contractor_id')} required disabled={!!editing}
              options={[{ value: '', label: 'Select contractor...' }, ...contractors.map((c) => ({ value: c.id, label: c.name }))]} />
            <Select label="Material" value={adminForm.material_id} onChange={setAdm('material_id')}
              options={[{ value: '', label: 'Select material...' }, ...materials.map((m) => ({ value: m.id, label: m.name }))]} />
            <Select label="Adda (legacy direct assignment)" value={adminForm.adda_id} onChange={setAdm('adda_id')}
              options={[{ value: '', label: '—' }, ...addas.map((a) => ({ value: a.id, label: a.name }))]} />
            <Input label="Loading point" value={adminForm.loading_point} onChange={setAdm('loading_point')} />
            <Input label="Destination" value={adminForm.destination} onChange={setAdm('destination')} />
            <Input label="Fare per Trip to Contractor (PKR)" type="number" min={0} value={adminForm.fare_per_trip} onChange={setAdm('fare_per_trip')} />
            <Input label="Required Dumpers" type="number" min={1} value={adminForm.required_dumpers} onChange={setAdm('required_dumpers')} />
            <Input label="Start Date" type="date" value={adminForm.start_date} onChange={setAdm('start_date')} />
            <Input label="End Date" type="date" value={adminForm.end_date} onChange={setAdm('end_date')} />
            <Select label="Royalty paid by" value={adminForm.royalty_payer} onChange={setAdm('royalty_payer')}
              options={[{ value: '', label: '—' }, { value: 'HDMC', label: 'Jeevay Rana Brothers' }, { value: 'CONTRACTOR', label: 'Contractor directly' }]} />
            <Select label="Status" value={adminForm.status} onChange={setAdm('status')}
              options={ADMIN_STATUSES.map((s) => ({ value: s, label: contractStatusLabel(s) }))} />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Notes</label>
            <textarea value={adminForm.notes} onChange={setAdm('notes')} rows={2} className={textareaClass} />
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="outline" type="button" onClick={() => setAdminOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>{editing ? 'Update' : 'Create Contract'}</Button>
          </div>
        </form>
      </Modal>

      <PublishOfferModal contract={offerFor} open={!!offerFor} onClose={() => setOfferFor(null)} onPublished={() => { reload(); if (viewing) refreshViewing(viewing.id); }} />
    </div>
  );
}

function Info({ label, value }: { label: string; value?: React.ReactNode }) {
  return (
    <div className="bg-gray-50 rounded-lg px-3 py-2">
      <p className="text-xs text-gray-500">{label}</p>
      <p className="text-sm font-medium text-gray-900">{value ?? '—'}</p>
    </div>
  );
}
