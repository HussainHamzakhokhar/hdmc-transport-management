import 'package:intl/intl.dart';

class Formatters {
  static final _currency = NumberFormat.currency(
    locale: 'en_PK',
    symbol: 'Rs. ',
    decimalDigits: 0,
  );

  static final _currencyDecimal = NumberFormat.currency(
    locale: 'en_PK',
    symbol: 'Rs. ',
    decimalDigits: 2,
  );

  static final _date = DateFormat('dd MMM yyyy');
  static final _dateTime = DateFormat('dd MMM yyyy, hh:mm a');

  static String currency(num? value, {bool allowDecimals = false}) {
    if (value == null) return '—';
    return (allowDecimals ? _currencyDecimal : _currency).format(value);
  }

  static String date(String? iso) {
    if (iso == null || iso.isEmpty) return '—';
    try {
      return _date.format(DateTime.parse(iso));
    } catch (_) {
      return iso;
    }
  }

  static String dateTime(String? iso) {
    if (iso == null || iso.isEmpty) return '—';
    try {
      return _dateTime.format(DateTime.parse(iso));
    } catch (_) {
      return iso;
    }
  }

  static String weightKg(num? kg) {
    if (kg == null) return '—';
    return '${NumberFormat('#,##0').format(kg)} kg';
  }

  static String tons(num? tons) {
    if (tons == null) return '—';
    return '${NumberFormat('#,##0.##').format(tons)} t';
  }
}
