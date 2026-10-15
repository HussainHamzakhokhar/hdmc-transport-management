import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:uuid/uuid.dart';

import 'package:hdmc_mobile/core/constants/enums.dart';
import 'package:hdmc_mobile/core/theme/app_theme.dart';
import 'package:hdmc_mobile/core/utils/formatters.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/form_widgets.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';
import 'package:hdmc_mobile/widgets/status_badge.dart';

const _statusProgression = [
  'DRAFT',
  'ASSIGNED',
  'BUILTY_ISSUED',
  'LOADING',
  'LOADED',
  'ON_ROUTE',
  'REACHED',
  'MEASUREMENT_VERIFIED',
  'PAYMENT_PENDING',
  'PAID',
  'COMPLETED',
];

class TripDetailScreen extends ConsumerStatefulWidget {
  const TripDetailScreen({super.key, required this.tripId});

  final String tripId;

  @override
  ConsumerState<TripDetailScreen> createState() => _TripDetailScreenState();
}

class _TripDetailScreenState extends ConsumerState<TripDetailScreen> {
  TripAggregate? _trip;
  bool _loading = true;
  bool _updating = false;
  String? _error;
  String? _selectedStatus;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final trip = await ref.read(apiServiceProvider).tripDetail(widget.tripId);
      if (mounted) {
        setState(() {
          _trip = trip;
          _selectedStatus = trip.tripStatus;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  bool get _canManage {
    final role = ref.read(authProvider).user?.role;
    return role == UserRole.superAdmin || role == UserRole.addaManager;
  }

  Future<void> _transition(String toStatus, {bool adminOverride = false}) async {
    setState(() => _updating = true);
    try {
      await ref.read(apiServiceProvider).transitionTrip(
            widget.tripId,
            toStatus,
            adminOverride: adminOverride,
          );
      await _load();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Status updated to ${toStatus.replaceAll('_', ' ')}')),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(e.toString()), backgroundColor: AppColors.danger),
        );
      }
    } finally {
      if (mounted) setState(() => _updating = false);
    }
  }

  Future<void> _advanceStatus() async {
    final trip = _trip;
    if (trip == null) return;
    final idx = _statusProgression.indexOf(trip.tripStatus);
    if (idx < 0 || idx >= _statusProgression.length - 1) return;
    await _transition(_statusProgression[idx + 1]);
  }

  Future<void> _verifyMeasurement(String measurementId) async {
    setState(() => _updating = true);
    try {
      await ref.read(apiServiceProvider).verifyMeasurement(measurementId);
      await _load();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(e.toString()), backgroundColor: AppColors.danger),
        );
      }
    } finally {
      if (mounted) setState(() => _updating = false);
    }
  }

  Future<void> _cancelTrip() async {
    final ok = await ConfirmDialog.show(
      context,
      title: 'Cancel trip',
      message: 'This will cancel trip ${_trip?.tripNumber}. Continue?',
      confirmLabel: 'Cancel trip',
      destructive: true,
    );
    if (!ok) return;
    setState(() => _updating = true);
    try {
      await ref.read(apiServiceProvider).cancelTrip(widget.tripId);
      if (mounted) context.pop();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(e.toString()), backgroundColor: AppColors.danger),
        );
      }
    } finally {
      if (mounted) setState(() => _updating = false);
    }
  }

  Future<void> _openDocument(String? url) async {
    if (url == null) return;
    final absolute = ref.read(apiServiceProvider).absoluteUrl(url);
    final uri = Uri.parse(absolute);
    if (await canLaunchUrl(uri)) {
      await launchUrl(uri, mode: LaunchMode.externalApplication);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(_trip?.tripNumber ?? 'Trip'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => context.pop(),
        ),
        actions: [
          if (_canManage && _trip != null && _trip!.tripStatus != 'CANCELLED')
            IconButton(
              icon: const Icon(Icons.cancel_outlined),
              onPressed: _updating ? null : _cancelTrip,
            ),
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: _loading ? null : _load,
          ),
        ],
      ),
      body: _loading
          ? const LoadingView(message: 'Loading trip…')
          : _error != null
              ? ErrorView(message: _error!, onRetry: _load)
              : _trip == null
                  ? const EmptyView(message: 'Trip not found')
                  : RefreshIndicator(
                      onRefresh: _load,
                      color: AppColors.accent,
                      child: ListView(
                        padding: const EdgeInsets.all(16),
                        children: [
                          _headerCard(_trip!),
                          const SizedBox(height: 12),
                          if (_canManage) _statusCard(_trip!),
                          const SizedBox(height: 12),
                          _infoCard('Route & parties', Icons.map_outlined, _trip!),
                          const SizedBox(height: 12),
                          _financialCard(_trip!),
                          const SizedBox(height: 12),
                          _sectionCard(
                            'Measurements',
                            Icons.scale_outlined,
                            _trip!.measurements.isEmpty
                                ? [const Text('No measurements')]
                                : _trip!.measurements.map((m) => _measurementTile(m)).toList(),
                          ),
                          const SizedBox(height: 12),
                          _sectionCard(
                            'Royalty',
                            Icons.receipt_long_outlined,
                            _trip!.royalties.isEmpty
                                ? [Text('Status: ${_trip!.royaltyStatus}')]
                                : _trip!.royalties
                                    .map(
                                      (r) => ListTile(
                                        dense: true,
                                        contentPadding: EdgeInsets.zero,
                                        title: Text(Formatters.currency(r.amount)),
                                        subtitle: Text('${r.status} · ${r.paidBy ?? '—'}'),
                                      ),
                                    )
                                    .toList(),
                          ),
                          const SizedBox(height: 12),
                          _sectionCard(
                            'Fuel',
                            Icons.local_gas_station_outlined,
                            _trip!.fuelRecords.isEmpty
                                ? [Text('Total: ${Formatters.currency(_trip!.fuelAmount)}')]
                                : _trip!.fuelRecords
                                    .map(
                                      (f) => ListTile(
                                        dense: true,
                                        contentPadding: EdgeInsets.zero,
                                        title: Text(Formatters.currency(f.amount)),
                                        subtitle: Text(
                                          '${f.liters ?? '—'} L · ${f.station ?? '—'}',
                                        ),
                                      ),
                                    )
                                    .toList(),
                          ),
                          const SizedBox(height: 12),
                          _paymentsCard(_trip!),
                          const SizedBox(height: 12),
                          _sectionCard(
                            'Documents',
                            Icons.attach_file,
                            _trip!.documents.isEmpty
                                ? [const Text('No documents uploaded')]
                                : _trip!.documents
                                    .map(
                                      (d) => ListTile(
                                        dense: true,
                                        contentPadding: EdgeInsets.zero,
                                        leading: const Icon(Icons.description_outlined),
                                        title: Text(d.fileName ?? d.documentType),
                                        subtitle: Text(d.documentType),
                                        trailing: const Icon(Icons.open_in_new, size: 18),
                                        onTap: () => _openDocument(d.downloadUrl),
                                      ),
                                    )
                                    .toList(),
                          ),
                          if (_trip!.auditTrail.isNotEmpty) ...[
                            const SizedBox(height: 12),
                            _sectionCard(
                              'Audit trail',
                              Icons.history,
                              _trip!.auditTrail
                                  .take(10)
                                  .map(
                                    (a) => ListTile(
                                      dense: true,
                                      contentPadding: EdgeInsets.zero,
                                      title: Text('${a.action} · ${a.entityType}'),
                                      subtitle: Text(
                                        '${a.userName ?? 'System'} · ${Formatters.dateTime(a.createdAt)}',
                                      ),
                                    ),
                                  )
                                  .toList(),
                            ),
                          ],
                        ],
                      ),
                    ),
    );
  }

  Widget _headerCard(TripAggregate trip) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    trip.tripNumber,
                    style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 20),
                  ),
                ),
                StatusBadge(status: trip.tripStatus),
              ],
            ),
            const SizedBox(height: 8),
            Text('${Formatters.date(trip.tripDate)} · Builty: ${trip.builtyNumber ?? '—'}'),
            Text('Payment: ${trip.paymentStatus} · Royalty: ${trip.royaltyStatus}'),
          ],
        ),
      ),
    );
  }

  Widget _statusCard(TripAggregate trip) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text('Status', style: TextStyle(fontWeight: FontWeight.w700)),
            const SizedBox(height: 8),
            HdmcDropdown<String>(
              label: 'Transition to',
              value: _selectedStatus,
              items: _statusProgression
                  .map((s) => DropdownMenuItem(value: s, child: Text(s.replaceAll('_', ' '))))
                  .toList(),
              onChanged: _updating ? null : (v) => setState(() => _selectedStatus = v),
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton(
                    onPressed: _updating || _selectedStatus == null
                        ? null
                        : () => _transition(_selectedStatus!),
                    child: const Text('Apply status'),
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: ElevatedButton(
                    onPressed: _updating ? null : _advanceStatus,
                    child: const Text('Next step'),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _infoCard(String title, IconData icon, Trip trip) {
    return _sectionCard(title, icon, [
      _infoRow('Contractor', trip.contractorName),
      _infoRow('Adda', trip.addaName),
      _infoRow('Vehicle', trip.vehicleNumber),
      _infoRow('Driver', trip.driverName),
      _infoRow('Material', trip.materialName),
      _infoRow('Loading', trip.loadingPoint),
      _infoRow('Destination', trip.destination),
      if (trip.notes != null) _infoRow('Notes', trip.notes),
    ]);
  }

  Widget _financialCard(Trip trip) {
    return _sectionCard('Financials', Icons.payments_outlined, [
      _infoRow('Gross fare', Formatters.currency(trip.grossFare)),
      _infoRow('Royalty', Formatters.currency(trip.royaltyAmount)),
      _infoRow('Fuel', Formatters.currency(trip.fuelAmount)),
      _infoRow('Commission', Formatters.currency(trip.commissionAmount)),
      _infoRow('Net dumper payment', Formatters.currency(trip.netDumperPayment)),
      _infoRow('Net weight', Formatters.weightKg(trip.netWeightKg)),
      _infoRow('Net tons', Formatters.tons(trip.netTons)),
    ]);
  }

  Widget _paymentsCard(TripAggregate trip) {
    return _sectionCard(
      'Payments',
      Icons.account_balance_wallet_outlined,
      trip.payments.isEmpty
          ? [const Text('No payments recorded')]
          : [
              ...trip.payments.map(
                (p) => ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  title: Text(Formatters.currency(p.netAmount)),
                  subtitle: Text(
                    'Paid ${Formatters.currency(p.paidAmount)} · Remaining ${Formatters.currency(p.remainingAmount)}',
                  ),
                  trailing: StatusBadge(status: p.status, compact: true),
                ),
              ),
              if (_canManage)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: OutlinedButton(
                    onPressed: _updating ? null : () => _recordPayment(trip),
                    child: const Text('Record payment'),
                  ),
                ),
            ],
    );
  }

  Future<void> _recordPayment(TripAggregate trip) async {
    final amountController = TextEditingController(
      text: trip.netDumperPayment?.toStringAsFixed(0) ?? '',
    );
    final paidController = TextEditingController(
      text: trip.netDumperPayment?.toStringAsFixed(0) ?? '',
    );

    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Record payment'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            HdmcTextField(label: 'Net amount', controller: amountController, keyboardType: TextInputType.number),
            const SizedBox(height: 8),
            HdmcTextField(label: 'Paid amount', controller: paidController, keyboardType: TextInputType.number),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Save')),
        ],
      ),
    );

    if (ok != true) return;

    final net = double.tryParse(amountController.text) ?? 0;
    final paid = double.tryParse(paidController.text) ?? 0;

    setState(() => _updating = true);
    try {
      await ref.read(apiServiceProvider).createTripPayment(
            trip.id,
            {
              'gross_amount': trip.grossFare ?? net,
              'net_amount': net,
              'paid_amount': paid,
              'remaining_amount': net - paid,
              'status': paid >= net ? 'PAID' : paid > 0 ? 'PARTIAL' : 'PENDING',
            },
            idempotencyKey: const Uuid().v4(),
          );
      await _load();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(e.toString()), backgroundColor: AppColors.danger),
        );
      }
    } finally {
      if (mounted) setState(() => _updating = false);
    }
  }

  Widget _measurementTile(Measurement m) {
    return ListTile(
      dense: true,
      contentPadding: EdgeInsets.zero,
      title: Text(
        'Gross ${Formatters.weightKg(m.grossWeightKg)} · Net ${Formatters.weightKg(m.netWeightKg)}',
      ),
      subtitle: Text('${m.verificationStatus ?? 'PENDING'} · ${m.vehicleNumber ?? '—'}'),
      trailing: _canManage && m.verificationStatus != 'VERIFIED'
          ? TextButton(
              onPressed: _updating ? null : () => _verifyMeasurement(m.id),
              child: const Text('Verify'),
            )
          : null,
    );
  }

  Widget _sectionCard(String title, IconData icon, List<Widget> children) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(icon, size: 18, color: AppColors.info),
                const SizedBox(width: 8),
                Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
              ],
            ),
            const SizedBox(height: 8),
            ...children,
          ],
        ),
      ),
    );
  }

  Widget _infoRow(String label, String? value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 120,
            child: Text(label, style: const TextStyle(color: AppColors.textMuted, fontSize: 13)),
          ),
          Expanded(child: Text(value ?? '—', style: const TextStyle(fontSize: 13))),
        ],
      ),
    );
  }
}
