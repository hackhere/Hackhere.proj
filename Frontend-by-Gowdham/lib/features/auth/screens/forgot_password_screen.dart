import 'package:material_ui/material_ui.dart';

import '../../../data/models/account_identifier.dart';
import '../widgets/auth_layout.dart';
import '../widgets/forgot_password_form.dart';

/// Asks for the email or phone number of an account and confirms that a reset
/// link is on its way. Sending it is up to whoever shows this page.
class ForgotPasswordScreen extends StatelessWidget {
  const ForgotPasswordScreen({
    super.key,
    required this.onSendReset,
    required this.onBackToLogin,
    this.initialAccount = '',
  });

  /// Sends the reset link. Throw to show the user an error.
  final Future<void> Function(AccountIdentifier account) onSendReset;
  final VoidCallback onBackToLogin;

  /// Fills the field, usually with what was typed on the login page.
  final String initialAccount;

  @override
  Widget build(BuildContext context) {
    return AuthLayout(
      child: ForgotPasswordForm(
        initialAccount: initialAccount,
        onSendReset: onSendReset,
        onBackToLogin: onBackToLogin,
      ),
    );
  }
}
