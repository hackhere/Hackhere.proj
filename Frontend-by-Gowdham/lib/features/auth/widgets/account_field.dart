import 'package:material_ui/material_ui.dart';

import '../utils/account_input.dart';

/// "Email or phone number" input, validated with [AccountInput].
class AccountField extends StatelessWidget {
  const AccountField({
    super.key,
    required this.controller,
    this.textInputAction = TextInputAction.next,
    this.onSubmitted,
  });

  final TextEditingController controller;
  final TextInputAction textInputAction;
  final VoidCallback? onSubmitted;

  @override
  Widget build(BuildContext context) {
    return TextFormField(
      controller: controller,
      validator: AccountInput.validate,
      // Has both the @ sign and digits.
      keyboardType: TextInputType.emailAddress,
      textInputAction: textInputAction,
      onFieldSubmitted: onSubmitted == null ? null : (_) => onSubmitted!(),
      autofillHints: const [
        AutofillHints.email,
        AutofillHints.telephoneNumber,
        AutofillHints.username,
      ],
      autocorrect: false,
      decoration: const InputDecoration(
        labelText: 'Email or phone number',
        prefixIcon: Icon(Icons.person_outline_rounded),
      ),
    );
  }
}
