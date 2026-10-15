import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:hdmc_mobile/core/constants/enums.dart';
import 'package:hdmc_mobile/core/theme/app_theme.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/auth_service.dart';
import 'package:hdmc_mobile/widgets/form_widgets.dart';
import 'package:hdmc_mobile/widgets/paginated_list_view.dart';
import 'package:hdmc_mobile/widgets/state_views.dart';

class UsersScreen extends ConsumerStatefulWidget {
  const UsersScreen({super.key});

  @override
  ConsumerState<UsersScreen> createState() => _UsersScreenState();
}

class _UsersScreenState extends ConsumerState<UsersScreen> {
  final _email = TextEditingController();
  final _fullName = TextEditingController();
  final _password = TextEditingController();
  UserRole _role = UserRole.contractor;
  bool _saving = false;
  String? _error;
  int _reloadKey = 0;

  @override
  void dispose() {
    _email.dispose();
    _fullName.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _createUser() async {
    if (_email.text.trim().isEmpty || _fullName.text.trim().isEmpty || _password.text.isEmpty) {
      setState(() => _error = 'All fields are required');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref.read(apiServiceProvider).createUser({
        'email': _email.text.trim(),
        'full_name': _fullName.text.trim(),
        'password': _password.text,
        'role': _role.value,
      });
      _email.clear();
      _fullName.clear();
      _password.clear();
      if (mounted) {
        setState(() => _reloadKey++);
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('User created')),
        );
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
      return const Center(child: EmptyView(message: 'Admin access required'));
    }

    return Column(
      children: [
        const PageHeader(title: 'Users', subtitle: 'System accounts & roles'),
        Expanded(
          child: PaginatedListView<User>(
            key: ValueKey(_reloadKey),
            fetch: ref.read(apiServiceProvider).users,
            emptyMessage: 'No users found',
            header: Padding(
              padding: const EdgeInsets.all(16),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const Text(
                        'Create user',
                        style: TextStyle(fontWeight: FontWeight.w700),
                      ),
                      const SizedBox(height: 12),
                      if (_error != null)
                        Padding(
                          padding: const EdgeInsets.only(bottom: 8),
                          child: Text(_error!, style: const TextStyle(color: AppColors.danger)),
                        ),
                      HdmcTextField(label: 'Email', controller: _email),
                      const SizedBox(height: 8),
                      HdmcTextField(label: 'Full name', controller: _fullName),
                      const SizedBox(height: 8),
                      HdmcTextField(label: 'Password', controller: _password, obscureText: true),
                      const SizedBox(height: 8),
                      HdmcDropdown<UserRole>(
                        label: 'Role',
                        value: _role,
                        items: UserRole.values
                            .map((r) => DropdownMenuItem(value: r, child: Text(r.label)))
                            .toList(),
                        onChanged: (v) {
                          if (v != null) setState(() => _role = v);
                        },
                      ),
                      const SizedBox(height: 12),
                      ElevatedButton(
                        onPressed: _saving ? null : _createUser,
                        child: _saving
                            ? const SizedBox(
                                width: 20,
                                height: 20,
                                child: CircularProgressIndicator(strokeWidth: 2),
                              )
                            : const Text('Create User'),
                      ),
                    ],
                  ),
                ),
              ),
            ),
            itemBuilder: (context, u) => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(u.fullName, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
                Text(u.email, style: const TextStyle(fontSize: 13)),
                Text(
                  '${u.role.label} · ${u.isActive ? 'Active' : 'Inactive'}',
                  style: const TextStyle(fontSize: 13, color: AppColors.textMuted),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
