import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'package:hdmc_mobile/core/utils/formatters.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/paginated_list_view.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';
import 'package:hdmc_mobile/widgets/status_badge.dart';

class RoyaltyScreen extends ConsumerWidget {
  const RoyaltyScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Column(
      children: [
        const PageHeader(
          title: 'Royalty',
          subtitle: 'Trips with royalty records',
        ),
        Expanded(
          child: PaginatedListView<Trip>(
            fetch: (params) => ref.read(apiServiceProvider).trips(params: params),
            emptyMessage: 'No royalty records',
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
                    StatusBadge(status: trip.royaltyStatus, compact: true),
                  ],
                ),
                const SizedBox(height: 6),
                Text(
                  '${Formatters.date(trip.tripDate)} · ${trip.materialName ?? '—'}',
                  style: const TextStyle(fontSize: 13),
                ),
                if (trip.royaltyAmount != null)
                  Text(
                    Formatters.currency(trip.royaltyAmount),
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
