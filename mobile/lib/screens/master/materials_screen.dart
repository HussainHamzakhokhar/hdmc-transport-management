import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:hdmc_mobile/core/utils/formatters.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/entity_list_screen.dart';

class MaterialsScreen extends ConsumerWidget {
  const MaterialsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiServiceProvider);
    return EntityListScreen<Material>(
      title: 'Materials',
      subtitle: 'Material types & royalty rates',
      fetch: api.materials,
      titleFor: (m) => m.name,
      subtitleFor: (m) =>
          '${m.royaltyType} · ${m.royaltyRate != null ? Formatters.currency(m.royaltyRate) : '—'} / ${m.unit}',
      statusFor: (m) => m.isActive ? 'ACTIVE' : 'INACTIVE',
    );
  }
}
