import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/entity_list_screen.dart';

class DumperOwnersScreen extends ConsumerWidget {
  const DumperOwnersScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiServiceProvider);
    return EntityListScreen<DumperOwner>(
      title: 'Dumper Owners',
      subtitle: 'Vehicle fleet owners',
      fetch: api.dumperOwners,
      titleFor: (o) => o.name,
      subtitleFor: (o) => o.phone ?? o.email ?? o.address ?? '—',
      statusFor: (o) => o.status,
    );
  }
}
