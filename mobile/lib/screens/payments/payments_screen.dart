import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'package:hdmc_mobile/core/utils/formatters.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/paginated_list_view.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';
import 'package:hdmc_mobile/widgets/status_badge.dart';

class PaymentsScreen extends ConsumerWidget {
  const PaymentsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Column(
      children: [
        const PageHeader(
          title: 'Payments',
          subtitle: 'Disbursements & balances',
        ),
        Expanded(
          child: PaginatedListView<Payment>(
            fetch: (params) => ref.read(apiServiceProvider).payments(params: params),
            emptyMessage: 'No payments found',
            onItemTap: (payment) => context.push('/home/trips/${payment.tripId}'),
            itemBuilder: (context, payment) => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        payment.tripNumber ?? 'Trip ${payment.tripId}',
                        style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
                      ),
                    ),
                    StatusBadge(status: payment.status, compact: true),
                  ],
                ),
                const SizedBox(height: 6),
                if (payment.partyName != null)
                  Text(payment.partyName!, style: const TextStyle(fontSize: 13)),
                Text(
                  'Net: ${Formatters.currency(payment.netAmount)} · Paid: ${Formatters.currency(payment.paidAmount)}',
                  style: const TextStyle(fontSize: 13),
                ),
                if (payment.remainingAmount != null && payment.remainingAmount! > 0)
                  Text(
                    'Remaining: ${Formatters.currency(payment.remainingAmount)}',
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
