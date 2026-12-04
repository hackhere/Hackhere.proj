import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../data/models/login_credentials.dart';
import '../utils/account_input.dart';
import '../utils/auth_error.dart';
import 'account_field.dart';
import 'form_error.dart';
import 'password_field.dart';

class LoginForm extends StatefulWidget {
  const LoginForm({
    super.key,
    required this.onLogin,
    required this.onForgotPassword,
    required this.onSignUp,
  });

  final Future<void> Function(LoginCredentials credentials) onLogin;
  final ValueChanged<String> onForgotPassword;
  final VoidCallback onSignUp;

  @override
  State<LoginForm> createState() => _LoginFormState();
}

class _LoginFormState extends State<LoginForm> {
  final _formKey = GlobalKey<FormState>();
  final _account = TextEditingController();
  final _password = TextEditingController();

  /// Errors show only after the first attempt, then update as the user types.
  bool _attempted = false;
  bool _loggingIn = false;
  String? _error;

  @override
  void dispose() {
    _account.dispose();
    _password.dispose();
    super.dispose();
  }

  String? _validatePassword(String? value) =>
      (value ?? '').isEmpty ? 'Enter your password' : null;

  Future<void> _submit() async {
    if (_loggingIn) return;
    setState(() {
      _attempted = true;
      _error = null;
    });
    if (!_formKey.currentState!.validate()) return;
    setState(() => _loggingIn = true);
    try {
      await widget.onLogin(
        LoginCredentials(
          account: AccountInput.parse(_account.text)!,
          password: _password.text,
        ),
      );
      // Lets password managers offer to save the details.
      TextInput.finishAutofillContext();
    } catch (error) {
      if (mounted) {
        setState(
          () => _error = authErrorMessage(
            error,
            action: 'log in',
            fallback: AppStrings.loginFailed,
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _loggingIn = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Form(
      key: _formKey,
      autovalidateMode: _attempted
          ? AutovalidateMode.onUserInteraction
          : AutovalidateMode.disabled,
      child: AutofillGroup(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Semantics(
              header: true,
              child: Text(AppStrings.loginTitle, style: text.headlineLarge),
            ),
            const SizedBox(height: 10),
            Text(
              AppStrings.loginSubtitle,
              style: text.bodyMedium?.copyWith(color: context.colors.textMuted),
            ),
            const SizedBox(height: 32),
            AccountField(controller: _account),
            const SizedBox(height: 16),
            PasswordField(
              controller: _password,
              label: 'Password',
              validator: _validatePassword,
              autofillHints: const [AutofillHints.password],
              textInputAction: TextInputAction.done,
              onSubmitted: _submit,
            ),
            const SizedBox(height: 4),
            Align(
              alignment: Alignment.centerRight,
              child: TextButton(
                onPressed: () => widget.onForgotPassword(_account.text.trim()),
                child: const Text('Forgot password?'),
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: 4),
              FormError(_error!),
              const SizedBox(height: 16),
            ] else
              const SizedBox(height: 12),
            CustomButton(
              label: 'Log In',
              expand: true,
              loading: _loggingIn,
              onPressed: _submit,
            ),
            const SizedBox(height: 20),
            Wrap(
              alignment: WrapAlignment.center,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text(
                  'New to ${AppStrings.appName}?',
                  style: text.bodyMedium?.copyWith(
                    color: context.colors.textMuted,
                  ),
                ),
                TextButton(
                  onPressed: widget.onSignUp,
                  child: const Text('Create an account'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
