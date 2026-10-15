import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'package:hdmc_mobile/core/constants/enums.dart';
import 'package:hdmc_mobile/core/constants/navigation.dart';
import 'package:hdmc_mobile/core/theme/app_theme.dart';
import 'package:hdmc_mobile/services/auth_service.dart';

class HomeShell extends ConsumerStatefulWidget {
  const HomeShell({super.key, required this.child});

  final Widget child;

  @override
  ConsumerState<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends ConsumerState<HomeShell> {
  int _selectedIndex = 0;

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authProvider);
    final user = auth.user;
    if (user == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }

    final bottomItems = AppNavigation.bottomNavForRole(user.role);
    final drawerItems = AppNavigation.forRole(user.role)
        .where((i) => i.drawerOnly || !bottomItems.any((b) => b.route == i.route))
        .toList();

    final location = GoRouterState.of(context).uri.toString();
    _selectedIndex = bottomItems.indexWhere((item) => location.startsWith(item.route));
    if (_selectedIndex < 0) _selectedIndex = 0;

    return Scaffold(
      appBar: AppBar(
        title: const Text('HDMC'),
        actions: [
          IconButton(
            icon: const Icon(Icons.search),
            onPressed: () => context.push('/home/search'),
          ),
          IconButton(
            icon: const Icon(Icons.person_outline),
            onPressed: () => context.push('/home/profile'),
          ),
        ],
      ),
      drawer: Drawer(
        child: Column(
          children: [
            UserAccountsDrawerHeader(
              decoration: const BoxDecoration(color: AppColors.primaryLight),
              accountName: Text(user.fullName),
              accountEmail: Text('${user.role.label} · ${user.email}'),
              currentAccountPicture: CircleAvatar(
                backgroundColor: AppColors.accent,
                child: Text(
                  user.fullName.isNotEmpty ? user.fullName[0].toUpperCase() : 'H',
                  style: const TextStyle(
                    color: AppColors.primary,
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ),
            ),
            Expanded(
              child: ListView(
                padding: EdgeInsets.zero,
                children: [
                  for (final item in drawerItems)
                    ListTile(
                      leading: Icon(item.icon, color: Colors.white70),
                      title: Text(item.label, style: const TextStyle(color: Colors.white)),
                      selected: location.startsWith(item.route),
                      selectedTileColor: Colors.white12,
                      onTap: () {
                        Navigator.pop(context);
                        context.go(item.route);
                      },
                    ),
                ],
              ),
            ),
            ListTile(
              leading: const Icon(Icons.logout, color: Colors.white70),
              title: const Text('Logout', style: TextStyle(color: Colors.white)),
              onTap: () async {
                await ref.read(authProvider.notifier).logout();
                if (context.mounted) context.go('/login');
              },
            ),
          ],
        ),
      ),
      body: widget.child,
      floatingActionButton: _canCreateTrip(user.role) && location.contains('/trips')
          ? FloatingActionButton(
              backgroundColor: AppColors.accent,
              foregroundColor: AppColors.primary,
              onPressed: () => context.push('/home/trips/create'),
              child: const Icon(Icons.add),
            )
          : null,
      bottomNavigationBar: NavigationBar(
        selectedIndex: _selectedIndex.clamp(0, bottomItems.length - 1),
        onDestinationSelected: (index) {
          context.go(bottomItems[index].route);
        },
        destinations: [
          for (final item in bottomItems)
            NavigationDestination(icon: Icon(item.icon), label: item.label),
        ],
      ),
    );
  }

  bool _canCreateTrip(UserRole role) =>
      role == UserRole.superAdmin || role == UserRole.addaManager;
}
