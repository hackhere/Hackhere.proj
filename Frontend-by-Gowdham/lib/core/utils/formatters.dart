import 'package:intl/intl.dart';

abstract final class Formatters {
  static final _date = DateFormat('EEE, d MMM');
  static final _inr = NumberFormat.currency(
    locale: 'en_IN',
    symbol: '₹',
    decimalDigits: 0,
  );

  /// 125000 -> ₹1,25,000
  static String inr(num amount) => _inr.format(amount);

  /// Fri, 4 Dec
  static String date(DateTime date) => _date.format(date);

  static String count(int value, String singular) =>
      '$value ${value == 1 ? singular : '${singular}s'}';

  /// Just now, 5 min ago, 3 h ago, Yesterday, 4 days ago, then the date.
  static String relative(DateTime time, {DateTime? now}) {
    final diff = (now ?? DateTime.now()).difference(time);
    if (diff.inMinutes < 1) return 'Just now';
    if (diff.inHours < 1) return '${diff.inMinutes} min ago';
    if (diff.inDays < 1) return '${diff.inHours} h ago';
    if (diff.inDays == 1) return 'Yesterday';
    if (diff.inDays < 7) return '${diff.inDays} days ago';
    return date(time);
  }
}
