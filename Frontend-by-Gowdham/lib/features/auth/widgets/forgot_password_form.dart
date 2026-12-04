import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/widgets/custom_button.dart';
import '../../../data/models/account_identifier.dart';
import '../utils/account_input.dart';
import '../utils/auth_error.dart';
import 'account_field.dart';
import 'form_error.dart';

/// Two steps: ask for the account, then confirm that the link was sent.
class ForgotPasswordForm extends StatefulWidget {
  const ForgotPasswordForm({
    super.key,
    required this.initialAccount,
    required this.onSendReset,
    required this.onBackToLogin,
  });

  final String initialAccount;
  final Future<void> Function(AccountIdentifier account) onSendReset;
  final VoidCallback onBackToLogin;

  @override
  State<ForgotPasswordForm> createState() => _ForgotPasswordFormState();
}

class _ForgotPasswordFormState extends State<ForgotPasswordForm> {
  final _formKey = GlobalKey<FormState>();
  late final _account = TextEditingController(text: widget.initialAccount);
  bool _attempted = false;
  bool _sending = false;
  String? _sendError;

  /// Set once a link has been sent; switches to the confirmation step.
  AccountIdentifier? _sentTo;

  @override
  void dispose() {
    _account.dispose();
    super.dispose();
  }

  Future<void> _send(AccountIdentifier account) async {
    setState(() {
      _sending = true;
      _sendError = null;
    });
    try {
      await widget.onSendReset(account);
      if (!mounted) return;
      final resent = _sentTo != null;
      setState(() => _sentTo = account);
      if (resent) {
        ScaffoldMessenger.of(context)
          ..hideCurrentSnackBar()
          ..showSnackBar(const SnackBar(content: Text('We sent it again.')));
      }
    } catch (error) {
      if (mounted) {
        setState(
          () => _sendError = authErrorMessage(
            error,
            action: 'reset your password',
            fallback: AppStrings.resetSendFailed,
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  void _submit() {
    setState(() => _attempted = true);
    if (!_formKey.currentState!.validate()) return;
    _send(AccountInput.parse(_account.text)!);
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        TextButton.icon(
          onPressed: widget.onBackToLogin,
          // Lines the arrow up with the text below.
          style: TextButton.styleFrom(
            padding: const EdgeInsets.only(right: 12),
          ),
          icon: const Icon(Icons.arrow_back_rounded),
          label: const Text('Back to login'),
        ),
        const SizedBox(height: 16),
        AnimatedSwitcher(
          duration: const Duration(milliseconds: 250),
          child: _sentTo == null
              ? _requestStep(context)
              : _sentStep(context, _sentTo!),
        ),
      ],
    );
  }

  Widget _requestStep(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Form(
      key: _formKey,
      autovalidateMode: _attempted
          ? AutovalidateMode.onUserInteraction
          : AutovalidateMode.disabled,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Semantics(
            header: true,
            child: Text(AppStrings.resetTitle, style: text.headlineLarge),
          ),
          const SizedBox(height: 10),
          Text(
            AppStrings.resetSubtitle,
            style: text.bodyMedium?.copyWith(color: context.colors.textMuted),
          ),
          const SizedBox(height: 32),
          AccountField(
            controller: _account,
            textInputAction: TextInputAction.send,
            onSubmitted: _submit,
          ),
          if (_sendError != null) ...[
            const SizedBox(height: 12),
            FormError(_sendError!),
          ],
          const SizedBox(height: 24),
          CustomButton(
            label: 'Send Reset Link',
            expand: true,
            loading: _sending,
            onPressed: _submit,
          ),
        ],
      ),
    );
  }

  Widget _sentStep(BuildContext context, AccountIdentifier account) {
    final text = Theme.of(context).textTheme;
    final byEmail = account.email != null;
    return Column(
      key: const ValueKey('sent'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Container(
          width: 64,
          height: 64,
          decoration: BoxDecoration(
            color: context.colors.tint,
            shape: BoxShape.circle,
          ),
          child: Icon(
            byEmail ? Icons.mark_email_read_outlined : Icons.sms_outlined,
            size: 30,
            color: context.colors.primary,
          ),
        ),
        const SizedBox(height: 24),
        Semantics(
          header: true,
          liveRegion: true,
          child: Text(
            byEmail ? 'Check your email' : 'Check your messages',
            style: text.headlineLarge,
          ),
        ),
        const SizedBox(height: 10),
        // Worded so it does not reveal whether the account exists.
        Text.rich(
          TextSpan(
            text: 'If an account uses ',
            children: [
              TextSpan(
                text: account.display,
                style: TextStyle(
                  fontWeight: FontWeight.w600,
                  color: context.colors.ink,
                ),
              ),
              TextSpan(
                text: byEmail
                    ? ", we've emailed it a link to reset your password."
                    : ", we've texted it a link to reset your password.",
              ),
            ],
          ),
          style: text.bodyMedium?.copyWith(color: context.colors.textMuted),
        ),
        if (_sendError != null) ...[
          const SizedBox(height: 12),
          FormError(_sendError!),
        ],
        const SizedBox(height: 32),
        CustomButton(
          label: 'Back to Login',
          expand: true,
          onPressed: widget.onBackToLogin,
        ),
        const SizedBox(height: 12),
        Wrap(
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Text(
              "Didn't get it?",
              style: text.bodyMedium?.copyWith(color: context.colors.textMuted),
            ),
            TextButton(
              onPressed: _sending ? null : () => _send(account),
              child: Text(_sending ? 'Sending…' : 'Send again'),
            ),
          ],
        ),
        TextButton(
          onPressed: () => setState(() {
            _sentTo = null;
            _sendError = null;
          }),
          style: TextButton.styleFrom(padding: EdgeInsets.zero),
          child: const Text('Use a different email or phone'),
        ),
      ],
    );
  }
}
