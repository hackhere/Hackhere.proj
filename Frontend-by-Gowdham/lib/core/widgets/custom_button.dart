import 'package:material_ui/material_ui.dart';

import '../constants/app_colors.dart';

enum CustomButtonStyle { primary, accent, outline }

class CustomButton extends StatelessWidget {
  const CustomButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.icon,
    this.style = CustomButtonStyle.primary,
    this.compact = false,
    this.expand = false,
  });

  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final CustomButtonStyle style;
  final bool compact;

  /// Fills the available width.
  final bool expand;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final (background, foreground) = switch (style) {
      CustomButtonStyle.primary => (AppColors.primary, Colors.white),
      CustomButtonStyle.accent => (AppColors.accentLight, AppColors.primary),
      CustomButtonStyle.outline => (Colors.transparent, AppColors.primary),
    };

    final button = FilledButton(
      onPressed: onPressed,
      style: FilledButton.styleFrom(
        backgroundColor: background,
        foregroundColor: foreground,
        textStyle: compact ? text.labelMedium : text.labelLarge,
        minimumSize: Size(0, compact ? 44 : 54),
        padding: EdgeInsets.symmetric(
          horizontal: compact ? 18 : 26,
          vertical: 10,
        ),
        side: style == CustomButtonStyle.outline
            ? const BorderSide(color: AppColors.primary, width: 1.3)
            : null,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          if (icon != null) ...[
            Icon(icon, size: 20),
            const SizedBox(width: 10),
          ],
          Flexible(child: Text(label, textAlign: TextAlign.center)),
        ],
      ),
    );
    return expand ? SizedBox(width: double.infinity, child: button) : button;
  }
}
