import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:share_plus/share_plus.dart';
import 'package:url_launcher/url_launcher.dart';

import 'package:hdmc_mobile/core/constants/enums.dart';
import 'package:hdmc_mobile/core/theme/app_theme.dart';
import 'package:hdmc_mobile/core/utils/formatters.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/form_widgets.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';

class ReportsScreen extends ConsumerStatefulWidget {
  const ReportsScreen({super.key});

  @override
  ConsumerState<ReportsScreen> createState() => _ReportsScreenState();
}

class _ReportsScreenState extends ConsumerState<ReportsScreen> {
  ReportType _selected = ReportType.dailyTrips;
  final _dateFrom = TextEditingController();
  final _dateTo = TextEditingController();
  Map<String, dynamic>? _preview;
  bool _loadingPreview = false;
  bool _exporting = false;
  String? _error;
  String? _exportStatus;

  @override
  void dispose() {
    _dateFrom.dispose();
    _dateTo.dispose();
    super.dispose();
  }

  ListParams get _filters => {
        if (_dateFrom.text.isNotEmpty) 'date_from': _dateFrom.text,
        if (_dateTo.text.isNotEmpty) 'date_to': _dateTo.text,
      };

  Future<void> _loadPreview() async {
    setState(() {
      _loadingPreview = true;
      _error = null;
    });
    try {
      final data =
          await ref.read(apiServiceProvider).reportPreview(_selected, params: _filters);
      if (mounted) setState(() => _preview = data);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loadingPreview = false);
    }
  }

  Future<void> _export() async {
    setState(() {
      _exporting = true;
      _error = null;
      _exportStatus = 'Starting export…';
    });
    try {
      final api = ref.read(apiServiceProvider);
      final job = await api.exportReport(_selected, params: _filters);
      if (job.jobId == null && job.downloadUrl != null) {
        await _openDownload(job.downloadUrl!);
        return;
      }
      if (job.jobId == null) throw Exception('Export job did not return an ID');

      ExportJob result = job;
      for (var i = 0; i < 60; i++) {
        if (!mounted) return;
        setState(() => _exportStatus = 'Processing… (${i + 1}/60)');
        await Future<void>.delayed(const Duration(seconds: 2));
        result = await api.exportJobStatus(job.jobId!);
        if (result.status == 'completed' && result.downloadUrl != null) {
          await _openDownload(result.downloadUrl!);
          return;
        }
        if (result.status == 'failed') throw Exception('Export job failed');
      }
      throw Exception('Export timed out');
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) {
        setState(() {
          _exporting = false;
          _exportStatus = null;
        });
      }
    }
  }

  Future<void> _openDownload(String url) async {
    final absolute = ref.read(apiServiceProvider).absoluteUrl(url);
    await Share.share('HDMC Report: $absolute', subject: 'HDMC Report');
    final uri = Uri.parse(absolute);
    if (await canLaunchUrl(uri)) {
      await launchUrl(uri, mode: LaunchMode.externalApplication);
    }
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Report ready — shared download link')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final rows = (_preview?['rows'] as List<dynamic>?) ?? [];
    final totals = _preview?['totals'] as Map<String, dynamic>?;

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const PageHeader(
          title: 'Reports',
          subtitle: 'Preview and export Excel reports',
        ),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                HdmcDropdown<ReportType>(
                  label: 'Report type',
                  value: _selected,
                  items: ReportType.all
                      .map(
                        (t) => DropdownMenuItem(value: t, child: Text(t.label)),
                      )
                      .toList(),
                  onChanged: (v) {
                    if (v != null) setState(() => _selected = v);
                  },
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: HdmcTextField(
                        label: 'From (YYYY-MM-DD)',
                        controller: _dateFrom,
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: HdmcTextField(
                        label: 'To (YYYY-MM-DD)',
                        controller: _dateTo,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 16),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton(
                        onPressed: _loadingPreview ? null : _loadPreview,
                        child: _loadingPreview
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(strokeWidth: 2),
                              )
                            : const Text('Preview'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: ElevatedButton(
                        onPressed: _exporting ? null : _export,
                        child: _exporting
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(strokeWidth: 2),
                              )
                            : const Text('Export Excel'),
                      ),
                    ),
                  ],
                ),
                if (_exportStatus != null) ...[
                  const SizedBox(height: 8),
                  Text(_exportStatus!, style: const TextStyle(color: AppColors.textMuted)),
                ],
              ],
            ),
          ),
        ),
        if (_error != null) ...[
          const SizedBox(height: 12),
          Text(_error!, style: const TextStyle(color: AppColors.danger)),
        ],
        if (_preview != null) ...[
          const SizedBox(height: 16),
          Text(
            '${_preview!['row_count'] ?? rows.length} rows',
            style: const TextStyle(fontWeight: FontWeight.w600),
          ),
          if (totals != null && totals.isNotEmpty) ...[
            const SizedBox(height: 8),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Totals', style: TextStyle(fontWeight: FontWeight.w700)),
                    for (final entry in totals.entries)
                      Padding(
                        padding: const EdgeInsets.symmetric(vertical: 2),
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Text(entry.key.replaceAll('_', ' ')),
                            Text(
                              entry.value is num
                                  ? Formatters.currency(entry.value as num)
                                  : '${entry.value}',
                              style: const TextStyle(fontWeight: FontWeight.w600),
                            ),
                          ],
                        ),
                      ),
                  ],
                ),
              ),
            ),
          ],
          const SizedBox(height: 8),
          if (rows.isEmpty)
            const EmptyView(message: 'No data for selected filters')
          else
            ...rows.take(20).map((row) {
              final map = row as Map<String, dynamic>;
              final title = map.values.first?.toString() ?? 'Row';
              return Card(
                child: ListTile(
                  title: Text(title, style: const TextStyle(fontWeight: FontWeight.w600)),
                  subtitle: Text(
                    map.entries
                        .take(4)
                        .map((e) => '${e.key}: ${e.value}')
                        .join(' · '),
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
              );
            }),
          if (rows.length > 20)
            Padding(
              padding: const EdgeInsets.all(8),
              child: Text(
                'Showing first 20 of ${rows.length} rows. Export for full data.',
                style: const TextStyle(color: AppColors.textMuted, fontSize: 12),
              ),
            ),
        ],
      ],
    );
  }
}
