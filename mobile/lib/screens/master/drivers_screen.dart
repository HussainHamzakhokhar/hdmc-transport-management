import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/entity_list_screen.dart';

class DriversScreen extends ConsumerWidget {
  const DriversScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiServiceProvider);
    return EntityListScreen<Driver>(
      title: 'Drivers',
      subtitle: 'Licensed drivers',
      fetch: api.drivers,
      titleFor: (d) => d.name,
      subtitleFor: (d) =>
          '${d.ownerName ?? 'Owner'} · ${d.phone ?? d.licenseNumber ?? '—'}',
      statusFor: (d) => d.status,
    );
  }
}
