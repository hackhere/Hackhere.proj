import 'package:material_ui/material_ui.dart';

import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/equal_height_grid.dart';
import '../../../core/widgets/section_container.dart';
import '../../../core/widgets/section_heading.dart';

class WhyChooseUsSection extends StatelessWidget {
  const WhyChooseUsSection({super.key});

  static const _benefits = [
    (
      Icons.share_location_rounded,
      'Smart Location Discovery',
      'Find hotels close to the places that matter to you.',
    ),
    (
      Icons.view_in_ar_rounded,
      'Interactive 3D Exploration',
      'Explore hotel structures virtually.',
    ),
    (
      Icons.vrpano_outlined,
      '360° Room Tours',
      'Experience rooms before making a reservation.',
    ),
    (
      Icons.room_service_outlined,
      'AI-Powered Recommendations',
      'Discover stays based on your preferences.',
    ),
  ];

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final columns = context.isDesktop ? 4 : (context.isMobile ? 1 : 2);

    return SectionContainer(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SectionHeading(
            title: AppStrings.whyTitle,
            description: AppStrings.whyDescription,
          ),
          SizedBox(height: context.isMobile ? 28 : 44),
          EqualHeightGrid(
            columns: columns,
            spacing: 28,
            children: [
              for (final (icon, title, description) in _benefits)
                Container(
                  padding: const EdgeInsets.only(top: 22),
                  decoration: const BoxDecoration(
                    border: Border(
                      top: BorderSide(color: AppColors.accent, width: 2),
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(icon, size: 36, color: AppColors.accent),
                      const SizedBox(height: 18),
                      Text(title, style: text.titleLarge),
                      const SizedBox(height: 8),
                      Text(
                        description,
                        style: text.bodyMedium?.copyWith(
                          color: AppColors.textMuted,
                        ),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ],
      ),
    );
  }
}
