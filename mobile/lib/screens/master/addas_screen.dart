import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/entity_list_screen.dart';

class AddasScreen extends ConsumerWidget {
  const AddasScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiServiceProvider);
    return EntityListScreen<Adda>(
      title: 'Addas',
      subtitle: 'Loading points & yards',
      fetch: api.addas,
      titleFor: (a) => a.name,
      subtitleFor: (a) => a.location ?? a.contactPerson ?? '—',
      statusFor: (a) => a.status,
    );
  }
}
