/// What the user typed on the create account page.
class SignUpDetails {
  const SignUpDetails({
    required this.fullName,
    required this.email,
    required this.phone,
    required this.password,
  });

  /// Trimmed.
  final String fullName;

  /// Trimmed.
  final String email;

  /// Ten-digit Indian mobile number, without +91.
  final String phone;
  final String password;
}
