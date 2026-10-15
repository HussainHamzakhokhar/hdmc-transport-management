import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/widgets/paginated_list_view.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';
import 'package:hdmc_mobile/widgets/status_badge.dart';

typedef EntityFetcher<T> = Future<PaginatedResponse<T>> Function(ListParams params);
typedef EntityTitle<T> = String Function(T item);
typedef EntitySubtitle<T> = String Function(T item);

class EntityListScreen<T> extends ConsumerWidget {
  const EntityListScreen({
    super.key,
    required this.title,
    required this.subtitle,
    required this.fetch,
    required this.titleFor,
    required this.subtitleFor,
    this.statusFor,
    this.emptyMessage = 'No records found',
    this.onTap,
  });

  final String title;
  final String subtitle;
  final EntityFetcher<T> fetch;
  final EntityTitle<T> titleFor;
  final EntitySubtitle<T> subtitleFor;
  final String Function(T item)? statusFor;
  final String emptyMessage;
  final void Function(T item)? onTap;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Column(
      children: [
        PageHeader(title: title, subtitle: subtitle),
        Expanded(
          child: PaginatedListView<T>(
            fetch: fetch,
            emptyMessage: emptyMessage,
            onItemTap: onTap,
            itemBuilder: (context, item) => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        titleFor(item),
                        style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
                      ),
                    ),
                    if (statusFor != null)
                      StatusBadge(status: statusFor!(item), compact: true),
                  ],
                ),
                const SizedBox(height: 6),
                Text(subtitleFor(item), style: const TextStyle(fontSize: 13)),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
