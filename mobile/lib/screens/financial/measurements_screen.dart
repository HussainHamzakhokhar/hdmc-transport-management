import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'package:hdmc_mobile/core/utils/formatters.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/paginated_list_view.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';
import 'package:hdmc_mobile/widgets/status_badge.dart';

class MeasurementsScreen extends ConsumerWidget {
  const MeasurementsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Column(
      children: [
        const PageHeader(
          title: 'Measurements',
          subtitle: 'Trips pending weighbridge verification',
        ),
        Expanded(
          child: PaginatedListView<Trip>(
            fetch: (params) => ref.read(apiServiceProvider).trips(
                  params: {...params, 'trip_status': 'REACHED'},
                ),
            emptyMessage: 'No trips awaiting measurement',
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
                if (trip.grossWeightKg != null)
                  Text(
                    'Gross: ${Formatters.weightKg(trip.grossWeightKg)} · Net: ${Formatters.weightKg(trip.netWeightKg)}',
                    style: const TextStyle(fontSize: 13),
                  ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
