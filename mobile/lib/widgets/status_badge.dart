import 'package:flutter/material.dart';
import 'package:hdmc_mobile/core/constants/enums.dart';
import 'package:hdmc_mobile/core/theme/app_theme.dart';

class StatusBadge extends StatelessWidget {
  const StatusBadge({super.key, required this.status, this.compact = false});

  final String status;
  final bool compact;

  Color get _color {
    final upper = status.toUpperCase();
    if (upper.contains('CANCEL') || upper.contains('REJECT') || upper.contains('ERROR')) {
      return AppColors.danger;
    }
    if (upper.contains('PAID') ||
        upper.contains('COMPLETED') ||
        upper.contains('VERIFIED') ||
        upper.contains('ACTIVE')) {
      return AppColors.success;
    }
    if (upper.contains('PENDING') ||
        upper.contains('DRAFT') ||
        upper.contains('PARTIAL')) {
      return AppColors.warning;
    }
    if (upper.contains('ROUTE') ||
        upper.contains('LOADING') ||
        upper.contains('LOADED') ||
        upper.contains('ASSIGNED') ||
        upper.contains('REACHED')) {
      return AppColors.info;
    }
    return AppColors.textMuted;
  }

  @override
  Widget build(BuildContext context) {
    final label = status.replaceAll('_', ' ');
    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: compact ? 8 : 10,
        vertical: compact ? 2 : 4,
      ),
      decoration: BoxDecoration(
        color: _color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: _color.withValues(alpha: 0.35)),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: _color,
          fontSize: compact ? 11 : 12,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }
}

class TripStatusBadge extends StatelessWidget {
  const TripStatusBadge({super.key, required this.status});

  final TripStatus? status;

  @override
  Widget build(BuildContext context) {
    return StatusBadge(status: status?.value ?? 'UNKNOWN');
  }
}
