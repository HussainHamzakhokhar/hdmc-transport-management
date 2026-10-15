import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:hdmc_mobile/core/utils/formatters.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/entity_list_screen.dart';

class ContractorsScreen extends ConsumerWidget {
  const ContractorsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiServiceProvider);
    return EntityListScreen<Contractor>(
      title: 'Contractors',
      subtitle: 'Construction companies & clients',
      fetch: api.contractors,
      titleFor: (c) => c.name,
      subtitleFor: (c) =>
          [c.companyName, c.phone, c.email].where((v) => v != null && v.isNotEmpty).join(' · '),
      statusFor: (c) => c.status,
    );
  }
}
