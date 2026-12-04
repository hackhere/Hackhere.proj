import 'package:material_ui/material_ui.dart';

import '../../../data/models/sign_up_details.dart';
import '../widgets/auth_layout.dart';
import '../widgets/sign_up_form.dart';

/// Create account page. It only collects and checks input: whoever shows it
/// decides what creating the account does.
class SignUpScreen extends StatelessWidget {
  const SignUpScreen({
    super.key,
    required this.onCreateAccount,
    required this.onLogIn,
    required this.onOpenPolicy,
  });

  /// Creates the account. Throw to show the user an error.
  final Future<void> Function(SignUpDetails details) onCreateAccount;

  /// For users who already have an account.
  final VoidCallback onLogIn;

  /// Called with 'Terms of Service' or 'Privacy Policy'.
  final ValueChanged<String> onOpenPolicy;

  @override
  Widget build(BuildContext context) {
    return AuthLayout(
      child: SignUpForm(
        onCreateAccount: onCreateAccount,
        onLogIn: onLogIn,
        onOpenPolicy: onOpenPolicy,
      ),
    );
  }
}
