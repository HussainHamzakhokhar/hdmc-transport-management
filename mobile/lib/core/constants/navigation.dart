import 'package:flutter/material.dart';
import 'package:hdmc_mobile/core/constants/enums.dart';

class NavItem {
  const NavItem({
    required this.label,
    required this.route,
    required this.icon,
    this.roles,
    this.drawerOnly = false,
  });

  final String label;
  final String route;
  final IconData icon;
  final List<UserRole>? roles;
  final bool drawerOnly;
}

class AppNavigation {
  static const allItems = [
    NavItem(label: 'Dashboard', route: '/home/dashboard', icon: Icons.dashboard_outlined),
    NavItem(label: 'Trips', route: '/home/trips', icon: Icons.local_shipping_outlined),
    NavItem(
      label: 'Master Data',
      route: '/home/master',
      icon: Icons.storage_outlined,
      roles: [UserRole.superAdmin],
    ),
    NavItem(
      label: 'Measurements',
      route: '/home/measurements',
      icon: Icons.scale_outlined,
      roles: [UserRole.superAdmin, UserRole.addaManager],
      drawerOnly: true,
    ),
    NavItem(
      label: 'Royalty',
      route: '/home/royalty',
      icon: Icons.receipt_long_outlined,
      roles: [UserRole.superAdmin, UserRole.addaManager],
      drawerOnly: true,
    ),
    NavItem(
      label: 'Fuel',
      route: '/home/fuel',
      icon: Icons.local_gas_station_outlined,
      roles: [UserRole.superAdmin, UserRole.addaManager],
      drawerOnly: true,
    ),
    NavItem(
      label: 'Dumpers',
      route: '/home/dumpers',
      icon: Icons.fire_truck_outlined,
      roles: [UserRole.superAdmin, UserRole.addaManager],
      drawerOnly: true,
    ),
    NavItem(
      label: 'Contracts',
      route: '/home/contracts',
      icon: Icons.description_outlined,
      roles: [UserRole.superAdmin, UserRole.contractor],
      drawerOnly: true,
    ),
    NavItem(label: 'Payments', route: '/home/payments', icon: Icons.payments_outlined),
    NavItem(
      label: 'Reports',
      route: '/home/reports',
      icon: Icons.bar_chart_outlined,
      roles: [UserRole.superAdmin, UserRole.addaManager],
    ),
    NavItem(
      label: 'Users',
      route: '/home/users',
      icon: Icons.group_outlined,
      roles: [UserRole.superAdmin],
      drawerOnly: true,
    ),
    NavItem(
      label: 'Settings',
      route: '/home/settings',
      icon: Icons.settings_outlined,
      roles: [UserRole.superAdmin],
      drawerOnly: true,
    ),
    NavItem(label: 'Search', route: '/home/search', icon: Icons.search, drawerOnly: true),
    NavItem(label: 'Profile', route: '/home/profile', icon: Icons.person_outline, drawerOnly: true),
  ];

  static List<NavItem> forRole(UserRole role) {
    return allItems.where((item) {
      if (item.roles == null) return true;
      return item.roles!.contains(role);
    }).toList();
  }

  static List<NavItem> bottomNavForRole(UserRole role) {
    final visible = forRole(role);
    switch (role) {
      case UserRole.superAdmin:
        return visible
            .where((i) =>
                i.route.contains('dashboard') ||
                i.route.contains('trips') ||
                i.route.contains('master') ||
                i.route.contains('reports'))
            .take(4)
            .toList();
      case UserRole.addaManager:
        return visible
            .where((i) =>
                i.route.contains('dashboard') ||
                i.route.contains('trips') ||
                i.route.contains('measurements') ||
                i.route.contains('dumpers'))
            .take(4)
            .toList();
      case UserRole.contractor:
        return visible
            .where((i) =>
                i.route.contains('dashboard') ||
                i.route.contains('trips') ||
                i.route.contains('contracts') ||
                i.route.contains('payments'))
            .take(4)
            .toList();
      case UserRole.dumperOwner:
        return visible
            .where((i) =>
                i.route.contains('dashboard') ||
                i.route.contains('trips') ||
                i.route.contains('payments'))
            .take(3)
            .toList();
    }
  }
}
