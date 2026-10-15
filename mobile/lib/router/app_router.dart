import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'package:hdmc_mobile/screens/auth/login_screen.dart';
import 'package:hdmc_mobile/screens/auth/splash_screen.dart';
import 'package:hdmc_mobile/screens/dashboard/dashboard_screen.dart';
import 'package:hdmc_mobile/screens/financial/fuel_screen.dart';
import 'package:hdmc_mobile/screens/financial/measurements_screen.dart';
import 'package:hdmc_mobile/screens/financial/royalty_screen.dart';
import 'package:hdmc_mobile/screens/home/home_shell.dart';
import 'package:hdmc_mobile/screens/master/addas_screen.dart';
import 'package:hdmc_mobile/screens/master/contracts_screen.dart';
import 'package:hdmc_mobile/screens/master/contractors_screen.dart';
import 'package:hdmc_mobile/screens/master/drivers_screen.dart';
import 'package:hdmc_mobile/screens/master/dumper_owners_screen.dart';
import 'package:hdmc_mobile/screens/master/dumpers_screen.dart';
import 'package:hdmc_mobile/screens/master/master_hub_screen.dart';
import 'package:hdmc_mobile/screens/master/materials_screen.dart';
import 'package:hdmc_mobile/screens/payments/payments_screen.dart';
import 'package:hdmc_mobile/screens/reports/reports_screen.dart';
import 'package:hdmc_mobile/screens/search/search_screen.dart';
import 'package:hdmc_mobile/screens/settings/profile_screen.dart';
import 'package:hdmc_mobile/screens/settings/settings_screen.dart';
import 'package:hdmc_mobile/screens/settings/users_screen.dart';
import 'package:hdmc_mobile/screens/trips/trip_create_screen.dart';
import 'package:hdmc_mobile/screens/trips/trip_detail_screen.dart';
import 'package:hdmc_mobile/screens/trips/trips_list_screen.dart';
import 'package:hdmc_mobile/services/auth_service.dart';

final _rootNavigatorKey = GlobalKey<NavigatorState>();
final _shellNavigatorKey = GlobalKey<NavigatorState>();

final routerProvider = Provider<GoRouter>((ref) {
  final auth = ref.watch(authProvider);

  return GoRouter(
    navigatorKey: _rootNavigatorKey,
    initialLocation: '/',
    refreshListenable: _AuthRefreshListenable(ref),
    redirect: (context, state) {
      final path = state.matchedLocation;
      final isAuthRoute = path == '/login';
      final isSplash = path == '/';

      if (auth.loading) {
        return isSplash ? null : '/';
      }

      if (!auth.isAuthenticated) {
        return isAuthRoute ? null : '/login';
      }

      if (isAuthRoute || isSplash) {
        return '/home/dashboard';
      }

      return null;
    },
    routes: [
      GoRoute(path: '/', builder: (_, __) => const SplashScreen()),
      GoRoute(path: '/login', builder: (_, __) => const LoginScreen()),
      GoRoute(
        path: '/home',
        redirect: (_, __) => '/home/dashboard',
        routes: [
          ShellRoute(
            navigatorKey: _shellNavigatorKey,
            builder: (_, __, child) => HomeShell(child: child),
            routes: [
              GoRoute(
                path: 'dashboard',
                pageBuilder: (_, __) => const NoTransitionPage(child: DashboardScreen()),
              ),
              GoRoute(
                path: 'trips',
                pageBuilder: (_, __) => const NoTransitionPage(child: TripsListScreen()),
                routes: [
                  GoRoute(
                    parentNavigatorKey: _rootNavigatorKey,
                    path: 'create',
                    builder: (_, __) => const TripCreateScreen(),
                  ),
                  GoRoute(
                    parentNavigatorKey: _rootNavigatorKey,
                    path: ':id',
                    builder: (_, state) =>
                        TripDetailScreen(tripId: state.pathParameters['id']!),
                  ),
                ],
              ),
              GoRoute(
                path: 'master',
                pageBuilder: (_, __) => const NoTransitionPage(child: MasterHubScreen()),
                routes: [
                  GoRoute(
                    parentNavigatorKey: _rootNavigatorKey,
                    path: 'contractors',
                    builder: (_, __) => const ContractorsScreen(),
                  ),
                  GoRoute(
                    parentNavigatorKey: _rootNavigatorKey,
                    path: 'addas',
                    builder: (_, __) => const AddasScreen(),
                  ),
                  GoRoute(
                    parentNavigatorKey: _rootNavigatorKey,
                    path: 'dumpers',
                    builder: (_, __) => const DumpersScreen(),
                  ),
                  GoRoute(
                    parentNavigatorKey: _rootNavigatorKey,
                    path: 'drivers',
                    builder: (_, __) => const DriversScreen(),
                  ),
                  GoRoute(
                    parentNavigatorKey: _rootNavigatorKey,
                    path: 'materials',
                    builder: (_, __) => const MaterialsScreen(),
                  ),
                  GoRoute(
                    parentNavigatorKey: _rootNavigatorKey,
                    path: 'contracts',
                    builder: (_, __) => const ContractsScreen(),
                  ),
                  GoRoute(
                    parentNavigatorKey: _rootNavigatorKey,
                    path: 'dumper-owners',
                    builder: (_, __) => const DumperOwnersScreen(),
                  ),
                ],
              ),
              GoRoute(
                path: 'measurements',
                pageBuilder: (_, __) => const NoTransitionPage(child: MeasurementsScreen()),
              ),
              GoRoute(
                path: 'royalty',
                pageBuilder: (_, __) => const NoTransitionPage(child: RoyaltyScreen()),
              ),
              GoRoute(
                path: 'fuel',
                pageBuilder: (_, __) => const NoTransitionPage(child: FuelScreen()),
              ),
              GoRoute(
                path: 'dumpers',
                pageBuilder: (_, __) => const NoTransitionPage(child: DumpersScreen()),
              ),
              GoRoute(
                path: 'contracts',
                pageBuilder: (_, __) => const NoTransitionPage(child: ContractsScreen()),
              ),
              GoRoute(
                path: 'payments',
                pageBuilder: (_, __) => const NoTransitionPage(child: PaymentsScreen()),
              ),
              GoRoute(
                path: 'reports',
                pageBuilder: (_, __) => const NoTransitionPage(child: ReportsScreen()),
              ),
              GoRoute(
                path: 'users',
                pageBuilder: (_, __) => const NoTransitionPage(child: UsersScreen()),
              ),
              GoRoute(
                path: 'settings',
                pageBuilder: (_, __) => const NoTransitionPage(child: SettingsScreen()),
              ),
              GoRoute(
                parentNavigatorKey: _rootNavigatorKey,
                path: 'search',
                builder: (_, __) => const SearchScreen(),
              ),
              GoRoute(
                parentNavigatorKey: _rootNavigatorKey,
                path: 'profile',
                builder: (_, __) => const ProfileScreen(),
              ),
            ],
          ),
        ],
      ),
    ],
  );
});

class _AuthRefreshListenable extends ChangeNotifier {
  _AuthRefreshListenable(this._ref) {
    _ref.listen<AuthState>(authProvider, (_, __) => notifyListeners());
  }

  final Ref _ref;
}
