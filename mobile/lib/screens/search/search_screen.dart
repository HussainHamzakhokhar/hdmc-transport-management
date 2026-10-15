import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'package:hdmc_mobile/core/theme/app_theme.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';

class SearchScreen extends ConsumerStatefulWidget {
  const SearchScreen({super.key});

  @override
  ConsumerState<SearchScreen> createState() => _SearchScreenState();
}

class _SearchScreenState extends ConsumerState<SearchScreen> {
  final _controller = TextEditingController();
  List<SearchResultItem> _results = [];
  bool _loading = false;
  String? _error;
  String _lastQuery = '';

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _search() async {
    final q = _controller.text.trim();
    if (q.length < 2) return;
    setState(() {
      _loading = true;
      _error = null;
      _lastQuery = q;
    });
    try {
      final results = await ref.read(apiServiceProvider).search(q);
      if (mounted) setState(() => _results = results);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _openResult(SearchResultItem item) {
    switch (item.type.toLowerCase()) {
      case 'trip':
        context.push('/home/trips/${item.id}');
      case 'contractor':
        context.push('/home/master/contractors');
      case 'contract':
        context.push('/home/master/contracts');
      case 'payment':
        context.push('/home/payments');
      default:
        if (item.href != null && item.href!.contains('/trips/')) {
          final id = item.href!.split('/').last;
          context.push('/home/trips/$id');
        }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Search'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => context.pop(),
        ),
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(16),
            child: TextField(
              controller: _controller,
              autofocus: true,
              decoration: InputDecoration(
                hintText: 'Search trips, contractors, vehicles…',
                prefixIcon: const Icon(Icons.search),
                suffixIcon: IconButton(
                  icon: const Icon(Icons.arrow_forward),
                  onPressed: _search,
                ),
              ),
              onSubmitted: (_) => _search(),
            ),
          ),
          Expanded(
            child: _loading
                ? const LoadingView(message: 'Searching…')
                : _error != null
                    ? ErrorView(message: _error!, onRetry: _search)
                    : _results.isEmpty
                        ? EmptyView(
                            message: _lastQuery.isEmpty
                                ? 'Enter at least 2 characters'
                                : 'No results for "$_lastQuery"',
                          )
                        : ListView.separated(
                            padding: const EdgeInsets.all(16),
                            itemCount: _results.length,
                            separatorBuilder: (_, __) => const SizedBox(height: 8),
                            itemBuilder: (context, index) {
                              final item = _results[index];
                              return Card(
                                child: ListTile(
                                  leading: CircleAvatar(
                                    backgroundColor: AppColors.accent.withValues(alpha: 0.2),
                                    child: Icon(
                                      _iconForType(item.type),
                                      color: AppColors.primary,
                                      size: 20,
                                    ),
                                  ),
                                  title: Text(
                                    item.label,
                                    style: const TextStyle(fontWeight: FontWeight.w600),
                                  ),
                                  subtitle: Text(item.type.replaceAll('_', ' ')),
                                  trailing: const Icon(Icons.chevron_right),
                                  onTap: () => _openResult(item),
                                ),
                              );
                            },
                          ),
          ),
        ],
      ),
    );
  }

  IconData _iconForType(String type) {
    switch (type.toLowerCase()) {
      case 'trip':
        return Icons.local_shipping_outlined;
      case 'contractor':
        return Icons.business_outlined;
      case 'contract':
        return Icons.description_outlined;
      case 'payment':
        return Icons.payments_outlined;
      default:
        return Icons.search;
    }
  }
}
