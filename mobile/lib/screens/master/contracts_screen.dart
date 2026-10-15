import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:hdmc_mobile/core/utils/formatters.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/entity_list_screen.dart';

class ContractsScreen extends ConsumerWidget {
  const ContractsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiServiceProvider);
    return EntityListScreen<Contract>(
      title: 'Contracts',
      subtitle: 'Active projects & agreements',
      fetch: api.contracts,
      titleFor: (c) => c.contractNumber,
      subtitleFor: (c) =>
          '${c.projectName} · ${c.contractorName ?? 'Contractor'} · ${c.farePerTrip != null ? Formatters.currency(c.farePerTrip) : '—'}',
      statusFor: (c) => c.status,
    );
  }
}
