import 'package:material_ui/material_ui.dart';

import '../constants/app_colors.dart';
import '../utils/responsive.dart';

/// Title and description used at the top of every homepage section.
class SectionHeading extends StatelessWidget {
  const SectionHeading({
    super.key,
    required this.title,
    required this.description,
    this.onDark = false,
  });

  final String title;
  final String description;
  final bool onDark;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final titleStyle = context.isMobile
        ? text.headlineMedium
        : text.headlineLarge;
    final bodyStyle = context.isMobile ? text.bodyMedium : text.bodyLarge;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Semantics(
          header: true,
          child: Text(
            title,
            style: titleStyle?.copyWith(color: onDark ? Colors.white : null),
          ),
        ),
        const SizedBox(height: 14),
        // Keeps the description at a comfortable line length.
        ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 620),
          child: Text(
            description,
            style: bodyStyle?.copyWith(
              color: onDark ? AppColors.tint : AppColors.textMuted,
            ),
          ),
        ),
      ],
    );
  }
}
