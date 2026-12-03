import 'package:material_ui/material_ui.dart';

import '../../../app/theme.dart';
import '../../../core/constants/app_assets.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/constants/app_strings.dart';
import '../../../core/utils/responsive.dart';
import '../../../core/widgets/section_container.dart';
import '../../../core/widgets/section_heading.dart';
import 'hotel_model_viewer.dart';

class ThreeDExperienceSection extends StatefulWidget {
  const ThreeDExperienceSection({super.key});

  @override
  State<ThreeDExperienceSection> createState() =>
      _ThreeDExperienceSectionState();
}

class _ThreeDExperienceSectionState extends State<ThreeDExperienceSection> {
  ModelViewMode _mode = ModelViewMode.rotate;

  static const _features = [
    (
      ModelViewMode.rotate,
      Icons.threesixty_rounded,
      'Rotate',
      'Turn the building to see every side.',
    ),
    (
      ModelViewMode.zoom,
      Icons.zoom_in_rounded,
      'Zoom',
      'Move in on the facade and details.',
    ),
    (
      ModelViewMode.explore,
      Icons.explore_outlined,
      'Explore',
      'See the roofs and pool from above.',
    ),
  ];

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;

    final model = AspectRatio(
      aspectRatio: 1.1,
      child: HotelModelViewer(
        modelAsset: AppAssets.homepageHotelModel,
        mode: _mode,
        semanticLabel: 'Interactive 3D model of a hotel',
      ),
    );
    // The model's licence (CC BY 4.0, ODbL) requires this credit.
    final modelWithCredit = Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        model,
        const SizedBox(height: 10),
        Text(
          AppStrings.threeDModelCredit,
          style: text.bodySmall?.copyWith(color: AppColors.tint),
        ),
      ],
    );
    final copy = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SectionHeading(
          title: AppStrings.threeDTitle,
          description: AppStrings.threeDDescription,
          onDark: true,
        ),
        const SizedBox(height: 16),
        Text(
          'Each hotel gets an interactive 3D model of its exterior. '
          'Drag the model sideways to turn it, or tap a feature.',
          style: text.bodyMedium?.copyWith(color: AppColors.tint),
        ),
        const SizedBox(height: 28),
        for (final (mode, icon, title, description) in _features)
          _FeatureTile(
            icon: icon,
            title: title,
            description: description,
            selected: mode == _mode,
            onTap: () => setState(() => _mode = mode),
          ),
      ],
    );

    return SectionContainer(
      color: AppColors.primary,
      child: context.isDesktop
          ? Row(
              children: [
                Expanded(flex: 7, child: modelWithCredit),
                const SizedBox(width: 64),
                Expanded(flex: 5, child: copy),
              ],
            )
          : Column(
              children: [
                ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 560),
                  child: modelWithCredit,
                ),
                const SizedBox(height: 36),
                SizedBox(width: double.infinity, child: copy),
              ],
            ),
    );
  }
}

class _FeatureTile extends StatelessWidget {
  const _FeatureTile({
    required this.icon,
    required this.title,
    required this.description,
    required this.selected,
    required this.onTap,
  });

  final IconData icon;
  final String title;
  final String description;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Semantics(
        button: true,
        selected: selected,
        child: Material(
          color: selected ? AppColors.primaryRaised : Colors.transparent,
          borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
          child: InkWell(
            onTap: onTap,
            borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Row(
                children: [
                  Icon(
                    icon,
                    size: 28,
                    color: selected ? AppColors.accentLight : AppColors.tint,
                  ),
                  const SizedBox(width: 16),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          title,
                          style: text.titleMedium?.copyWith(
                            color: Colors.white,
                          ),
                        ),
                        Text(
                          description,
                          style: text.bodySmall?.copyWith(
                            color: AppColors.tint,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
