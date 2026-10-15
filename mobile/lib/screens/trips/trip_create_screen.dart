import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'package:hdmc_mobile/core/theme/app_theme.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/form_widgets.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';

class TripCreateScreen extends ConsumerStatefulWidget {
  const TripCreateScreen({super.key});

  @override
  ConsumerState<TripCreateScreen> createState() => _TripCreateScreenState();
}

class _TripCreateScreenState extends ConsumerState<TripCreateScreen> {
  final _formKey = GlobalKey<FormState>();
  bool _loadingLookups = true;
  bool _saving = false;
  String? _error;

  List<Contractor> _contractors = [];
  List<Adda> _addas = [];
  List<DumperOwner> _owners = [];
  List<Dumper> _dumpers = [];
  List<Driver> _drivers = [];
  List<Material> _materials = [];
  List<MaterialSupplier> _suppliers = [];
  List<Contract> _contracts = [];

  String? _contractorId;
  String? _contractId;
  String? _addaId;
  String? _dumperOwnerId;
  String? _dumperId;
  String? _driverId;
  String? _materialId;
  String? _supplierId;
  String? _royaltyPaidBy;

  final _tripDate = TextEditingController(
    text: DateTime.now().toIso8601String().split('T').first,
  );
  final _builtyNumber = TextEditingController();
  final _loadingPoint = TextEditingController();
  final _destination = TextEditingController();
  final _grossFare = TextEditingController();
  final _royaltyAmount = TextEditingController();
  final _fuelAmount = TextEditingController();
  final _commissionAmount = TextEditingController();
  final _notes = TextEditingController();

  @override
  void initState() {
    super.initState();
    _loadLookups();
  }

  @override
  void dispose() {
    _tripDate.dispose();
    _builtyNumber.dispose();
    _loadingPoint.dispose();
    _destination.dispose();
    _grossFare.dispose();
    _royaltyAmount.dispose();
    _fuelAmount.dispose();
    _commissionAmount.dispose();
    _notes.dispose();
    super.dispose();
  }

  Future<void> _loadLookups() async {
    setState(() => _loadingLookups = true);
    try {
      const params = {'page': 1, 'page_size': 100};
      final api = ref.read(apiServiceProvider);
      final results = await Future.wait([
        api.contractors(params: params),
        api.addas(params: params),
        api.dumperOwners(params: params),
        api.dumpers(params: params),
        api.drivers(params: params),
        api.materials(params: params),
        api.suppliers(params: params),
        api.contracts(params: params),
      ]);
      if (mounted) {
        setState(() {
          _contractors = (results[0] as PaginatedResponse<Contractor>).items;
          _addas = (results[1] as PaginatedResponse<Adda>).items;
          _owners = (results[2] as PaginatedResponse<DumperOwner>).items;
          _dumpers = (results[3] as PaginatedResponse<Dumper>).items;
          _drivers = (results[4] as PaginatedResponse<Driver>).items;
          _materials = (results[5] as PaginatedResponse<Material>).items;
          _suppliers = (results[6] as PaginatedResponse<MaterialSupplier>).items;
          _contracts = (results[7] as PaginatedResponse<Contract>).items;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loadingLookups = false);
    }
  }

  void _onContractChanged(String? id) {
    setState(() {
      _contractId = id;
      if (id == null) return;
      final c = _contracts.firstWhere((c) => c.id == id);
      _contractorId = c.contractorId;
      _addaId = c.addaId ?? _addaId;
      _materialId = c.materialId ?? _materialId;
      _supplierId = c.supplierId ?? _supplierId;
      if (c.destination != null) _destination.text = c.destination!;
      if (c.farePerTrip != null) _grossFare.text = c.farePerTrip!.toStringAsFixed(0);
    });
  }

  void _onMaterialChanged(String? id) {
    setState(() {
      _materialId = id;
      if (id == null) return;
      final m = _materials.firstWhere((m) => m.id == id);
      if (m.royaltyType == 'PER_DUMPER' && m.royaltyRate != null) {
        _royaltyAmount.text = m.royaltyRate!.toStringAsFixed(0);
      }
    });
  }

  void _onDumperChanged(String? id) {
    setState(() {
      _dumperId = id;
      if (id == null) return;
      final d = _dumpers.firstWhere((d) => d.id == id);
      _dumperOwnerId = d.ownerId;
    });
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      final data = <String, dynamic>{
        'trip_date': _tripDate.text.trim(),
        if (_builtyNumber.text.isNotEmpty) 'builty_number': _builtyNumber.text.trim(),
        if (_contractorId != null) 'contractor_id': _contractorId,
        if (_contractId != null) 'contract_id': _contractId,
        if (_addaId != null) 'adda_id': _addaId,
        if (_dumperOwnerId != null) 'dumper_owner_id': _dumperOwnerId,
        if (_dumperId != null) 'dumper_id': _dumperId,
        if (_driverId != null) 'driver_id': _driverId,
        if (_materialId != null) 'material_id': _materialId,
        if (_supplierId != null) 'supplier_id': _supplierId,
        if (_loadingPoint.text.isNotEmpty) 'loading_point': _loadingPoint.text.trim(),
        if (_destination.text.isNotEmpty) 'destination': _destination.text.trim(),
        if (_grossFare.text.isNotEmpty) 'gross_fare': double.tryParse(_grossFare.text),
        if (_royaltyAmount.text.isNotEmpty) 'royalty_amount': double.tryParse(_royaltyAmount.text),
        if (_royaltyPaidBy != null) 'royalty_paid_by': _royaltyPaidBy,
        if (_fuelAmount.text.isNotEmpty) 'fuel_amount': double.tryParse(_fuelAmount.text),
        if (_commissionAmount.text.isNotEmpty) 'commission_amount': double.tryParse(_commissionAmount.text),
        if (_notes.text.isNotEmpty) 'notes': _notes.text.trim(),
      };
      final trip = await ref.read(apiServiceProvider).createTrip(data);
      if (mounted) context.go('/home/trips/${trip.id}');
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('New Trip'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => context.pop(),
        ),
      ),
      body: _loadingLookups
          ? const LoadingView(message: 'Loading form data…')
          : Form(
              key: _formKey,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (_error != null)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: Text(_error!, style: const TextStyle(color: AppColors.danger)),
                    ),
                  HdmcTextField(
                    label: 'Trip date',
                    controller: _tripDate,
                    validator: (v) => v == null || v.isEmpty ? 'Required' : null,
                  ),
                  const SizedBox(height: 12),
                  HdmcTextField(label: 'Builty number', controller: _builtyNumber),
                  const SizedBox(height: 12),
                  _dropdown('Contract', _contractId, _contracts.map((c) => MapEntry(c.id, c.contractNumber)).toList(), _onContractChanged),
                  const SizedBox(height: 12),
                  _dropdown('Contractor', _contractorId, _contractors.map((c) => MapEntry(c.id, c.name)).toList(), (v) => setState(() => _contractorId = v)),
                  const SizedBox(height: 12),
                  _dropdown('Adda', _addaId, _addas.map((a) => MapEntry(a.id, a.name)).toList(), (v) => setState(() => _addaId = v)),
                  const SizedBox(height: 12),
                  _dropdown('Dumper', _dumperId, _dumpers.map((d) => MapEntry(d.id, d.vehicleNumber)).toList(), _onDumperChanged),
                  const SizedBox(height: 12),
                  _dropdown('Dumper owner', _dumperOwnerId, _owners.map((o) => MapEntry(o.id, o.name)).toList(), (v) => setState(() => _dumperOwnerId = v)),
                  const SizedBox(height: 12),
                  _dropdown('Driver', _driverId, _drivers.map((d) => MapEntry(d.id, d.name)).toList(), (v) => setState(() => _driverId = v)),
                  const SizedBox(height: 12),
                  _dropdown('Material', _materialId, _materials.map((m) => MapEntry(m.id, m.name)).toList(), _onMaterialChanged),
                  const SizedBox(height: 12),
                  _dropdown('Supplier', _supplierId, _suppliers.map((s) => MapEntry(s.id, s.name)).toList(), (v) => setState(() => _supplierId = v)),
                  const SizedBox(height: 12),
                  HdmcTextField(label: 'Loading point', controller: _loadingPoint),
                  const SizedBox(height: 12),
                  HdmcTextField(label: 'Destination', controller: _destination),
                  const SizedBox(height: 12),
                  HdmcTextField(label: 'Gross fare (PKR)', controller: _grossFare, keyboardType: TextInputType.number),
                  const SizedBox(height: 12),
                  HdmcTextField(label: 'Royalty amount', controller: _royaltyAmount, keyboardType: TextInputType.number),
                  const SizedBox(height: 12),
                  HdmcDropdown<String>(
                    label: 'Royalty paid by',
                    value: _royaltyPaidBy,
                    items: const [
                      DropdownMenuItem(value: 'ADDA_MANAGER', child: Text('Adda Manager')),
                      DropdownMenuItem(value: 'CONTRACTOR', child: Text('Contractor')),
                    ],
                    onChanged: (v) => setState(() => _royaltyPaidBy = v),
                  ),
                  const SizedBox(height: 12),
                  HdmcTextField(label: 'Fuel amount', controller: _fuelAmount, keyboardType: TextInputType.number),
                  const SizedBox(height: 12),
                  HdmcTextField(label: 'Commission amount', controller: _commissionAmount, keyboardType: TextInputType.number),
                  const SizedBox(height: 12),
                  HdmcTextField(label: 'Notes', controller: _notes, maxLines: 3),
                  const SizedBox(height: 24),
                  ElevatedButton(
                    onPressed: _saving ? null : _submit,
                    child: _saving
                        ? const SizedBox(
                            width: 20,
                            height: 20,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Text('Create Trip'),
                  ),
                ],
              ),
            ),
    );
  }

  Widget _dropdown(
    String label,
    String? value,
    List<MapEntry<String, String>> options,
    ValueChanged<String?> onChanged,
  ) {
    return HdmcDropdown<String>(
      label: label,
      value: value,
      items: [
        const DropdownMenuItem(value: null, child: Text('— Select —')),
        ...options.map((e) => DropdownMenuItem(value: e.key, child: Text(e.value))),
      ],
      onChanged: onChanged,
    );
  }
}
