import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'package:hdmc_mobile/core/constants/enums.dart';
import 'package:hdmc_mobile/core/theme/app_theme.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/form_widgets.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';

class SettingsScreen extends ConsumerStatefulWidget {
  const SettingsScreen({super.key});

  @override
  ConsumerState<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends ConsumerState<SettingsScreen>
    with SingleTickerProviderStateMixin {
  late TabController _tabs;
  BrandingSettings? _branding;
  DefaultSettings? _defaults;
  bool _loading = true;
  bool _saving = false;
  String? _error;
  String? _message;

  final _companyName = TextEditingController();
  final _logoUrl = TextEditingController();

  @override
  void initState() {
    super.initState();
    _tabs = TabController(length: 3, vsync: this);
    _load();
  }

  @override
  void dispose() {
    _tabs.dispose();
    _companyName.dispose();
    _logoUrl.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final api = ref.read(apiServiceProvider);
      final branding = await api.getBranding();
      final defaults = await api.getDefaults();
      _companyName.text = branding.companyName;
      _logoUrl.text = branding.logoUrl ?? '';
      if (mounted) {
        setState(() {
          _branding = branding;
          _defaults = defaults;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _saveBranding() async {
    setState(() {
      _saving = true;
      _error = null;
      _message = null;
    });
    try {
      final updated = await ref.read(apiServiceProvider).updateBranding(
            BrandingSettings(
              companyName: _companyName.text.trim(),
              logoUrl: _logoUrl.text.trim().isEmpty ? null : _logoUrl.text.trim(),
            ),
          );
      if (mounted) {
        setState(() {
          _branding = updated;
          _message = 'Branding saved';
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _saveDefaults(DefaultSettings data) async {
    setState(() {
      _saving = true;
      _error = null;
      _message = null;
    });
    try {
      final updated = await ref.read(apiServiceProvider).updateDefaults(data);
      if (mounted) {
        setState(() {
          _defaults = updated;
          _message = 'Defaults saved';
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user;
    if (user?.role != UserRole.superAdmin) {
      return const Center(
        child: EmptyView(message: 'Settings are available to Super Admin only'),
      );
    }

    if (_loading) return const LoadingView(message: 'Loading settings…');
    if (_error != null && _branding == null) {
      return ErrorView(message: _error!, onRetry: _load);
    }

    return Column(
      children: [
        const PageHeader(title: 'Settings', subtitle: 'Branding & defaults'),
        TabBar(
          controller: _tabs,
          labelColor: AppColors.primary,
          tabs: const [
            Tab(text: 'Branding'),
            Tab(text: 'Defaults'),
            Tab(text: 'Users'),
          ],
        ),
        if (_message != null)
          Padding(
            padding: const EdgeInsets.all(8),
            child: Text(_message!, style: const TextStyle(color: AppColors.success)),
          ),
        if (_error != null)
          Padding(
            padding: const EdgeInsets.all(8),
            child: Text(_error!, style: const TextStyle(color: AppColors.danger)),
          ),
        Expanded(
          child: TabBarView(
            controller: _tabs,
            children: [
              ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  HdmcTextField(label: 'Company name', controller: _companyName),
                  const SizedBox(height: 12),
                  HdmcTextField(label: 'Logo URL', controller: _logoUrl),
                  const SizedBox(height: 16),
                  ElevatedButton(
                    onPressed: _saving ? null : _saveBranding,
                    child: _saving
                        ? const SizedBox(
                            width: 20,
                            height: 20,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Text('Save Branding'),
                  ),
                ],
              ),
              ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (_defaults != null) ...[
                    HdmcDropdown<String>(
                      label: 'Default commission type',
                      value: _defaults!.defaultCommissionType,
                      items: const [
                        DropdownMenuItem(value: 'FIXED_AMOUNT', child: Text('Fixed amount')),
                        DropdownMenuItem(value: 'PERCENTAGE', child: Text('Percentage')),
                      ],
                      onChanged: (v) {
                        if (v == null) return;
                        setState(() {
                          _defaults = DefaultSettings(
                            defaultCommissionType: v,
                            defaultRoyaltyPaidBy: _defaults!.defaultRoyaltyPaidBy,
                          );
                        });
                      },
                    ),
                    const SizedBox(height: 12),
                    HdmcDropdown<String>(
                      label: 'Default royalty paid by',
                      value: _defaults!.defaultRoyaltyPaidBy,
                      items: const [
                        DropdownMenuItem(value: 'ADDA_MANAGER', child: Text('Adda Manager')),
                        DropdownMenuItem(value: 'CONTRACTOR', child: Text('Contractor')),
                      ],
                      onChanged: (v) {
                        if (v == null) return;
                        setState(() {
                          _defaults = DefaultSettings(
                            defaultCommissionType: _defaults!.defaultCommissionType,
                            defaultRoyaltyPaidBy: v,
                          );
                        });
                      },
                    ),
                    const SizedBox(height: 16),
                    ElevatedButton(
                      onPressed: _saving ? null : () => _saveDefaults(_defaults!),
                      child: const Text('Save Defaults'),
                    ),
                  ],
                ],
              ),
              Center(
                child: ElevatedButton(
                  onPressed: () => context.go('/home/users'),
                  child: const Text('Manage Users'),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
