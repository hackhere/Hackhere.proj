/// How a user identifies their account: an email address or a phone number.
/// Exactly one of [email] and [phone] is set.
class AccountIdentifier {
  const AccountIdentifier.email(String this.email) : phone = null;
  const AccountIdentifier.phone(String this.phone) : email = null;

  /// Trimmed.
  final String? email;

  /// Ten-digit Indian mobile number, without +91 or spaces.
  final String? phone;

  /// For showing back to the user: the email, or the number as +91 98765 43210.
  /// As sent to the login and password reset endpoints.
  Map<String, String> toJson() =>
      email != null ? {'email': email!} : {'phone': phone!};

  String get display =>
      email ?? '+91 ${phone!.substring(0, 5)} ${phone!.substring(5)}';
}
