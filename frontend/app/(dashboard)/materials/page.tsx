'use client';

import { useEffect, useState } from 'react';
import { useAuth } from '@/contexts/AuthContext';
import { materialsApi, suppliersApi, marketplaceApi } from '@/lib/api';
import { Material, MaterialSupplier, RateZone, MaterialRate, UserRole } from '@/types';
import { formatCurrency } from '@/lib/utils';
import Header from '@/components/layout/Header';
import Button from '@/components/ui/Button';
import Input, { Select, CurrencyInput } from '@/components/ui/Input';
import Modal from '@/components/shared/Modal';
import EmptyState from '@/components/shared/EmptyState';
import DataTable from '@/components/ui/DataTable';
import { Plus, Edit, Trash2, Package, Layers, Building2, Tags, X, Save } from 'lucide-react';
import { toast } from 'sonner';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { NAME_PROPS, PHONE_PROPS } from "@/lib/validation";

const BLANK_MATERIAL = {
  name: '',
  description: '',
  royalty_type: 'PER_TON',
  royalty_rate: '',
  unit: 'TON',
  is_active: true,
};

const BLANK_SUPPLIER = {
  name: '',
  supplier_type: 'SAND_SUPPLIER',
  contact_person: '',
  phone: '',
  address: '',
  location: '',
  status: 'ACTIVE',
  notes: '',
};

const DROPDOWN_PARAMS = { page: 1, page_size: 100 };

export default function MaterialsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === UserRole.SUPER_ADMIN;

  const {
    items: materials,
    total: materialsTotal,
    page: materialsPage,
    pageSize: materialsPageSize,
    setPage: setMaterialsPage,
    search: materialsSearch,
    setSearch: setMaterialsSearch,
    loading: materialsLoading,
    reload: reloadMaterials,
  } = usePaginatedList<Material>(materialsApi.list);

  const {
    items: suppliers,
    total: suppliersTotal,
    page: suppliersPage,
    pageSize: suppliersPageSize,
    setPage: setSuppliersPage,
    search: suppliersSearch,
    setSearch: setSuppliersSearch,
    loading: suppliersLoading,
    reload: reloadSuppliers,
  } = usePaginatedList<MaterialSupplier>(suppliersApi.list);

  const [allMaterials, setAllMaterials] = useState<Material[]>([]);
  const [tab, setTab] = useState<'materials' | 'suppliers' | 'rates'>('materials');

  // Rate zones + material rate grid
  const [zones, setZones] = useState<RateZone[]>([]);
  const [rateGrid, setRateGrid] = useState<Record<string, string>>({});
  const [rateLoading, setRateLoading] = useState(false);
  const [savingRates, setSavingRates] = useState(false);
  const [newZoneName, setNewZoneName] = useState('');
  const [addingZone, setAddingZone] = useState(false);

  const cellKey = (materialId: string, zoneId: string) => `${materialId}:${zoneId}`;

  const loadRates = () => {
    setRateLoading(true);
    Promise.all([marketplaceApi.zones.list(), marketplaceApi.rates.list()])
      .then(([z, r]) => {
        setZones(z);
        const grid: Record<string, string> = {};
        r.forEach((rate) => {
          grid[cellKey(rate.material_id, rate.zone_id)] = String(rate.rate);
        });
        setRateGrid(grid);
      })
      .catch(() => toast.error('Failed to load rate data'))
      .finally(() => setRateLoading(false));
  };

  useEffect(() => {
    if (tab === 'rates') loadRates();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  const handleAddZone = async () => {
    if (!newZoneName.trim()) return;
    setAddingZone(true);
    try {
      await marketplaceApi.zones.create({ name: newZoneName.trim() });
      setNewZoneName('');
      toast.success('Zone added');
      loadRates();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Failed to add zone');
    } finally {
      setAddingZone(false);
    }
  };

  const handleDeleteZone = async (zone: RateZone) => {
    if (!confirm(`Remove zone "${zone.name}"? Existing requests keep their locked-in rate.`)) return;
    try {
      await marketplaceApi.zones.delete(zone.id);
      toast.success('Zone removed');
      loadRates();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Failed to remove zone');
    }
  };

  const handleSaveRates = async () => {
    setSavingRates(true);
    try {
      const rates = Object.entries(rateGrid)
        .filter(([, v]) => v !== '' && v != null)
        .map(([key, v]) => {
          const [material_id, zone_id] = key.split(':');
          return { material_id, zone_id, rate: parseFloat(v) };
        })
        .filter((r) => !Number.isNaN(r.rate));
      await marketplaceApi.rates.bulkUpsert(rates);
      toast.success('Rates saved');
      loadRates();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Failed to save rates');
    } finally {
      setSavingRates(false);
    }
  };

  const [showMaterialModal, setShowMaterialModal] = useState(false);
  const [editingMaterial, setEditingMaterial] = useState<Material | null>(null);
  const [materialForm, setMaterialForm] = useState(BLANK_MATERIAL);

  const [showSupplierModal, setShowSupplierModal] = useState(false);
  const [editingSupplier, setEditingSupplier] = useState<MaterialSupplier | null>(null);
  const [supplierForm, setSupplierForm] = useState(BLANK_SUPPLIER);

  const [saving, setSaving] = useState(false);

  useEffect(() => {
    materialsApi.list(DROPDOWN_PARAMS)
      .then((r) => setAllMaterials(r.items ?? []))
      .catch(() => {});
  }, []);

  const refreshDropdownMaterials = () => {
    materialsApi.list(DROPDOWN_PARAMS)
      .then((r) => setAllMaterials(r.items ?? []))
      .catch(() => {});
  };

  const openCreateMaterial = () => {
    setEditingMaterial(null);
    setMaterialForm(BLANK_MATERIAL);
    setShowMaterialModal(true);
  };

  const openEditMaterial = (mat: Material) => {
    setEditingMaterial(mat);
    setMaterialForm({
      name: mat.name,
      description: mat.description || '',
      royalty_type: mat.royalty_type,
      royalty_rate: mat.royalty_rate?.toString() || '',
      unit: mat.unit || 'TON',
      is_active: mat.is_active,
    });
    setShowMaterialModal(true);
  };

  const handleMaterialSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload: Partial<Material> = {
        ...materialForm,
        royalty_rate: materialForm.royalty_rate ? parseFloat(materialForm.royalty_rate) : undefined,
        royalty_type: materialForm.royalty_type as Material['royalty_type'],
      };
      if (editingMaterial) {
        await materialsApi.update(editingMaterial.id, payload);
        toast.success('Material updated');
      } else {
        await materialsApi.create(payload);
        toast.success('Material created');
      }
      setShowMaterialModal(false);
      reloadMaterials();
      refreshDropdownMaterials();
    } catch {
      toast.error('Save failed');
    } finally {
      setSaving(false);
    }
  };

  const openCreateSupplier = () => {
    setEditingSupplier(null);
    setSupplierForm(BLANK_SUPPLIER);
    setShowSupplierModal(true);
  };

  const openEditSupplier = (sup: MaterialSupplier) => {
    setEditingSupplier(sup);
    setSupplierForm({
      name: sup.name,
      supplier_type: sup.supplier_type,
      contact_person: sup.contact_person || '',
      phone: sup.phone || '',
      address: sup.address || '',
      location: sup.location || '',
      status: sup.status,
      notes: sup.notes || '',
    });
    setShowSupplierModal(true);
  };

  const handleSupplierSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload: Partial<MaterialSupplier> = {
        ...supplierForm,
        supplier_type: supplierForm.supplier_type as MaterialSupplier['supplier_type'],
      };
      if (editingSupplier) {
        await suppliersApi.update(editingSupplier.id, payload);
        toast.success('Supplier updated');
      } else {
        await suppliersApi.create(payload);
        toast.success('Supplier created');
      }
      setShowSupplierModal(false);
      reloadSuppliers();
    } catch {
      toast.error('Save failed');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteSupplier = async (sup: MaterialSupplier) => {
    if (!confirm(`Deactivate supplier "${sup.name}"?`)) return;
    try {
      await suppliersApi.delete(sup.id);
      toast.success('Supplier deactivated');
      reloadSuppliers();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Failed to deactivate supplier');
    }
  };

  const royaltyLabel = (type: string, rate?: number | null) => {
    if (rate == null) return '—';
    if (type === 'PER_DUMPER') return `${formatCurrency(rate)} / dumper`;
    return `${formatCurrency(rate)} / ton`;
  };

  return (
    <div className="flex-1">
      <Header
        title="Materials & Suppliers"
        subtitle="Manage material types, royalty rates, and suppliers"
        search={tab === 'materials' ? materialsSearch : tab === 'suppliers' ? suppliersSearch : undefined}
        onSearchChange={tab === 'materials' ? setMaterialsSearch : tab === 'suppliers' ? setSuppliersSearch : undefined}
        searchPlaceholder={tab === 'materials' ? "Search materials…" : "Search suppliers…"}
        actions={
          isAdmin && (
            tab === 'materials' ? (
              <Button onClick={openCreateMaterial} icon={<Plus className="w-4 h-4" />}>Add Material</Button>
            ) : tab === 'suppliers' ? (
              <Button onClick={openCreateSupplier} icon={<Plus className="w-4 h-4" />}>Add Supplier</Button>
            ) : (
              <Button onClick={handleSaveRates} loading={savingRates} icon={<Save className="w-4 h-4" />}>Save Rates</Button>
            )
          )
        }
      />

      <div className="px-6 pt-4">
        <div className="flex border-b border-gray-200">
          <button
            onClick={() => setTab('materials')}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${tab === 'materials' ? 'border-brand-600 text-brand-700' : 'border-transparent text-gray-500 hover:text-gray-700'}`}
          >
            <div className="flex items-center gap-2"><Package className="w-4 h-4" />Materials ({materialsTotal})</div>
          </button>
          <button
            onClick={() => setTab('suppliers')}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${tab === 'suppliers' ? 'border-brand-600 text-brand-700' : 'border-transparent text-gray-500 hover:text-gray-700'}`}
          >
            <div className="flex items-center gap-2"><Building2 className="w-4 h-4" />Suppliers ({suppliersTotal})</div>
          </button>
          {isAdmin && (
            <button
              onClick={() => setTab('rates')}
              className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${tab === 'rates' ? 'border-brand-600 text-brand-700' : 'border-transparent text-gray-500 hover:text-gray-700'}`}
            >
              <div className="flex items-center gap-2"><Tags className="w-4 h-4" />Rates</div>
            </button>
          )}
        </div>
      </div>

      <div className="p-6">
        {tab === 'materials' && (
          !materialsLoading && materials.length === 0 && !materialsSearch ? (
            <EmptyState title="No materials found" description="Add a material to get started" icon={<Layers className="w-8 h-8" />} />
          ) : (
            <DataTable
              columns={[
                {
                  key: 'material',
                  header: 'Material',
                  render: (mat) => (
                    <div>
                      <div className="font-medium text-gray-900">{mat.name}</div>
                      {mat.description && <div className="text-xs text-gray-500">{mat.description}</div>}
                    </div>
                  ),
                },
                { key: 'unit', header: 'Unit', hideOnMobile: true, render: (mat) => mat.unit || 'TON' },
                {
                  key: 'royalty_type',
                  header: 'Royalty Type',
                  hideOnMobile: true,
                  render: (mat) => (
                    <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${mat.royalty_type === 'PER_DUMPER' ? 'bg-orange-100 text-orange-700' : 'bg-blue-100 text-blue-700'}`}>
                      {mat.royalty_type === 'PER_DUMPER' ? 'Per Dumper' : 'Per Ton'}
                    </span>
                  ),
                },
                { key: 'rate', header: 'Royalty Rate', render: (mat) => royaltyLabel(mat.royalty_type, mat.royalty_rate) },
                {
                  key: 'status',
                  header: 'Status',
                  render: (mat) => (
                    <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${mat.is_active ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-600'}`}>
                      {mat.is_active ? 'Active' : 'Inactive'}
                    </span>
                  ),
                },
                ...(isAdmin
                  ? [{
                      key: 'actions',
                      header: 'Actions',
                      render: (mat: Material) => (
                        <button type="button" onClick={(e) => { e.stopPropagation(); openEditMaterial(mat); }} className="p-1 text-gray-400 hover:text-brand-600 rounded">
                          <Edit className="w-4 h-4" />
                        </button>
                      ),
                    }]
                  : []),
              ]}
              data={materials}
              total={materialsTotal}
              page={materialsPage}
              pageSize={materialsPageSize}
              onPageChange={setMaterialsPage}
              loading={materialsLoading}
              rowKey={(mat) => mat.id}
            />
          )
        )}

        {tab === 'suppliers' && (
          !suppliersLoading && suppliers.length === 0 && !suppliersSearch ? (
            <EmptyState title="No suppliers found" description="Add a supplier to get started" icon={<Building2 className="w-8 h-8" />} />
          ) : (
            <DataTable
              columns={[
                {
                  key: 'supplier',
                  header: 'Supplier',
                  render: (sup) => (
                    <div>
                      <div className="font-medium text-gray-900">{sup.name}</div>
                      {sup.address && <div className="text-xs text-gray-500">{sup.address}</div>}
                    </div>
                  ),
                },
                {
                  key: 'type',
                  header: 'Type',
                  hideOnMobile: true,
                  render: (sup) => (
                    <span className="inline-flex px-2 py-0.5 rounded-full text-xs font-medium bg-purple-100 text-purple-700">{sup.supplier_type.replace(/_/g, ' ')}</span>
                  ),
                },
                {
                  key: 'location',
                  header: 'Location',
                  hideOnMobile: true,
                  render: (sup) => sup.location || '—',
                },
                {
                  key: 'status',
                  header: 'Status',
                  render: (sup) => (
                    <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${sup.status === 'ACTIVE' ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-600'}`}>
                      {sup.status}
                    </span>
                  ),
                },
                ...(isAdmin
                  ? [{
                      key: 'actions',
                      header: 'Actions',
                      render: (sup: MaterialSupplier) => (
                        <div className="flex gap-2">
                          <button type="button" onClick={(e) => { e.stopPropagation(); openEditSupplier(sup); }} className="p-1 text-gray-400 hover:text-brand-600 rounded">
                            <Edit className="w-4 h-4" />
                          </button>
                          <button type="button" onClick={(e) => { e.stopPropagation(); handleDeleteSupplier(sup); }} className="p-1 text-gray-400 hover:text-red-600 rounded">
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      ),
                    }]
                  : []),
              ]}
              data={suppliers}
              total={suppliersTotal}
              page={suppliersPage}
              pageSize={suppliersPageSize}
              onPageChange={setSuppliersPage}
              loading={suppliersLoading}
              rowKey={(sup) => sup.id}
            />
          )
        )}

        {tab === 'rates' && (
          <div className="space-y-4">
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <h2 className="text-sm font-semibold text-gray-800 mb-3">Manage Zones ("Pulls")</h2>
              <div className="flex flex-wrap gap-2 mb-3">
                {zones.length === 0 && !rateLoading && (
                  <p className="text-sm text-gray-400">No zones yet — add one below.</p>
                )}
                {zones.map((z) => (
                  <span key={z.id} className="inline-flex items-center gap-1.5 pl-3 pr-1.5 py-1 rounded-full text-xs font-medium bg-brand-50 text-brand-800 border border-brand-100">
                    {z.name}
                    <button type="button" onClick={() => handleDeleteZone(z)} className="p-0.5 hover:bg-brand-100 rounded-full">
                      <X className="w-3 h-3" />
                    </button>
                  </span>
                ))}
              </div>
              <div className="flex gap-2 max-w-sm">
                <input
                  type="text"
                  value={newZoneName}
                  onChange={(e) => setNewZoneName(e.target.value)}
                  placeholder="e.g. Pull 116"
                  className="flex-1 px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
                  onKeyDown={(e) => e.key === 'Enter' && handleAddZone()}
                />
                <Button type="button" size="sm" variant="outline" loading={addingZone} onClick={handleAddZone} icon={<Plus className="w-4 h-4" />}>
                  Add Zone
                </Button>
              </div>
            </div>

            <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
              <div className="px-4 py-3 border-b border-gray-100">
                <h2 className="text-sm font-semibold text-gray-800">Rate Table — Rs. per unit</h2>
                <p className="text-xs text-gray-500 mt-0.5">Leave a cell blank if a material isn't priced in that zone.</p>
              </div>
              {rateLoading ? (
                <p className="px-4 py-8 text-center text-sm text-gray-400">Loading…</p>
              ) : zones.length === 0 || allMaterials.length === 0 ? (
                <p className="px-4 py-8 text-center text-sm text-gray-400">Add at least one zone and one material first.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm hdmc-table">
                    <thead>
                      <tr>
                        <th className="text-left">Material</th>
                        {zones.map((z) => (
                          <th key={z.id} className="text-center whitespace-nowrap">{z.name}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {allMaterials.map((mat) => (
                        <tr key={mat.id}>
                          <td className="font-medium text-gray-900 whitespace-nowrap">{mat.name}</td>
                          {zones.map((z) => (
                            <td key={z.id} className="text-center">
                              <input
                                type="number"
                                step="0.01"
                                value={rateGrid[cellKey(mat.id, z.id)] ?? ''}
                                onChange={(e) =>
                                  setRateGrid((g) => ({ ...g, [cellKey(mat.id, z.id)]: e.target.value }))
                                }
                                placeholder="—"
                                className="w-20 px-2 py-1 text-sm text-center border border-gray-200 rounded focus:outline-none focus:ring-2 focus:ring-brand-500"
                              />
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      <Modal open={showMaterialModal} onClose={() => setShowMaterialModal(false)} title={editingMaterial ? 'Edit Material' : 'Add Material'}>
        <form onSubmit={handleMaterialSubmit} className="space-y-4">
          <Input label="Material Name *" {...NAME_PROPS} value={materialForm.name} onChange={e => setMaterialForm(f => ({ ...f, name: e.target.value }))} required placeholder="e.g. Stone Boulder" />
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Description</label>
            <textarea value={materialForm.description} onChange={e => setMaterialForm(f => ({ ...f, description: e.target.value }))} rows={2} className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500" />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <Select
              label="Royalty Type"
              value={materialForm.royalty_type}
              onChange={e => setMaterialForm(f => ({ ...f, royalty_type: e.target.value }))}
              options={[{ value: 'PER_TON', label: 'Per Ton' }, { value: 'PER_DUMPER', label: 'Per Dumper' }]}
            />
            <CurrencyInput
              label={materialForm.royalty_type === 'PER_DUMPER' ? 'Royalty Rate (per dumper)' : 'Royalty Rate (per ton)'}
              value={materialForm.royalty_rate}
              onChange={(v) => setMaterialForm(f => ({ ...f, royalty_rate: v }))}
            />
          </div>
          <Select
            label="Unit"
            value={materialForm.unit}
            onChange={e => setMaterialForm(f => ({ ...f, unit: e.target.value }))}
            options={[{ value: 'TON', label: 'Ton' }, { value: 'KG', label: 'Kilogram' }, { value: 'CUBIC_METER', label: 'Cubic Meter' }, { value: 'DUMPER', label: 'Dumper (flat rate)' }]}
          />
          <div className="flex items-center gap-2">
            <input type="checkbox" id="mat-active" checked={materialForm.is_active} onChange={e => setMaterialForm(f => ({ ...f, is_active: e.target.checked }))} className="rounded" />
            <label htmlFor="mat-active" className="text-sm text-gray-700">Active</label>
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="outline" type="button" onClick={() => setShowMaterialModal(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>{editingMaterial ? 'Update' : 'Create'}</Button>
          </div>
        </form>
      </Modal>

      <Modal open={showSupplierModal} onClose={() => setShowSupplierModal(false)} title={editingSupplier ? 'Edit Supplier' : 'Add Supplier'}>
        <form onSubmit={handleSupplierSubmit} className="space-y-4">
          <Input label="Supplier Name *" {...NAME_PROPS} value={supplierForm.name} onChange={e => setSupplierForm(f => ({ ...f, name: e.target.value }))} required />
          <div className="grid grid-cols-2 gap-4">
            <Select
              label="Supplier Type"
              value={supplierForm.supplier_type}
              onChange={e => setSupplierForm(f => ({ ...f, supplier_type: e.target.value }))}
              options={[
                { value: 'SAND_SUPPLIER', label: 'Sand Supplier' },
                { value: 'CRUSH_PLANT', label: 'Crush Plant' },
                { value: 'BRICK_PLANT', label: 'Brick Plant' },
                { value: 'SOIL_SUPPLIER', label: 'Soil Supplier' },
                { value: 'BOULDER_SUPPLIER', label: 'Boulder Supplier' },
                { value: 'OTHER', label: 'Other' },
              ]}
            />
            <Input label="Location" value={supplierForm.location} onChange={e => setSupplierForm(f => ({ ...f, location: e.target.value }))} />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <Input label="Contact Person" value={supplierForm.contact_person} onChange={e => setSupplierForm(f => ({ ...f, contact_person: e.target.value }))} />
            <Input label="Phone" {...PHONE_PROPS} value={supplierForm.phone} onChange={e => setSupplierForm(f => ({ ...f, phone: e.target.value }))} />
          </div>
          <Input label="Address" value={supplierForm.address} onChange={e => setSupplierForm(f => ({ ...f, address: e.target.value }))} />
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="outline" type="button" onClick={() => setShowSupplierModal(false)}>Cancel</Button>
            <Button type="submit" loading={saving}>{editingSupplier ? 'Update' : 'Create'}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
