import 'dart:convert';

import 'package:cookie_jar/cookie_jar.dart';
import 'package:dio/dio.dart';
import 'package:dio_cookie_manager/dio_cookie_manager.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:path_provider/path_provider.dart';

import 'package:hdmc_mobile/core/config/app_config.dart';
import 'package:hdmc_mobile/core/constants/enums.dart';
import 'package:hdmc_mobile/core/utils/api_error.dart';
import 'package:hdmc_mobile/models/models.dart';

typedef TokenGetter = Future<String?> Function();
typedef TokenSetter = Future<void> Function(String? token);
typedef SessionClear = Future<void> Function();

class ApiService {
  ApiService({
    FlutterSecureStorage? storage,
    TokenGetter? getToken,
    TokenSetter? setToken,
    SessionClear? clearSession,
  })  : _storage = storage ?? const FlutterSecureStorage(),
        _getToken = getToken,
        _setToken = setToken,
        _clearSession = clearSession {
    _dio = Dio(
      BaseOptions(
        baseUrl: AppConfig.apiPrefix,
        connectTimeout: const Duration(seconds: 30),
        receiveTimeout: const Duration(seconds: 30),
        headers: {'Accept': 'application/json'},
      ),
    );
    _initInterceptors();
  }

  final FlutterSecureStorage _storage;
  final TokenGetter? _getToken;
  final TokenSetter? _setToken;
  final SessionClear? _clearSession;

  late final Dio _dio;
  CookieJar? _cookieJar;
  Future<void>? _cookieInit;
  Future<String?>? _refreshFuture;

  Dio get dio => _dio;

  Future<void> _ensureCookies() {
    _cookieInit ??= _initCookieJar();
    return _cookieInit!;
  }

  Future<void> _initCookieJar() async {
    if (kIsWeb) {
      _cookieJar = CookieJar();
    } else {
      final dir = await getApplicationDocumentsDirectory();
      _cookieJar = PersistCookieJar(
        storage: FileStorage('${dir.path}/.cookies/'),
      );
    }
    _dio.interceptors.add(CookieManager(_cookieJar!));
  }

  void _initInterceptors() {
    _dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) async {
          await _ensureCookies();
          final getter = _getToken ??
              (() => _storage.read(key: AppConfig.accessTokenKey));
          final token = await getter();
          if (token != null && token.isNotEmpty) {
            options.headers['Authorization'] = 'Bearer $token';
          }
          handler.next(options);
        },
        onError: (error, handler) async {
          final response = error.response;
          if (response?.statusCode == 401 &&
              error.requestOptions.extra['retried'] != true &&
              !error.requestOptions.path.contains('/auth/login') &&
              !error.requestOptions.path.contains('/auth/refresh')) {
            try {
              final newToken = await _refreshAccessToken();
              if (newToken != null) {
                final opts = error.requestOptions;
                opts.headers['Authorization'] = 'Bearer $newToken';
                opts.extra['retried'] = true;
                final clone = await _dio.fetch(opts);
                return handler.resolve(clone);
              }
            } catch (_) {
              /* fall through */
            }
            await (_clearSession ?? _defaultClearSession)();
          }
          handler.next(error);
        },
      ),
    );
  }

  Future<void> _defaultClearSession() async {
    await _storage.delete(key: AppConfig.accessTokenKey);
    await _storage.delete(key: AppConfig.userKey);
  }

  Future<String?> _refreshAccessToken() async {
    if (_refreshFuture != null) return _refreshFuture;
    _refreshFuture = _doRefresh();
    try {
      return await _refreshFuture;
    } finally {
      _refreshFuture = null;
    }
  }

  Future<String?> _doRefresh() async {
    await _ensureCookies();
    final response = await _dio.post<Map<String, dynamic>>(
      '/auth/refresh',
      options: Options(extra: {'retried': true}),
    );
    final token = response.data?['access_token'] as String?;
    if (token != null) {
      final setter = _setToken ??
          (String? t) => t == null
              ? _storage.delete(key: AppConfig.accessTokenKey)
              : _storage.write(key: AppConfig.accessTokenKey, value: t);
      await setter(token);
    }
    return token;
  }

  Future<T> request<T>(
    String path, {
    String method = 'GET',
    Map<String, dynamic>? query,
    dynamic body,
    Map<String, String>? headers,
    T Function(dynamic json)? parser,
  }) async {
    await _ensureCookies();
    try {
      final response = await _dio.request<dynamic>(
        path,
        data: body,
        queryParameters: query,
        options: Options(
          method: method,
          headers: headers,
          contentType: body is FormData
              ? Headers.multipartFormDataContentType
              : Headers.jsonContentType,
        ),
      );

      if (response.statusCode == 204 || response.data == null) {
        return (parser != null ? parser(null) : null) as T;
      }

      final data = response.data;
      if (parser != null) return parser(data);
      return data as T;
    } on DioException catch (e) {
      final status = e.response?.statusCode ?? 0;
      final data = e.response?.data;
      throw ApiException(ApiException.parse(data, status), statusCode: status);
    }
  }

  String buildQuery(ListParams? params) {
    if (params == null || params.isEmpty) return '';
    final filtered = <String, String>{};
    params.forEach((key, value) {
      if (value != null && value.toString().isNotEmpty) {
        filtered[key] = value.toString();
      }
    });
    if (filtered.isEmpty) return '';
    return '?${Uri(queryParameters: filtered).query}';
  }

  Future<PaginatedResponse<T>> list<T>(
    String path,
    T Function(Map<String, dynamic>) fromJson, {
    ListParams? params,
  }) async {
    final merged = {
      'page': 1,
      'page_size': AppConfig.defaultPageSize,
      ...?params,
    };
    final data = await request<Map<String, dynamic>>(
      '$path${buildQuery(merged)}',
      parser: (json) => json as Map<String, dynamic>,
    );
    return PaginatedResponse.fromJson(data, fromJson);
  }

  // ── Auth ──────────────────────────────────────────────────────────────────

  Future<Map<String, dynamic>> login(String email, String password) async {
    await _ensureCookies();
    final body = 'username=${Uri.encodeComponent(email)}&password=${Uri.encodeComponent(password)}';
    try {
      final response = await _dio.post<dynamic>(
        '/auth/login',
        data: body,
        options: Options(
          contentType: Headers.formUrlEncodedContentType,
          extra: {'retried': true},
        ),
      );
      return response.data as Map<String, dynamic>;
    } on DioException catch (e) {
      throw ApiException(
        ApiException.parse(e.response?.data, e.response?.statusCode ?? 0),
        statusCode: e.response?.statusCode,
      );
    }
  }

  Future<void> logout() async {
    try {
      await request<void>('/auth/logout', method: 'POST');
    } catch (_) {
      /* ignore */
    }
    await _cookieJar?.deleteAll();
  }

  Future<User> me() => request<User>(
        '/auth/me',
        parser: (json) => User.fromJson(json as Map<String, dynamic>),
      );

  // ── Dashboard ─────────────────────────────────────────────────────────────

  static const _dashboardPaths = {
    UserRole.superAdmin: '/dashboard/admin',
    UserRole.addaManager: '/dashboard/adda',
    UserRole.contractor: '/dashboard/contractor',
    UserRole.dumperOwner: '/dashboard/dumper-owner',
  };

  Future<DashboardData> dashboard(UserRole role) => request<DashboardData>(
        _dashboardPaths[role]!,
        parser: (json) => DashboardData.fromJson(json as Map<String, dynamic>),
      );

  // ── Trips ─────────────────────────────────────────────────────────────────

  Future<PaginatedResponse<Trip>> trips({ListParams? params}) =>
      list('/trips/', Trip.fromJson, params: params);

  Future<TripAggregate> tripDetail(String id) => request<TripAggregate>(
        '/trips/$id',
        parser: (json) => TripAggregate.fromJson(json as Map<String, dynamic>),
      );

  Future<Trip> createTrip(Map<String, dynamic> data) => request<Trip>(
        '/trips/',
        method: 'POST',
        body: data,
        parser: (json) => Trip.fromJson(json as Map<String, dynamic>),
      );

  Future<Trip> updateTrip(String id, Map<String, dynamic> data) => request<Trip>(
        '/trips/$id',
        method: 'PATCH',
        body: data,
        parser: (json) => Trip.fromJson(json as Map<String, dynamic>),
      );

  Future<Trip> transitionTrip(String id, String toStatus, {bool adminOverride = false}) =>
      request<Trip>(
        '/trips/$id/transition',
        method: 'POST',
        body: {'to_status': toStatus, 'admin_override': adminOverride},
        parser: (json) => Trip.fromJson(json as Map<String, dynamic>),
      );

  Future<void> cancelTrip(String id) => request<void>('/trips/$id', method: 'DELETE');

  // ── Measurements ──────────────────────────────────────────────────────────

  Future<Measurement> verifyMeasurement(String id) => request<Measurement>(
        '/measurements/$id/verify',
        method: 'POST',
        parser: (json) => Measurement.fromJson(json as Map<String, dynamic>),
      );

  // ── CRUD ──────────────────────────────────────────────────────────────────

  Future<PaginatedResponse<Contractor>> contractors({ListParams? params}) =>
      list('/contractors/', Contractor.fromJson, params: params);

  Future<Contractor> contractorDetail(String id) => request<Contractor>(
        '/contractors/$id',
        parser: (json) => Contractor.fromJson(json as Map<String, dynamic>),
      );

  Future<PaginatedResponse<Adda>> addas({ListParams? params}) =>
      list('/addas/', Adda.fromJson, params: params);

  Future<PaginatedResponse<Dumper>> dumpers({ListParams? params}) =>
      list('/dumpers/', Dumper.fromJson, params: params);

  Future<PaginatedResponse<Driver>> drivers({ListParams? params}) =>
      list('/drivers/', Driver.fromJson, params: params);

  Future<PaginatedResponse<Contract>> contracts({ListParams? params}) =>
      list('/contracts/', Contract.fromJson, params: params);

  Future<PaginatedResponse<Payment>> payments({ListParams? params}) =>
      list('/payments/', Payment.fromJson, params: params);

  Future<List<Payment>> tripPayments(String tripId) async {
    final data = await request<List<dynamic>>(
      '/trips/$tripId/payments',
      parser: (json) => json as List<dynamic>,
    );
    return data.map((e) => Payment.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<Payment> createTripPayment(
    String tripId,
    Map<String, dynamic> data, {
    String? idempotencyKey,
  }) =>
      request<Payment>(
        '/trips/$tripId/payments',
        method: 'POST',
        body: data,
        headers: idempotencyKey != null ? {'Idempotency-Key': idempotencyKey} : null,
        parser: (json) => Payment.fromJson(json as Map<String, dynamic>),
      );

  Future<PaginatedResponse<User>> users({ListParams? params}) =>
      list('/users/', User.fromJson, params: params);

  Future<void> changePassword(String currentPassword, String newPassword) =>
      request<void>(
        '/users/me/change-password',
        method: 'POST',
        body: {
          'current_password': currentPassword,
          'new_password': newPassword,
        },
      );

  Future<User> createUser(Map<String, dynamic> data) => request<User>(
        '/users/',
        method: 'POST',
        body: data,
        parser: (json) => User.fromJson(json as Map<String, dynamic>),
      );

  Future<User> updateUser(String id, Map<String, dynamic> data) => request<User>(
        '/users/$id',
        method: 'PATCH',
        body: data,
        parser: (json) => User.fromJson(json as Map<String, dynamic>),
      );

  // ── Search ────────────────────────────────────────────────────────────────

  Future<List<SearchResultItem>> search(String q) async {
    final data = await request<Map<String, dynamic>>(
      '/search${buildQuery({'q': q})}',
      parser: (json) => json as Map<String, dynamic>,
    );
    return (data['results'] as List<dynamic>? ?? [])
        .map((e) => SearchResultItem.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  // ── Reports ───────────────────────────────────────────────────────────────

  Future<Map<String, dynamic>> reportPreview(
    ReportType type, {
    ListParams? params,
  }) =>
      request<Map<String, dynamic>>(
        '/reports/${type.apiValue}${buildQuery(params)}',
        parser: (json) => json as Map<String, dynamic>,
      );

  Future<ExportJob> exportReport(ReportType type, {ListParams? params}) =>
      request<ExportJob>(
        '/reports/${type.apiValue}/export${buildQuery(params)}',
        method: 'POST',
        parser: (json) => ExportJob.fromJson(json as Map<String, dynamic>),
      );

  Future<ExportJob> exportJobStatus(String jobId) => request<ExportJob>(
        '/reports/export-jobs/$jobId',
        parser: (json) => ExportJob.fromJson(json as Map<String, dynamic>),
      );

  String absoluteUrl(String? path) {
    if (path == null || path.isEmpty) return AppConfig.apiBaseUrl;
    if (path.startsWith('http')) return path;
    return '${AppConfig.apiBaseUrl}$path';
  }

  // ── Settings ──────────────────────────────────────────────────────────────

  Future<BrandingSettings> getBranding() => request<BrandingSettings>(
        '/settings/branding',
        parser: (json) => BrandingSettings.fromJson(json as Map<String, dynamic>),
      );

  Future<BrandingSettings> updateBranding(BrandingSettings data) =>
      request<BrandingSettings>(
        '/settings/branding',
        method: 'PATCH',
        body: data.toJson(),
        parser: (json) => BrandingSettings.fromJson(json as Map<String, dynamic>),
      );

  Future<DefaultSettings> getDefaults() => request<DefaultSettings>(
        '/settings/defaults',
        parser: (json) => DefaultSettings.fromJson(json as Map<String, dynamic>),
      );

  Future<DefaultSettings> updateDefaults(DefaultSettings data) =>
      request<DefaultSettings>(
        '/settings/defaults',
        method: 'PATCH',
        body: data.toJson(),
        parser: (json) => DefaultSettings.fromJson(json as Map<String, dynamic>),
      );

  Future<PaginatedResponse<Material>> materials({ListParams? params}) =>
      list('/materials/', Material.fromJson, params: params);

  Future<PaginatedResponse<MaterialSupplier>> suppliers({ListParams? params}) =>
      list('/suppliers/', MaterialSupplier.fromJson, params: params);

  Future<PaginatedResponse<DumperOwner>> dumperOwners({ListParams? params}) =>
      list('/dumper-owners/', DumperOwner.fromJson, params: params);

  Future<List<dynamic>> lookupEntities(String entity, {ListParams? params}) async {
    return request<List<dynamic>>(
      '/$entity/${buildQuery(params)}',
      parser: (json) {
        if (json is Map && json['items'] != null) {
          return json['items'] as List<dynamic>;
        }
        return json as List<dynamic>;
      },
    );
  }

  String encodeUser(User user) => jsonEncode(user.toJson());

  User? decodeUser(String? raw) {
    if (raw == null || raw.isEmpty) return null;
    return User.fromJson(jsonDecode(raw) as Map<String, dynamic>);
  }
}
