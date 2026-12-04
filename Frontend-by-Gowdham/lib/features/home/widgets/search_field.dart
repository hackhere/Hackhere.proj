import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/utils/responsive.dart';

/// Outlined cell used by every input in the hotel search panel.
///
/// Shows either a fixed [value] or an editable [child].
class SearchField extends StatelessWidget {
  const SearchField({
    super.key,
    required this.label,
    this.value,
    this.child,
    this.helper,
    this.trailingIcon,
    this.focusNode,
    this.onTap,
    this.optional = false,
    this.hasError = false,
  }) : assert((value == null) != (child == null));

  final String label;
  final String? value;
  final Widget? child;
  final String? helper;
  final IconData? trailingIcon;

  /// Focus of the text input in [child]; highlights the border.
  final FocusNode? focusNode;
  final VoidCallback? onTap;
  final bool optional;
  final bool hasError;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: focusNode ?? const AlwaysStoppedAnimation(0),
      builder: (context, _) {
        // Phones drop the outline, so the label shows focus there instead.
        final outlined = !context.isMobile;
        final focused = focusNode?.hasFocus ?? false;
        final stateColor = hasError
            ? context.colors.error
            : (focused ? context.colors.primary : null);

        return Material(
          color: context.colors.surface,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
            side: outlined
                ? BorderSide(
                    color: stateColor ?? context.colors.line,
                    width: 1.5,
                  )
                : BorderSide.none,
          ),
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            onTap: onTap ?? focusNode?.requestFocus,
            // Text inputs take focus themselves.
            canRequestFocus: focusNode == null,
            focusColor: focusNode == null ? null : Colors.transparent,
            child: outlined
                ? _outlinedContent(context)
                : _phoneContent(
                    context,
                    stateColor ?? context.colors.textMuted,
                  ),
          ),
        );
      },
    );
  }

  Widget _outlinedContent(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final labelStyle = text.labelSmall?.copyWith(
      color: hasError ? context.colors.error : context.colors.textMuted,
    );
    return Container(
      // Matches the fields that carry a helper line when they share a row.
      constraints: BoxConstraints(minHeight: context.isDesktop ? 104 : 76),
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text.rich(
            TextSpan(
              text: label.toUpperCase(),
              style: labelStyle?.copyWith(
                fontWeight: FontWeight.w600,
                letterSpacing: 0.6,
              ),
              children: [
                if (optional) TextSpan(text: ' (optional)', style: labelStyle),
              ],
            ),
          ),
          const SizedBox(height: 6),
          child ?? _valueRow(context, text, trailingIcon),
          if (helper != null) ...[
            const SizedBox(height: 4),
            Text(
              helper!,
              style: text.bodySmall?.copyWith(color: context.colors.textMuted),
            ),
          ],
        ],
      ),
    );
  }

  /// Label and value only; helper text and icons are left out to save space.
  Widget _phoneContent(BuildContext context, Color labelColor) {
    final text = Theme.of(context).textTheme;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            optional ? '$label (optional)' : label,
            style: text.labelSmall?.copyWith(color: labelColor),
          ),
          const SizedBox(height: 4),
          child ?? _valueRow(context, text, null),
        ],
      ),
    );
  }

  Widget _valueRow(BuildContext context, TextTheme text, IconData? icon) => Row(
    children: [
      Expanded(child: Text(value!, style: text.titleMedium)),
      if (icon != null) Icon(icon, size: 20, color: context.colors.primary),
    ],
  );
}

/// Borderless text input for use inside a [SearchField].
class SearchTextInput extends StatelessWidget {
  const SearchTextInput({
    super.key,
    required this.controller,
    required this.focusNode,
    required this.hint,
    required this.onSubmitted,
    this.maxLines = 1,
  });

  final TextEditingController controller;
  final FocusNode focusNode;
  final String hint;
  final VoidCallback onSubmitted;

  /// The input starts at one line and grows up to this many.
  final int maxLines;

  @override
  Widget build(BuildContext context) {
    final style = Theme.of(context).textTheme.titleMedium;
    return TextField(
      controller: controller,
      focusNode: focusNode,
      style: style,
      minLines: 1,
      maxLines: maxLines,
      keyboardType: TextInputType.text,
      textInputAction: TextInputAction.search,
      onSubmitted: (_) => onSubmitted(),
      // The surrounding SearchField draws the outline, so this input opts out
      // of the theme's outlined, filled style used on the login pages.
      decoration: InputDecoration(
        isCollapsed: true,
        contentPadding: EdgeInsets.zero,
        filled: false,
        border: InputBorder.none,
        enabledBorder: InputBorder.none,
        focusedBorder: InputBorder.none,
        errorBorder: InputBorder.none,
        focusedErrorBorder: InputBorder.none,
        hintText: hint,
        hintStyle: style?.copyWith(
          color: context.colors.textMuted,
          fontWeight: FontWeight.w500,
        ),
      ),
    );
  }
}
