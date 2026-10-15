import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'package:hdmc_mobile/core/constants/enums.dart';
import 'package:hdmc_mobile/core/theme/app_theme.dart';
import 'package:hdmc_mobile/core/utils/formatters.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/api_service.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';
import 'package:hdmc_mobile/widgets/stat_card.dart';
import 'package:hdmc_mobile/widgets/status_badge.dart';

class DashboardScreen extends ConsumerStatefulWidget {
  const DashboardScreen({super.key});

  @override
  ConsumerState<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends ConsumerState<DashboardScreen> {
  DashboardData? _data;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final user = ref.read(authProvider).user;
    if (user == null) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = await ref.read(apiServiceProvider).dashboard(user.role);
      if (mounted) setState(() => _data = data);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) return const LoadingView(message: 'Loading dashboard…');
    if (_error != null) return ErrorView(message: _error!, onRetry: _load);
    final stats = _data!.stats;

    return RefreshIndicator(
      onRefresh: _load,
      color: AppColors.accent,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          PageHeader(
            title: 'Dashboard',
            subtitle: Formatters.date(DateTime.now().toIso8601String()),
          ),
          GridView.count(
            crossAxisCount: 2,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            mainAxisSpacing: 12,
            crossAxisSpacing: 12,
            childAspectRatio: 1.35,
            children: [
              StatCard(
                title: "Today's Trips",
                value: '${stats.tripsToday}',
                icon: Icons.local_shipping_outlined,
                iconColor: AppColors.info,
              ),
              StatCard(
                title: 'Active Trips',
                value: '${stats.activeTrips}',
                icon: Icons.timeline,
                iconColor: AppColors.info,
              ),
              StatCard(
                title: 'Payment Pending',
                value: '${stats.paymentPendingTrips}',
                icon: Icons.schedule,
                iconColor: AppColors.warning,
              ),
              StatCard(
                title: 'Completed',
                value: '${stats.completedTrips}',
                icon: Icons.check_circle_outline,
                iconColor: AppColors.success,
              ),
            ],
          ),
          const SizedBox(height: 16),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Financial Summary',
                    style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
                  ),
                  const SizedBox(height: 12),
                  _financeRow('Gross Fare', stats.totalGrossFare),
                  _financeRow('Commission', stats.totalCommission),
                  _financeRow('Fuel', stats.totalFuel),
                  _financeRow('Royalty', stats.totalRoyalty),
                  _financeRow('Net Payments', stats.totalNetPayments),
                  _financeRow('Outstanding', stats.pendingPaymentsAmount),
                ],
              ),
            ),
          ),
          const SizedBox(height: 16),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text(
                'Recent Trips',
                style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
              ),
              TextButton(onPressed: () => context.go('/home/trips'), child: const Text('View all')),
            ],
          ),
          const SizedBox(height: 8),
          if (_data!.recentTrips.isEmpty)
            const EmptyView(message: 'No recent trips')
          else
            ..._data!.recentTrips.map((trip) => Card(
                  child: ListTile(
                    title: Text(trip.tripNumber, style: const TextStyle(fontWeight: FontWeight.w600)),
                    subtitle: Text(
                      '${Formatters.date(trip.tripDate)} · ${trip.vehicleNumber ?? '—'}',
                    ),
                    trailing: StatusBadge(status: trip.tripStatus, compact: true),
                    onTap: () => context.push('/home/trips/${trip.id}'),
                  ),
                )),
        ],
      ),
    );
  }

  Widget _financeRow(String label, double value) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(label, style: const TextStyle(color: AppColors.textMuted)),
            Text(Formatters.currency(value), style: const TextStyle(fontWeight: FontWeight.w600)),
          ],
        ),
      );
}
