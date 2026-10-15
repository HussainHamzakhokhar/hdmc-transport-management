import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'package:hdmc_mobile/core/constants/enums.dart';
import 'package:hdmc_mobile/core/utils/formatters.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/api_service.dart';
import 'package:hdmc_mobile/widgets/paginated_list_view.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';
import 'package:hdmc_mobile/widgets/status_badge.dart';

class TripsListScreen extends ConsumerStatefulWidget {
  const TripsListScreen({super.key, this.filters = const {}});

  final ListParams filters;

  @override
  ConsumerState<TripsListScreen> createState() => _TripsListScreenState();
}

class _TripsListScreenState extends ConsumerState<TripsListScreen> {
  String? _statusFilter;

  @override
  Widget build(BuildContext context) {
    final filters = {
      ...widget.filters,
      if (_statusFilter != null) 'trip_status': _statusFilter,
    };

    return Column(
      children: [
        PageHeader(
          title: 'Trips',
          subtitle: 'Builty & lifecycle tracking',
          actions: [
            PopupMenuButton<String?>(
              icon: const Icon(Icons.filter_list),
              onSelected: (v) => setState(() => _statusFilter = v),
              itemBuilder: (_) => [
                const PopupMenuItem(value: null, child: Text('All statuses')),
                ...TripStatus.values.map(
                  (s) => PopupMenuItem(value: s.value, child: Text(s.label)),
                ),
              ],
            ),
          ],
        ),
        Expanded(
          child: PaginatedListView<Trip>(
            fetch: (params) => ref.read(apiServiceProvider).trips(params: params),
            filters: filters,
            onItemTap: (trip) => context.push('/home/trips/${trip.id}'),
            itemBuilder: (context, trip) => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        trip.tripNumber,
                        style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
                      ),
                    ),
                    StatusBadge(status: trip.tripStatus, compact: true),
                  ],
                ),
                const SizedBox(height: 6),
                Text(
                  '${Formatters.date(trip.tripDate)} · ${trip.builtyNumber ?? 'No builty'}',
                  style: const TextStyle(fontSize: 13),
                ),
                if (trip.vehicleNumber != null)
                  Text('Vehicle: ${trip.vehicleNumber}', style: const TextStyle(fontSize: 13)),
                if (trip.materialName != null)
                  Text('Material: ${trip.materialName}', style: const TextStyle(fontSize: 13)),
                if (trip.grossFare != null)
                  Text(
                    Formatters.currency(trip.grossFare),
                    style: const TextStyle(fontWeight: FontWeight.w600),
                  ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
