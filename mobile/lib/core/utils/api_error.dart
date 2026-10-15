class ApiException implements Exception {
  ApiException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

  @override
  String toString() => message;

  static String parse(dynamic data, int statusCode) {
    if (data == null) return 'HTTP $statusCode';
    if (data is Map) {
      final detail = data['detail'];
      if (detail is String) return detail;
      if (detail is List && detail.isNotEmpty) {
        final first = detail.first;
        if (first is Map && first['msg'] != null) return first['msg'].toString();
      }
      final error = data['error'];
      if (error is Map && error['message'] != null) {
        return error['message'].toString();
      }
    }
    return 'Request failed ($statusCode)';
  }
}
