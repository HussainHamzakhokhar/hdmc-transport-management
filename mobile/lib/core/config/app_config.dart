import 'package:flutter_dotenv/flutter_dotenv.dart';

class AppConfig {
  AppConfig._();

  static const refreshCookieName = 'hdmc_refresh_token';
  static const accessTokenKey = 'hdmc_access_token';
  static const userKey = 'hdmc_user';

  static String get apiBaseUrl =>
      dotenv.env['API_BASE_URL'] ?? 'http://10.0.2.2:8000';

  static String get apiPrefix => '$apiBaseUrl/api/v1';

  static const defaultPageSize = 20;
}
