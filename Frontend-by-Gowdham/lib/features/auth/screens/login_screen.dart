import 'package:material_ui/material_ui.dart';

import '../../../data/models/login_credentials.dart';
import '../widgets/auth_layout.dart';
import '../widgets/login_form.dart';

/// Login page. It only collects input: whoever shows it decides what
/// logging in, resetting a password and signing up do.
class LoginScreen extends StatelessWidget {
  const LoginScreen({
    super.key,
    required this.onLogin,
    required this.onForgotPassword,
    required this.onSignUp,
  });

  /// Logs in with valid input. Throw to show the user an error.
  final Future<void> Function(LoginCredentials credentials) onLogin;

  /// Called with whatever is in the email or phone field, so the next page
  /// can fill it in.
  final ValueChanged<String> onForgotPassword;
  final VoidCallback onSignUp;

  @override
  Widget build(BuildContext context) {
    return AuthLayout(
      child: LoginForm(
        onLogin: onLogin,
        onForgotPassword: onForgotPassword,
        onSignUp: onSignUp,
      ),
    );
  }
}
