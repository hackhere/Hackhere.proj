import '../../../data/models/account_identifier.dart';

/// Reads what the user typed in an "Email or phone number" field.
abstract final class AccountInput {
  static final _email = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

  /// Input made only of these is treated as a phone number.
  static final _phoneCharacters = RegExp(r'^[\d\s()+-]+$');

  /// Indian mobile numbers have ten digits and start with 6 to 9.
  static final _mobile = RegExp(r'^[6-9]\d{9}$');

  /// The account typed, or null if [input] is not a valid email or number.
  /// Accepts numbers written as 98765 43210, +91 98765-43210 or 098765 43210.
  static AccountIdentifier? parse(String input) {
    final value = input.trim();
    if (_phoneCharacters.hasMatch(value)) {
      var digits = value.replaceAll(RegExp(r'\D'), '');
      if (digits.length == 12 && digits.startsWith('91')) {
        digits = digits.substring(2);
      } else if (digits.length == 11 && digits.startsWith('0')) {
        digits = digits.substring(1);
      }
      return _mobile.hasMatch(digits) ? AccountIdentifier.phone(digits) : null;
    }
    return _email.hasMatch(value) ? AccountIdentifier.email(value) : null;
  }

  /// Form validator with a message that fits what was typed.
  static String? validate(String? input) {
    final value = input?.trim() ?? '';
    if (value.isEmpty) return 'Enter your email or phone number';
    if (parse(value) != null) return null;
    return _phoneCharacters.hasMatch(value)
        ? 'Enter a valid 10-digit mobile number'
        : 'Enter a valid email address';
  }

  /// Validator for a field that takes only an email address.
  static String? validateEmail(String? input) {
    final value = input?.trim() ?? '';
    if (value.isEmpty) return 'Enter your email address';
    return _email.hasMatch(value) ? null : 'Enter a valid email address';
  }

  /// Validator for a field that takes only the ten digits of a mobile number.
  static String? validatePhone(String? input) {
    final value = input ?? '';
    if (value.isEmpty) return 'Enter your phone number';
    return _mobile.hasMatch(value)
        ? null
        : 'Enter a valid 10-digit mobile number';
  }
}
