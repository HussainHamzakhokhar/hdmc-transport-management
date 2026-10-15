import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:hdmc_mobile/core/theme/app_theme.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';

class MasterHubScreen extends StatelessWidget {
  const MasterHubScreen({super.key});

  static const _items = [
    _HubItem('Contractors', Icons.business_outlined, '/home/master/contractors'),
    _HubItem('Addas', Icons.location_on_outlined, '/home/master/addas'),
    _HubItem('Dumper Owners', Icons.person_outline, '/home/master/dumper-owners'),
    _HubItem('Dumpers', Icons.fire_truck_outlined, '/home/master/dumpers'),
    _HubItem('Drivers', Icons.badge_outlined, '/home/master/drivers'),
    _HubItem('Materials', Icons.category_outlined, '/home/master/materials'),
    _HubItem('Contracts', Icons.description_outlined, '/home/master/contracts'),
  ];

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const PageHeader(
          title: 'Master Data',
          subtitle: 'Contractors, vehicles, materials & contracts',
        ),
        GridView.count(
          crossAxisCount: 2,
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          mainAxisSpacing: 12,
          crossAxisSpacing: 12,
          childAspectRatio: 1.2,
          children: [
            for (final item in _items)
              Card(
                child: InkWell(
                  borderRadius: BorderRadius.circular(12),
                  onTap: () => context.push(item.route),
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(item.icon, size: 32, color: AppColors.accent),
                        const SizedBox(height: 12),
                        Text(
                          item.label,
                          textAlign: TextAlign.center,
                          style: const TextStyle(fontWeight: FontWeight.w600),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
          ],
        ),
      ],
    );
  }
}

class _HubItem {
  const _HubItem(this.label, this.icon, this.route);
  final String label;
  final IconData icon;
  final String route;
}
