import 'account_identifier.dart';

/// What the user typed on the login page.
class LoginCredentials {
  const LoginCredentials({required this.account, required this.password});

  final AccountIdentifier account;
  final String password;
}
