import 'package:material_ui/material_ui.dart';

import '../api/api_exception.dart';
import '../constants/app_colors.dart';
import 'custom_button.dart';

/// Centred icon, message and an optional action: for empty lists, errors and
/// pages that need a login.
class StatusMessage extends StatelessWidget {
  const StatusMessage({
    super.key,
    required this.icon,
    required this.title,
    required this.body,
    this.actionLabel,
    this.onAction,
  });

  /// A list that couldn't be loaded, such as "your bookings".
  factory StatusMessage.loadFailed(
    String what,
    Object error, {
    required VoidCallback onRetry,
  }) {
    final offline =
        error is ApiException &&
        (error.code == ApiException.network ||
            error.code == ApiException.timeout);
    return StatusMessage(
      icon: offline ? Icons.wifi_off_rounded : Icons.error_outline_rounded,
      title: "We couldn't load $what",
      body: offline
          ? 'Check your connection and try again.'
          : 'Something went wrong on our side. Try again in a moment.',
      actionLabel: 'Try again',
      onAction: onRetry,
    );
  }

  /// For a page that shows the user's own data.
  factory StatusMessage.loginNeeded({
    required String title,
    required String body,
    required VoidCallback onLogIn,
  }) => StatusMessage(
    icon: Icons.lock_outline_rounded,
    title: title,
    body: body,
    actionLabel: 'Log in',
    onAction: onLogIn,
  );

  final IconData icon;
  final String title;
  final String body;
  final String? actionLabel;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final action = onAction;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 48, horizontal: 16),
      child: Column(
        children: [
          Icon(icon, size: 48, color: context.colors.primary),
          const SizedBox(height: 16),
          Text(title, style: text.titleLarge, textAlign: TextAlign.center),
          const SizedBox(height: 8),
          Text(
            body,
            style: text.bodyMedium?.copyWith(color: context.colors.textMuted),
            textAlign: TextAlign.center,
          ),
          if (action != null && actionLabel != null) ...[
            const SizedBox(height: 20),
            CustomButton(label: actionLabel!, onPressed: action),
          ],
        ],
      ),
    );
  }
}
