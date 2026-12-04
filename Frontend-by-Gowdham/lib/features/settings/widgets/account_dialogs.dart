import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_exception.dart';
import '../../../core/constants/app_colors.dart';
import '../../../data/models/app_user.dart';
import '../../auth/utils/account_input.dart';
import '../../auth/utils/auth_error.dart';
import '../../auth/widgets/form_error.dart';

/// Asks before an account action and runs it, showing progress and any
/// error in the dialog. Closes with true once [onConfirm] succeeds.
class ConfirmActionDialog extends StatefulWidget {
  const ConfirmActionDialog({
    super.key,
    required this.title,
    required this.body,
    required this.confirmLabel,
    required this.action,
    required this.onConfirm,
    this.destructive = false,
  });

  final String title;
  final String body;
  final String confirmLabel;

  /// Finishes "you can't … yet", for the not-connected message.
  final String action;
  final Future<void> Function() onConfirm;
  final bool destructive;

  @override
  State<ConfirmActionDialog> createState() => _ConfirmActionDialogState();
}

class _ConfirmActionDialogState extends State<ConfirmActionDialog> {
  bool _busy = false;
  String? _error;

  Future<void> _confirm() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await widget.onConfirm();
      if (mounted) Navigator.of(context).pop(true);
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _busy = false;
        _error = authErrorMessage(
          error,
          action: widget.action,
          fallback: "That didn't work. Try again in a moment.",
        );
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final error = _error;
    return AlertDialog(
      backgroundColor: context.colors.surface,
      title: Text(widget.title),
      content: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 420),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              widget.body,
              style: TextStyle(color: context.colors.textMuted),
            ),
            if (error != null) ...[
              const SizedBox(height: 16),
              FormError(error),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _busy ? null : () => Navigator.of(context).pop(false),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: _busy ? null : _confirm,
          style: FilledButton.styleFrom(
            backgroundColor: widget.destructive
                ? context.colors.error
                : context.colors.primaryFill,
            foregroundColor: widget.destructive
                ? context.colors.surface
                : Colors.white,
          ),
          child: _busy
              ? const SizedBox.square(
                  dimension: 18,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : Text(widget.confirmLabel),
        ),
      ],
    );
  }
}

/// Edits the name and phone number. Closes with true once saved.
class EditProfileDialog extends StatefulWidget {
  const EditProfileDialog({
    super.key,
    required this.user,
    required this.onSave,
  });

  final AppUser user;
  final Future<void> Function({required String fullName, required String phone})
  onSave;

  @override
  State<EditProfileDialog> createState() => _EditProfileDialogState();
}

class _EditProfileDialogState extends State<EditProfileDialog> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.user.fullName);
  late final _phone = TextEditingController(text: widget.user.phone);
  bool _busy = false;
  String? _error;

  /// A number the backend said belongs to another account.
  String? _takenPhone;

  @override
  void dispose() {
    _name.dispose();
    _phone.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await widget.onSave(fullName: _name.text.trim(), phone: _phone.text);
      if (mounted) Navigator.of(context).pop(true);
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _busy = false;
        if (error case ApiException(code: 'phone_taken')) {
          _takenPhone = _phone.text;
          _form.currentState!.validate();
        } else {
          _error = authErrorMessage(
            error,
            action: 'edit your profile',
            fallback: "We couldn't save your changes. Try again.",
          );
        }
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final error = _error;
    return AlertDialog(
      backgroundColor: context.colors.surface,
      title: const Text('Edit profile'),
      content: SizedBox(
        width: 420,
        child: Form(
          key: _form,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TextFormField(
                  controller: _name,
                  enabled: !_busy,
                  autofocus: true,
                  textCapitalization: TextCapitalization.words,
                  textInputAction: TextInputAction.next,
                  validator: (value) => (value?.trim().length ?? 0) < 2
                      ? 'Enter your full name'
                      : null,
                  decoration: const InputDecoration(
                    labelText: 'Full name',
                    prefixIcon: Icon(Icons.person_outline_rounded),
                  ),
                ),
                const SizedBox(height: 16),
                TextFormField(
                  controller: _phone,
                  enabled: !_busy,
                  keyboardType: TextInputType.phone,
                  validator: (value) =>
                      AccountInput.validatePhone(value) ??
                      (value == _takenPhone
                          ? 'An account already uses this phone number'
                          : null),
                  onFieldSubmitted: (_) => _save(),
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
                const SizedBox(height: 12),
                Text(
                  'Email: ${widget.user.email}. It can\'t be changed here yet.',
                  style: Theme.of(context).textTheme.bodySmall
                      ?.copyWith(color: context.colors.textMuted),
                ),
                if (error != null) ...[
                  const SizedBox(height: 16),
                  FormError(error),
                ],
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _busy ? null : () => Navigator.of(context).pop(false),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: _busy ? null : _save,
          style: FilledButton.styleFrom(
            backgroundColor: context.colors.primaryFill,
            foregroundColor: Colors.white,
          ),
          child: _busy
              ? const SizedBox.square(
                  dimension: 18,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : const Text('Save'),
        ),
      ],
    );
  }
}
