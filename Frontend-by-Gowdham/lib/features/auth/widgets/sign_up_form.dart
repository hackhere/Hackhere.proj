import 'package:flutter/gestures.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../data/models/sign_up_details.dart';
import '../../../core/api/api_exception.dart';
import '../utils/account_input.dart';
import '../utils/auth_error.dart';
import '../utils/password_rules.dart';
import 'form_error.dart';
import 'password_field.dart';

class SignUpForm extends StatefulWidget {
  const SignUpForm({
    super.key,
    required this.onCreateAccount,
    required this.onLogIn,
    required this.onOpenPolicy,
  });

  final Future<void> Function(SignUpDetails details) onCreateAccount;
  final VoidCallback onLogIn;
  final ValueChanged<String> onOpenPolicy;

  @override
  State<SignUpForm> createState() => _SignUpFormState();
}

class _SignUpFormState extends State<SignUpForm> {
  static const _terms = 'Terms of Service';
  static const _privacy = 'Privacy Policy';

  final _formKey = GlobalKey<FormState>();
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _phone = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  late final _termsLink = TapGestureRecognizer()
    ..onTap = () => widget.onOpenPolicy(_terms);
  late final _privacyLink = TapGestureRecognizer()
    ..onTap = () => widget.onOpenPolicy(_privacy);

  bool _agreed = false;

  /// Errors show only after the first attempt, then update as the user types.
  bool _attempted = false;
  bool _creating = false;
  String? _createError;

  /// Values the backend said are already used, by field: `email`, `phone`.
  final _taken = <String, String>{};

  @override
  void dispose() {
    for (final controller in [_name, _email, _phone, _password, _confirm]) {
      controller.dispose();
    }
    _termsLink.dispose();
    _privacyLink.dispose();
    super.dispose();
  }

  String? _validateEmail(String? value) =>
      AccountInput.validateEmail(value) ??
      (_taken['email'] == value?.trim()
          ? 'An account already uses this email'
          : null);

  String? _validatePhone(String? value) =>
      AccountInput.validatePhone(value) ??
      (_taken['phone'] == value
          ? 'An account already uses this phone number'
          : null);

  String? _validateName(String? value) =>
      (value?.trim().length ?? 0) < 2 ? 'Enter your full name' : null;

  String? _validatePassword(String? value) {
    final password = value ?? '';
    if (password.isEmpty) return 'Create a password';
    return PasswordRules.isValid(password)
        ? null
        : 'Your password needs everything listed below';
  }

  String? _validateConfirm(String? value) {
    if ((value ?? '').isEmpty) return 'Enter your password again';
    return value == _password.text ? null : "The passwords don't match";
  }

  Future<void> _submit() async {
    setState(() {
      _attempted = true;
      _createError = null;
    });
    if (!_formKey.currentState!.validate()) return;
    setState(() => _creating = true);
    try {
      await widget.onCreateAccount(
        SignUpDetails(
          fullName: _name.text.trim(),
          email: _email.text.trim(),
          phone: _phone.text,
          password: _password.text,
        ),
      );
      // Lets password managers offer to save the new details.
      TextInput.finishAutofillContext();
    } catch (error) {
      if (error case ApiException(code: 'email_taken' || 'phone_taken')) {
        // Marks the box the backend rejected instead of a general message.
        final field = error.code == 'email_taken' ? 'email' : 'phone';
        _taken[field] = field == 'email' ? _email.text.trim() : _phone.text;
        _formKey.currentState?.validate();
      } else if (mounted) {
        setState(
          () => _createError = authErrorMessage(
            error,
            action: 'create an account',
            fallback: AppStrings.signUpFailed,
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _creating = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final muted = text.bodyMedium?.copyWith(color: context.colors.textMuted);
    const gap = SizedBox(height: 16);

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
              child: Text(AppStrings.signUpTitle, style: text.headlineLarge),
            ),
            const SizedBox(height: 10),
            Text(AppStrings.signUpSubtitle, style: muted),
            const SizedBox(height: 32),
            TextFormField(
              controller: _name,
              validator: _validateName,
              keyboardType: TextInputType.name,
              textCapitalization: TextCapitalization.words,
              textInputAction: TextInputAction.next,
              autofillHints: const [AutofillHints.name],
              decoration: const InputDecoration(
                labelText: 'Full name',
                prefixIcon: Icon(Icons.badge_outlined),
              ),
            ),
            gap,
            TextFormField(
              controller: _email,
              validator: _validateEmail,
              keyboardType: TextInputType.emailAddress,
              textInputAction: TextInputAction.next,
              autofillHints: const [AutofillHints.email],
              autocorrect: false,
              decoration: const InputDecoration(
                labelText: 'Email address',
                prefixIcon: Icon(Icons.mail_outline_rounded),
              ),
            ),
            gap,
            TextFormField(
              controller: _phone,
              validator: _validatePhone,
              keyboardType: TextInputType.phone,
              textInputAction: TextInputAction.next,
              autofillHints: const [AutofillHints.telephoneNumberNational],
              inputFormatters: [
                FilteringTextInputFormatter.digitsOnly,
                LengthLimitingTextInputFormatter(10),
              ],
              decoration: const InputDecoration(
                labelText: 'Phone number',
                prefixIcon: Icon(Icons.phone_outlined),
                prefixText: '+91 ',
              ),
            ),
            gap,
            PasswordField(
              controller: _password,
              label: 'Password',
              validator: _validatePassword,
              autofillHints: const [AutofillHints.newPassword],
            ),
            const SizedBox(height: 10),
            _PasswordChecklist(_password),
            gap,
            PasswordField(
              controller: _confirm,
              label: 'Confirm password',
              validator: _validateConfirm,
              autofillHints: const [AutofillHints.newPassword],
              textInputAction: TextInputAction.done,
              onSubmitted: _submit,
            ),
            const SizedBox(height: 12),
            FormField<bool>(
              validator: (_) =>
                  _agreed ? null : 'Agree to the terms to continue',
              builder: (field) => Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Checkbox(
                        value: _agreed,
                        onChanged: (value) {
                          setState(() => _agreed = value ?? false);
                          field.didChange(_agreed);
                        },
                      ),
                      Expanded(
                        child: Text.rich(
                          TextSpan(
                            text: 'I agree to the ',
                            children: [
                              _link(_terms, _termsLink),
                              const TextSpan(text: ' and '),
                              _link(_privacy, _privacyLink),
                            ],
                          ),
                          style: muted,
                        ),
                      ),
                    ],
                  ),
                  if (field.hasError)
                    Padding(
                      padding: const EdgeInsets.only(left: 12),
                      child: Text(
                        field.errorText!,
                        style: text.bodySmall?.copyWith(
                          color: context.colors.error,
                        ),
                      ),
                    ),
                ],
              ),
            ),
            if (_createError != null) ...[
              const SizedBox(height: 12),
              FormError(_createError!),
            ],
            const SizedBox(height: 20),
            CustomButton(
              label: 'Create Account',
              expand: true,
              loading: _creating,
              onPressed: _submit,
            ),
            const SizedBox(height: 20),
            Wrap(
              alignment: WrapAlignment.center,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text('Already have an account?', style: muted),
                TextButton(
                  onPressed: widget.onLogIn,
                  child: const Text('Log in'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  TextSpan _link(String label, TapGestureRecognizer recognizer) => TextSpan(
    text: label,
    recognizer: recognizer,
    style: TextStyle(
      color: context.colors.primary,
      fontWeight: FontWeight.w600,
    ),
  );
}

/// Ticks off each password rule as the user types.
class _PasswordChecklist extends StatelessWidget {
  const _PasswordChecklist(this.password);

  final TextEditingController password;

  @override
  Widget build(BuildContext context) {
    final style = Theme.of(context).textTheme.bodySmall;
    return ListenableBuilder(
      listenable: password,
      builder: (_, _) => Wrap(
        spacing: 16,
        runSpacing: 6,
        children: [
          for (final (label, passes) in PasswordRules.rules)
            Builder(
              builder: (_) {
                final met = passes(password.text);
                final color = met
                    ? context.colors.primary
                    : context.colors.textMuted;
                return Semantics(
                  label: '$label: ${met ? 'done' : 'not yet'}',
                  excludeSemantics: true,
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        met
                            ? Icons.check_circle_rounded
                            : Icons.radio_button_unchecked_rounded,
                        size: 16,
                        color: color,
                      ),
                      const SizedBox(width: 6),
                      Flexible(
                        child: Text(
                          label,
                          style: style?.copyWith(color: color),
                        ),
                      ),
                    ],
                  ),
                );
              },
            ),
        ],
      ),
    );
  }
}
