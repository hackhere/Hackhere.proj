import 'package:material_ui/material_ui.dart';

import '../constants/app_colors.dart';

enum CustomButtonStyle { primary, accent }

class CustomButton extends StatelessWidget {
  const CustomButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.icon,
    this.style = CustomButtonStyle.primary,
    this.compact = false,
    this.expand = false,
    this.loading = false,
  });

  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final CustomButtonStyle style;
  final bool compact;

  /// Fills the available width.
  final bool expand;

  /// Shows a spinner in place of the label and ignores taps.
  final bool loading;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final (background, foreground) = switch (style) {
      CustomButtonStyle.primary => (context.colors.primaryFill, Colors.white),
      CustomButtonStyle.accent => (AppColors.skyBlue, AppColors.deepBlue),
    };

    final button = FilledButton(
      onPressed: loading ? null : onPressed,
      style: FilledButton.styleFrom(
        backgroundColor: background,
        foregroundColor: foreground,
        // Keeps its colour while loading.
        disabledBackgroundColor: loading ? background : null,
        textStyle: compact ? text.labelMedium : text.labelLarge,
        minimumSize: Size(0, compact ? 44 : 54),
        padding: EdgeInsets.symmetric(
          horizontal: compact ? 18 : 26,
          vertical: 10,
        ),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      ),
      child: loading
          ? Semantics(
              label: 'Please wait',
              child: SizedBox.square(
                dimension: 22,
                child: CircularProgressIndicator(
                  strokeWidth: 2.5,
                  color: foreground,
                ),
              ),
            )
          : Row(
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
