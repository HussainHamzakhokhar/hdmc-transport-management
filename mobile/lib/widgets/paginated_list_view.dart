import 'package:flutter/material.dart';
import 'package:hdmc_mobile/core/config/app_config.dart';
import 'package:hdmc_mobile/core/theme/app_theme.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';

typedef PaginatedFetcher<T> = Future<PaginatedResponse<T>> Function(ListParams params);

class PaginatedListView<T> extends StatefulWidget {
  const PaginatedListView({
    super.key,
    required this.fetch,
    required this.itemBuilder,
    this.filters = const {},
    this.searchHint = 'Search…',
    this.emptyMessage = 'No records found',
    this.onItemTap,
    this.header,
  });

  final PaginatedFetcher<T> fetch;
  final Widget Function(BuildContext context, T item) itemBuilder;
  final ListParams filters;
  final String searchHint;
  final String emptyMessage;
  final void Function(T item)? onItemTap;
  final Widget? header;

  @override
  State<PaginatedListView<T>> createState() => _PaginatedListViewState<T>();
}

class _PaginatedListViewState<T> extends State<PaginatedListView<T>> {
  final _searchController = TextEditingController();
  final _scrollController = ScrollController();

  List<T> _items = [];
  int _page = 1;
  int _total = 0;
  bool _loading = true;
  bool _loadingMore = false;
  String? _error;
  String _search = '';

  @override
  void initState() {
    super.initState();
    _scrollController.addListener(_onScroll);
    _load(refresh: true);
  }

  @override
  void didUpdateWidget(covariant PaginatedListView<T> oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.filters != widget.filters) {
      _load(refresh: true);
    }
  }

  @override
  void dispose() {
    _searchController.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  void _onScroll() {
    if (_scrollController.position.pixels >=
            _scrollController.position.maxScrollExtent - 200 &&
        !_loadingMore &&
        _items.length < _total) {
      _loadMore();
    }
  }

  Future<void> _load({bool refresh = false}) async {
    if (refresh) {
      setState(() {
        _loading = true;
        _error = null;
        _page = 1;
      });
    }
    try {
      final response = await widget.fetch({
        'page': _page,
        'page_size': AppConfig.defaultPageSize,
        if (_search.isNotEmpty) 'search': _search,
        ...widget.filters,
      });
      if (!mounted) return;
      setState(() {
        _items = response.items;
        _total = response.total;
        _loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.toString();
        _loading = false;
      });
    }
  }

  Future<void> _loadMore() async {
    if (_loadingMore || _items.length >= _total) return;
    setState(() => _loadingMore = true);
    try {
      final nextPage = _page + 1;
      final response = await widget.fetch({
        'page': nextPage,
        'page_size': AppConfig.defaultPageSize,
        if (_search.isNotEmpty) 'search': _search,
        ...widget.filters,
      });
      if (!mounted) return;
      setState(() {
        _page = nextPage;
        _items = [..._items, ...response.items];
        _total = response.total;
        _loadingMore = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() => _loadingMore = false);
    }
  }

  void _submitSearch() {
    _search = _searchController.text.trim();
    _load(refresh: true);
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        if (widget.header != null) widget.header!,
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
          child: TextField(
            controller: _searchController,
            decoration: InputDecoration(
              hintText: widget.searchHint,
              prefixIcon: const Icon(Icons.search),
              suffixIcon: IconButton(
                icon: const Icon(Icons.arrow_forward),
                onPressed: _submitSearch,
              ),
            ),
            onSubmitted: (_) => _submitSearch(),
          ),
        ),
        Expanded(
          child: _loading
              ? const LoadingView()
              : _error != null
                  ? ErrorView(message: _error!, onRetry: () => _load(refresh: true))
                  : _items.isEmpty
                      ? EmptyView(message: widget.emptyMessage)
                      : RefreshIndicator(
                          onRefresh: () => _load(refresh: true),
                          color: AppColors.accent,
                          child: ListView.separated(
                            controller: _scrollController,
                            padding: const EdgeInsets.all(16),
                            itemCount: _items.length + (_loadingMore ? 1 : 0),
                            separatorBuilder: (_, __) => const SizedBox(height: 8),
                            itemBuilder: (context, index) {
                              if (index >= _items.length) {
                                return const Padding(
                                  padding: EdgeInsets.all(16),
                                  child: Center(child: CircularProgressIndicator()),
                                );
                              }
                              final item = _items[index];
                              final card = Card(
                                child: InkWell(
                                  onTap: widget.onItemTap == null
                                      ? null
                                      : () => widget.onItemTap!(item),
                                  borderRadius: BorderRadius.circular(12),
                                  child: Padding(
                                    padding: const EdgeInsets.all(12),
                                    child: widget.itemBuilder(context, item),
                                  ),
                                ),
                              );
                              return card;
                            },
                          ),
                        ),
        ),
        if (!_loading && _total > 0)
          Padding(
            padding: const EdgeInsets.all(8),
            child: Text(
              'Showing ${_items.length} of $_total',
              style: const TextStyle(color: AppColors.textMuted, fontSize: 12),
            ),
          ),
      ],
    );
  }
}
