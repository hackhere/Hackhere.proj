import 'package:intl/intl.dart';

abstract final class Formatters {
  static final _inr = NumberFormat.currency(
    locale: 'en_IN',
    symbol: '₹',
    decimalDigits: 0,
  );
  static final _number = NumberFormat.decimalPattern('en_IN');
  static final _date = DateFormat('EEE, d MMM');

  /// 125000 -> ₹1,25,000
  static String inr(num amount) => _inr.format(amount);

  /// 2310 -> 2,310
  static String number(int value) => _number.format(value);

  /// Fri, 4 Dec
  static String date(DateTime date) => _date.format(date);

  static String count(int value, String singular) =>
      '$value ${value == 1 ? singular : '${singular}s'}';
}
