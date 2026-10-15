import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import 'package:hdmc_mobile/core/config/app_config.dart';
import 'package:hdmc_mobile/models/models.dart';
import 'package:hdmc_mobile/services/api_service.dart';

final secureStorageProvider = Provider<FlutterSecureStorage>(
  (_) => const FlutterSecureStorage(),
);

final apiServiceProvider = Provider<ApiService>((ref) {
  final storage = ref.watch(secureStorageProvider);
  return ApiService(
    storage: storage,
    getToken: () => storage.read(key: AppConfig.accessTokenKey),
    setToken: (token) async {
      if (token == null) {
        await storage.delete(key: AppConfig.accessTokenKey);
      } else {
        await storage.write(key: AppConfig.accessTokenKey, value: token);
      }
    },
    clearSession: () async {
      await storage.delete(key: AppConfig.accessTokenKey);
      await storage.delete(key: AppConfig.userKey);
    },
  );
});

class AuthState {
  const AuthState({
    this.user,
    this.token,
    this.loading = true,
    this.error,
  });

  final User? user;
  final String? token;
  final bool loading;
  final String? error;

  bool get isAuthenticated => user != null && token != null;

  AuthState copyWith({
    User? user,
    String? token,
    bool? loading,
    String? error,
    bool clearError = false,
    bool clearUser = false,
  }) {
    return AuthState(
      user: clearUser ? null : (user ?? this.user),
      token: clearUser ? null : (token ?? this.token),
      loading: loading ?? this.loading,
      error: clearError ? null : (error ?? this.error),
    );
  }
}

class AuthNotifier extends StateNotifier<AuthState> {
  AuthNotifier(this._api, this._storage) : super(const AuthState()) {
    _bootstrap();
  }

  final ApiService _api;
  final FlutterSecureStorage _storage;

  Future<void> _bootstrap() async {
    try {
      final token = await _storage.read(key: AppConfig.accessTokenKey);
      final userRaw = await _storage.read(key: AppConfig.userKey);
      User? user;
      if (userRaw != null) {
        user = User.fromJson(jsonDecode(userRaw) as Map<String, dynamic>);
      }
      if (token != null && user != null) {
        state = state.copyWith(token: token, user: user, loading: true);
        try {
          final me = await _api.me();
          await _persistUser(me);
          state = state.copyWith(user: me, token: token, loading: false, clearError: true);
        } catch (_) {
          state = state.copyWith(loading: false);
          await logout();
        }
      } else {
        state = state.copyWith(loading: false, clearUser: true);
      }
    } catch (e) {
      state = state.copyWith(loading: false, error: e.toString());
    }
  }

  Future<void> login(String email, String password) async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final result = await _api.login(email.trim(), password);
      final token = result['access_token'] as String;
      await _storage.write(key: AppConfig.accessTokenKey, value: token);
      final me = await _api.me();
      await _persistUser(me);
      state = AuthState(user: me, token: token, loading: false);
    } catch (e) {
      state = state.copyWith(loading: false, error: e.toString());
      rethrow;
    }
  }

  Future<void> logout() async {
    await _api.logout();
    await _storage.delete(key: AppConfig.accessTokenKey);
    await _storage.delete(key: AppConfig.userKey);
    state = const AuthState(loading: false, clearUser: true);
  }

  Future<void> refreshProfile() async {
    final me = await _api.me();
    await _persistUser(me);
    state = state.copyWith(user: me, clearError: true);
  }

  Future<void> updatePassword(String currentPassword, String newPassword) async {
    await _api.changePassword(currentPassword, newPassword);
  }

  Future<void> _persistUser(User user) async {
    await _storage.write(key: AppConfig.userKey, value: jsonEncode(user.toJson()));
  }
}

final authProvider = StateNotifierProvider<AuthNotifier, AuthState>((ref) {
  final api = ref.watch(apiServiceProvider);
  final storage = ref.watch(secureStorageProvider);
  return AuthNotifier(api, storage);
});
